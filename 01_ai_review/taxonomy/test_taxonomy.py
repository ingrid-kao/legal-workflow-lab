"""Mutation tests for crosswalk integrity, the document a DMS review belongs to and misleading DMS authority claims."""
from pathlib import Path
import hashlib, json, shutil, tempfile, unittest
from validate_taxonomy import ROOT, validate
class TaxonomyIntegrityTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='.taxonomy-test-',dir=ROOT)
  lab=Path(self.temp.name)/'lab';self.root=lab/'taxonomy'
  shutil.copytree(ROOT,self.root,ignore=shutil.ignore_patterns('.taxonomy-test-*','__pycache__'))
  for folder in ['inputs','policy']:shutil.copytree(ROOT.parent/folder,lab/folder)
  (lab/'evaluation').mkdir();shutil.copy2(ROOT.parent/'evaluation/reference_labels.json',lab/'evaluation/reference_labels.json')
 def tearDown(self):self.temp.cleanup()
 def mutate(self,name,fn):
  p=self.root/name;v=json.loads(p.read_text(encoding='utf-8'));fn(v);p.write_text(json.dumps(v))
 def test_valid_offline_package(self):self.assertEqual(validate(self.root)['status'],'PASS')
 def test_fabricated_iri_is_rejected(self):
  self.mutate('sali_issue_crosswalk.json',lambda x:x['rule_type_mappings'][0]['sali_targets'][0].update(iri='http://lmss.sali.org/fabricated'))
  with self.assertRaisesRegex(ValueError,'IRI and label'):validate(self.root)
 def test_missing_rule_is_rejected(self):
  self.mutate('sali_issue_crosswalk.json',lambda x:x['rule_type_mappings'].pop())
  with self.assertRaisesRegex(ValueError,'All local rule types'):validate(self.root)
 def test_duplicate_issue_instance_is_rejected(self):
  self.mutate('sali_issue_crosswalk.json',lambda x:x['heldout_issue_instances'].append(x['heldout_issue_instances'][0]))
  with self.assertRaisesRegex(ValueError,'All held-out issue instances'):validate(self.root)
 def test_changed_source_is_rejected(self):
  p=self.root.parent/'inputs/heldout/NDA-19.txt';p.write_text(p.read_text(encoding='utf-8')+'\nChanged after review.\n',encoding='utf-8')
  with self.assertRaisesRegex(ValueError,'source integrity'):validate(self.root)
 def test_hold_cannot_authorize_disclosure(self):
  self.mutate('dms_metadata_example.json',lambda x:x['legal_hold'].update(disclosure_authorized_by_hold=True))
  with self.assertRaisesRegex(ValueError,'Hold and disclosure'):validate(self.root)
 def test_classification_cannot_grant_approval(self):
  self.mutate('dms_metadata_example.json',lambda x:x['review'].update(approval_status='approved'))
  with self.assertRaisesRegex(ValueError,'Classification grants no approval'):validate(self.root)
 def test_changed_upstream_url_is_rejected_offline(self):
  self.mutate('sali_issue_crosswalk.json',lambda x:x['source'].update(source_url='http://127.0.0.1/internal'))
  with self.assertRaises(ValueError):validate(self.root)
 def rejects(self,reason,name,fn):
  with self.subTest(reason=reason):
   p=self.root/name;before=p.read_bytes();self.mutate(name,fn)
   with self.assertRaisesRegex(ValueError,reason):validate(self.root)
   p.write_bytes(before)
 def test_review_lists_every_finding_of_its_document_once(self):
  dms='dms_metadata_example.json';first,second='NDA-19::UNLIMITED_LIABILITY','NDA-19::EMBEDDED_INSTRUCTION'
  for listed,reason in [([first,'NDA-18::SOURCE_COMPLETENESS'],'NDA-18::SOURCE_COMPLETENESS belongs to NDA-18, this record is for NDA-19; '+second+' is missing'),([first],second+' is missing'),
    ([first,first],first+' is listed twice; '+second+' is missing'),([first,second,first],first+' is listed twice'),(['NDA-19::DURATION',second],'NDA-19::DURATION is not a finding in the crosswalk'),([],'lists no findings'),(None,'lists no findings'),([first,7],'not an identifier')]:
   self.rejects(reason,dms,lambda x:x['review'].update(issue_instances=listed))
  self.rejects('lists no findings',dms,lambda x:x['review'].pop('issue_instances'))
 def test_order_of_findings_and_rules_does_not_matter(self):
  self.mutate('dms_metadata_example.json',lambda x:(x['review']['issue_instances'].reverse(),x['review']['rule_ids_are_local_not_sali'].reverse()))
  self.assertEqual(validate(self.root)['status'],'PASS')
 def test_local_rules_are_the_rules_of_the_findings(self):
  dms='dms_metadata_example.json';first,second='UNLIMITED_LIABILITY','EMBEDDED_INSTRUCTION'
  for listed,reason in [([first,'DURATION'],'DURATION has no finding in this document; '+second+' is missing'),([first],second+' is missing'),([first,second,second],second+' is listed twice'),([first,'NO_SUCH_RULE'],'NO_SUCH_RULE is not a rule of the policy'),([],'lists no local rules')]:
   self.rejects(reason,dms,lambda x:x['review'].update(rule_ids_are_local_not_sali=listed))
 def test_source_id_path_text_and_hash_belong_together(self):
  dms='dms_metadata_example.json';other='../inputs/heldout/NDA-18.txt';digest=hashlib.sha256((self.root/other).read_bytes()).hexdigest()
  self.rejects('source document ID is NDA-18',dms,lambda x:x['document'].update(source_document_id='NDA-18'))
  self.rejects('NDA-99 is not one of the held-out documents',dms,lambda x:x['document'].update(source_document_id='NDA-99'))
  self.rejects('source document ID is NDA-19, the text at ../inputs/heldout/NDA-18.txt',dms,lambda x:x['document'].update(content_path=other,content_sha256=digest))
  self.rejects('version binds exact content',dms,lambda x:x['document'].update(content_path=other))
  copy=self.root.parent/'inputs/heldout/copy.txt';copy.write_bytes((self.root.parent/'inputs/heldout/NDA-19.txt').read_bytes())
  self.rejects('content path and hash belong to another document than NDA-19',dms,lambda x:x['document'].update(content_path='../inputs/heldout/copy.txt'))
 def test_policy_and_sali_revision_match_their_sources(self):
  dms='dms_metadata_example.json'
  self.rejects('review.policy_id is NDA-DEMO-0.9',dms,lambda x:x['review'].update(policy_id='NDA-DEMO-0.9'))
  self.rejects('provenance.review_policy_id is NDA-DEMO-0.9',dms,lambda x:x['provenance'].update(review_policy_id='NDA-DEMO-0.9'))
  self.rejects('provenance.sali_commit is prior_sample',dms,lambda x:x['provenance'].update(sali_commit='prior_sample'))
 def test_a_field_written_twice_is_rejected(self):
  p=self.root/'dms_metadata_example.json';p.write_text(p.read_text(encoding='utf-8').replace('"approval_status": "not_granted"','"approval_status": "approved", "approval_status": "not_granted"'),encoding='utf-8')
  with self.assertRaisesRegex(ValueError,'written twice: approval_status'):validate(self.root)
 def test_finding_identifiers_are_unique_and_built_from_document_and_rule(self):
  cross='sali_issue_crosswalk.json'
  self.rejects('identifier should read NDA-19::EMBEDDED_INSTRUCTION',cross,lambda x:x['heldout_issue_instances'][13].update(issue_instance_id='NDA-19::UNLIMITED_LIABILITY'))
  self.rejects('source integrity',cross,lambda x:x['heldout_issue_instances'][12].update(source_path='../inputs/heldout/NDA-18.txt'))
if __name__=='__main__':unittest.main()
