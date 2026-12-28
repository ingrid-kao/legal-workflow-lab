"""Behavior tests for the fictional local workflow; no external calls."""
import copy
import csv
import io
import shutil
from contextlib import redirect_stdout, redirect_stderr
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
import workflow as w

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.rules=w.load_rules()
        self.input=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        self.input['id']='TEST-001'
        self.input['submitted_at']='2026-11-01T09:00:00Z'
        self.record=w.make_record(self.input,self.rules)

    def started(self, **overrides):
        data={**self.input,**overrides}
        r=w.make_record(data,self.rules)
        return w.transition(r,'start',r['requestor_id'],'2026-11-01T10:00:00Z')

    def reviewed(self, **overrides):
        r=self.started(**overrides)
        for index, item in enumerate(copy.deepcopy(r['approvals'])):
            r=w.transition(r,'approve',item['owner_id'],f'2026-11-0{index+2}T12:00:00Z',note='Demo review complete')
        return r

    def test_exact_threshold_boundaries(self):
        for amount,roles in [
          ('0.01',['legal','project_manager']),
          ('50000.00',['legal','project_manager']),
          ('50000.01',['legal','project_manager','finance']),
          ('250000.00',['legal','project_manager','finance']),
          ('250000.01',['legal','project_manager','finance','executive'])]:
            with self.subTest(amount=amount):
                self.assertEqual(w.route(amount,False,self.rules),roles)

    def test_low_value_exception_escalates_senior_legal_before_business(self):
        self.assertEqual(w.route('1.00',True,self.rules),['legal','senior_legal','project_manager'])
        r=self.started(amount_usd='1.00',exceptional_terms=True,exception_notes='Nonstandard indemnity')
        r=w.transition(r,'approve','legal_001','2026-11-02T12:00:00Z',note='Escalate')
        self.assertEqual(r['status'],'Legal Review')
        self.assertEqual(w.current_owner(r),'senior_legal_001')

    def test_rules_are_configurable_and_existing_route_is_snapshotted(self):
        rules=copy.deepcopy(self.rules)
        rules['business_review_tiers'][0]['upper_bound_usd']='10000.00'
        new=w.make_record(self.input,rules)
        self.assertEqual(len(new['approvals']),3)
        self.assertEqual(len(self.record['approvals']),2)

    def test_missing_required_intake_fields(self):
        for key in w.INTAKE_FIELDS:
            data=copy.deepcopy(self.input); del data[key]
            with self.subTest(key=key),self.assertRaises(w.WorkflowError):
                w.make_record(data,self.rules)

    def test_money_invalid_values(self):
        for value in [True,False,'NaN','Infinity','-1','0','2.001','1e500','bad']:
            with self.subTest(value=value),self.assertRaises(w.WorkflowError):
                w.money(value)

    def test_boolean_fields_are_strict(self):
        for field in ['exceptional_terms','guarantee_required','insurance_required']:
            with self.subTest(field=field),self.assertRaises(w.WorkflowError):
                w.make_record({**self.input,field:'false'},self.rules)

    def test_exception_requires_explanation(self):
        with self.assertRaises(w.WorkflowError):
            self.started(exceptional_terms=True,exception_notes='')

    def test_explicit_utc_timestamps_required(self):
        for value in ['2026-11-01T09:00:00','2026-11-01','2026-11-01T09:00:00+01:00']:
            with self.subTest(value=value),self.assertRaises(w.WorkflowError): w.iso(value)
        self.assertEqual(w.utcstamp('2026-11-01T09:00:00+00:00'),'2026-11-01T09:00:00Z')

    def test_contract_expiry_order_and_date_validation(self):
        for changes in [{'contract_expiry_date':'2026-01-01'},{'needed_by_date':'2026-02-30'},{'insurance_expiry_date':123}]:
            with self.subTest(changes=changes),self.assertRaises(w.WorkflowError): self.started(**changes)

    def test_import_cannot_forge_status_approvals_or_signatures(self):
        data={**self.input,'status':'Executed','approvals':[{'status':'Approved'}],'signatures':[{'role':'company'}]}
        r=w.make_record(data,self.rules)
        self.assertEqual(r['status'],'Intake'); self.assertEqual(r['signatures'],[])
        self.assertTrue(all(x['status']=='Pending' for x in r['approvals']))

    def test_requestor_self_approval_blocked_even_when_configured_as_owner(self):
        r=self.started(requestor_id='legal_001')
        with self.assertRaisesRegex(w.WorkflowError,'own requests'):
            w.transition(r,'approve','legal_001','2026-11-02T12:00:00Z',note='Self')

    def test_sequential_approval_cannot_skip_legal(self):
        r=self.started(amount_usd='300000.00')
        for actor in ['finance_001','pm_001','exec_001','intruder']:
            with self.subTest(actor=actor),self.assertRaises(w.WorkflowError):
                w.transition(r,'approve',actor,'2026-11-02T12:00:00Z',note='Too early')

    def test_decision_requires_note(self):
        r=self.started()
        with self.assertRaises(w.WorkflowError): w.transition(r,'approve','legal_001','2026-11-02T12:00:00Z',note='')

    def test_no_premature_signatures_or_company_first(self):
        with self.assertRaises(w.WorkflowError):
            w.transition(self.started(),'sign','sub_signatory_001','2026-11-02T12:00:00Z')
        r=self.reviewed()
        self.assertEqual(r['status'],'Ready for Signature')
        with self.assertRaises(w.WorkflowError): w.transition(r,'sign','company_signatory_001','2026-11-05T12:00:00Z')

    def test_authorized_company_only_after_counterparty(self):
        r=self.reviewed()
        r=w.transition(r,'sign','sub_signatory_001','2026-11-05T12:00:00Z')
        self.assertEqual(r['status'],'Counterparty Signed')
        for actor in ['intruder','sub_signatory_001']:
            with self.subTest(actor=actor),self.assertRaises(w.WorkflowError): w.transition(r,'sign',actor,'2026-11-06T12:00:00Z')
        r=w.transition(r,'sign','company_signatory_001','2026-11-06T12:00:00Z')
        self.assertEqual(r['status'],'Executed'); self.assertEqual(r['execution_date'],'2026-11-06')
        self.assertTrue(all(s['demonstration_only'] for s in r['signatures']))

    def test_executed_and_rejected_are_terminal(self):
        r=self.reviewed(); r=w.transition(r,'sign','sub_signatory_001','2026-11-05T12:00:00Z'); r=w.transition(r,'sign','company_signatory_001','2026-11-06T12:00:00Z')
        rejected=w.transition(self.started(),'reject','legal_001','2026-11-02T12:00:00Z',note='Decline')
        for record in [r,rejected]:
            for action in ['approve','start','sign','documents','assign','check-docs']:
                with self.subTest(status=record['status'],action=action),self.assertRaises(w.WorkflowError):
                    w.transition(record,action,record['requestor_id'],'2026-11-07T12:00:00Z')

    def test_missing_guarantee_hold_then_resolution(self):
        r=self.reviewed(guarantee_required=True,guarantee_reference='',guarantee_expiry_date='')
        self.assertEqual(r['status'],'Hold')
        with self.assertRaises(w.WorkflowError): w.transition(r,'sign','sub_signatory_001','2026-11-05T12:00:00Z')
        r=w.transition(r,'documents',r['requestor_id'],'2026-11-05T12:00:00Z',changes={'guarantee_reference':'G-test','guarantee_expiry_date':'2027-01-01'})
        self.assertEqual(r['status'],'Ready for Signature')

    def test_missing_insurance_also_holds(self):
        r=self.reviewed(insurance_reference='')
        self.assertEqual(r['status'],'Hold')
        self.assertIn('insurance',r['hold_reasons'][0])

    def test_expiry_between_reviews_and_signature_blocks_then_holds(self):
        r=self.reviewed(insurance_expiry_date='2026-11-04')
        self.assertEqual(r['status'],'Ready for Signature')
        r=w.transition(r,'sign','sub_signatory_001','2026-11-05T12:00:00Z')
        self.assertEqual(r['status'],'Hold')
        self.assertEqual(r['signatures'],[])

    def test_expiry_after_counterparty_signature_can_resume_company_stage(self):
        r=self.reviewed(insurance_expiry_date='2026-11-05')
        r=w.transition(r,'sign','sub_signatory_001','2026-11-05T12:00:00Z')
        r=w.transition(r,'sign','company_signatory_001','2026-11-06T12:00:00Z')
        self.assertEqual(r['status'],'Hold'); self.assertEqual(len(r['signatures']),1)
        r=w.transition(r,'documents',r['requestor_id'],'2026-11-07T09:00:00Z',changes={'insurance_expiry_date':'2027-06-30'})
        self.assertEqual(r['status'],'Counterparty Signed')
        r=w.transition(r,'sign','company_signatory_001','2026-11-07T12:00:00Z')
        self.assertEqual(r['status'],'Executed')

    def test_distinct_signatories_required(self):
        with self.assertRaises(w.WorkflowError):
            self.started(subcontractor_signatory_id=self.rules['company_signatory_id'])

    def test_document_updates_cannot_inject_workflow_or_rewrite_signatures(self):
        with self.assertRaises(w.WorkflowError): w.transition(self.started(),'documents',self.input['requestor_id'],'2026-11-02T12:00:00Z',changes={'status':'Executed'})

    def test_expiry_today_is_valid(self):
        r=self.reviewed(insurance_expiry_date='2026-11-05')
        r=w.transition(r,'sign','sub_signatory_001','2026-11-05T12:00:00Z')
        self.assertEqual(r['status'],'Counterparty Signed')

    def test_event_timestamp_cannot_go_backwards(self):
        with self.assertRaises(w.WorkflowError): w.transition(self.started(),'approve','legal_001','2026-10-31T12:00:00Z',note='Past')

    def test_pending_reviewer_reassignment_requires_admin_and_independence(self):
        r=self.started(requestor_id='legal_001')
        for actor,new in [('intruder','new_legal'),('ops_001','legal_001')]:
            with self.subTest(actor=actor,new=new),self.assertRaises(w.WorkflowError):
                w.transition(r,'assign',actor,'2026-11-02T09:00:00Z',admin_id='ops_001',role='legal',reviewer_id=new)
        r=w.transition(r,'assign','ops_001','2026-11-02T09:00:00Z',admin_id='ops_001',role='legal',reviewer_id='new_legal')
        r=w.transition(r,'approve','new_legal','2026-11-02T12:00:00Z',note='Independent review')
        self.assertEqual(r['status'],'Business Approval')

    def test_request_id_with_space_or_hidden_character_is_refused(self):
        for mark in (' ', '\u00a0', '\u3000', '\t', '\u200b', '\ufeff'):
            for value in ('SC-104'+mark, mark+'SC-104', 'SC-'+mark+'104'):
                with self.subTest(value=value), self.assertRaisesRegex(w.WorkflowError,'space or hidden character'):
                    w.make_record({**self.input,'id':value},self.rules)
        for value in ('   ', '\u00a0', '\u3000', ''):
            with self.subTest(value=value), self.assertRaisesRegex(w.WorkflowError,'Missing required fields: id'):
                w.make_record({**self.input,'id':value},self.rules)
        self.assertEqual(w.make_record({**self.input,'id':'SC-104'},self.rules)['id'],'SC-104')
        self.assertEqual(len(w.ID_BLANKS),38)

class StoreAndReportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'events.jsonl'; self.store=w.EventStore(self.path); self.rules=w.load_rules()

    def test_existing_lock_blocks_write_without_removing_owners_lock(self):
        self.store.lock_path.write_text('active or stale lock',encoding='utf-8')
        with self.assertRaisesRegex(w.WorkflowError,'Store is locked'):
            self.store.mutate(lambda records: self.fail('Contended writer entered callback'))
        self.assertFalse(self.path.exists())
        self.assertEqual(self.store.lock_path.read_text(encoding='utf-8'),'active or stale lock')

    def test_lock_released_after_success_and_callback_failure(self):
        self.assertEqual(self.store.mutate(lambda records: []),[])
        self.assertFalse(self.store.lock_path.exists())
        def fail(records):
            self.assertTrue(self.store.lock_path.exists())
            raise w.WorkflowError('Synthetic callback failure')
        with self.assertRaisesRegex(w.WorkflowError,'Synthetic callback failure'):
            self.store.mutate(fail)
        self.assertFalse(self.store.lock_path.exists())
        self.assertEqual(self.store.mutate(lambda records: []),[])

    def test_lock_released_after_audit_validation_failure(self):
        self.path.write_text('invalid event\n',encoding='utf-8')
        before=self.path.read_bytes()
        with self.assertRaises(w.WorkflowError): self.store.mutate(lambda records: [])
        self.assertFalse(self.store.lock_path.exists())
        self.assertEqual(self.path.read_bytes(),before)

    def test_overlapping_writer_cannot_enter_or_remove_current_lock(self):
        other=w.EventStore(self.path)
        def outer(records):
            with self.assertRaisesRegex(w.WorkflowError,'Store is locked'):
                other.mutate(lambda inner: self.fail('Overlapping writer entered'))
            self.assertTrue(self.store.lock_path.exists())
            return []
        self.store.mutate(outer)
        self.assertFalse(self.store.lock_path.exists())

    def test_utf8_audit_round_trip_preserves_unicode_policy(self):
        data=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        self.rules['policy_name']='Fictional USD subcontract policy: café UTF-8 test'
        self.store.import_intakes(data,self.rules,'demo_loader')
        self.assertEqual(self.store.read()[1][data['id']]['policy_name'],self.rules['policy_name'])
        self.assertIn('café'.encode('utf-8'),self.path.read_bytes())

    def test_demo_matches_shared_final_fixture_exactly(self):
        records=w.build_demo(self.store,self.rules)
        expected=json.loads((w.ROOT/'sample_register.json').read_text(encoding='utf-8'))
        actual=[w.flatten(records[x['id']],self.rules) for x in expected]
        self.assertEqual(actual,expected)

    def test_audit_appends_keeps_prior_bytes_and_detects_edit(self):
        data=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        self.store.import_intakes(data,self.rules,'demo_loader'); before=self.path.read_bytes()
        self.store.act(data['id'],'start',data['requestor_id'],data['submitted_at'].replace('09:00','10:00'))
        self.assertTrue(self.path.read_bytes().startswith(before)); self.assertEqual(len(self.store.read()[0]),2)
        self.path.write_text(self.path.read_text(encoding='utf-8').replace('Harbor Office Interior Buildout','ALTERED',1),encoding='utf-8')
        with self.assertRaisesRegex(w.WorkflowError,'integrity'): self.store.read()

    def test_import_rejects_blank_actor(self):
        data=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        with self.assertRaises(w.WorkflowError): self.store.import_intakes(data,self.rules,'  ')
        self.assertEqual(self.store.read()[0],[])

    def test_import_duplicate_ids_is_atomic(self):
        data=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        with self.assertRaises(w.WorkflowError): self.store.import_intakes([data,data],self.rules,'demo_loader')
        self.assertEqual(self.store.read()[0],[])
        self.store.import_intakes(data,self.rules,'demo_loader'); before=self.path.read_bytes()
        with self.assertRaises(w.WorkflowError): self.store.import_intakes(data,self.rules,'demo_loader')
        self.assertEqual(self.path.read_bytes(),before)

    def legacy(self, *ids):
        """A store written before the ID check: records whose IDs differ only by a space or hidden character."""
        data=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        def build(records):
            rows=[]
            for value in ids:
                record=w.make_record({**data,'id':'TEMP'},self.rules); record['id']=value
                rows.append(('intake','demo_loader',record['submitted_at'],record,{'source':'test'}))
            return rows
        self.store.mutate(build); return data

    def test_ids_that_differ_only_by_a_space_do_not_become_separate_requests(self):
        data=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        self.store.import_intakes({**data,'id':'SC-104'},self.rules,'demo_loader'); before=self.path.read_bytes()
        for value in ('SC-104 ','SC-104\u00a0','SC-104\u3000'):
            with self.subTest(value=value), self.assertRaisesRegex(w.WorkflowError,'space or hidden character'):
                self.store.import_intakes({**data,'id':value},self.rules,'demo_loader')
        with self.assertRaisesRegex(w.WorkflowError,'space or hidden character'):
            self.store.import_intakes([{**data,'id':'SC-105'},{**data,'id':'SC-106 '}],self.rules,'demo_loader')
        self.assertEqual(self.path.read_bytes(),before); self.assertEqual(list(self.store.read()[1]),['SC-104'])

    def test_import_stops_when_a_stored_id_matches_apart_from_a_space(self):
        data=self.legacy('SC-104\u00a0'); before=self.path.read_bytes()
        with self.assertRaisesRegex(w.WorkflowError,r'may be a duplicate: the stored "SC-104\\u00a0".*No import written'):
            self.store.import_intakes({**data,'id':'SC-104'},self.rules,'demo_loader')
        self.assertEqual(self.path.read_bytes(),before)
        self.store.import_intakes({**data,'id':'SC-105'},self.rules,'demo_loader'); self.assertEqual(len(self.store.read()[1]),2)

    def test_steps_stop_when_two_stored_ids_differ_only_by_a_space(self):
        data=self.legacy('SC-104','SC-104 ','SC-200'); before=self.path.read_bytes()
        for value in ('SC-104','SC-104 '):
            with self.subTest(value=value), self.assertRaisesRegex(w.WorkflowError,'may be a duplicate.*Nothing was written'):
                self.store.act(value,'start',data['requestor_id'],'2026-12-01T10:00:00Z')
        with self.assertRaisesRegex(w.WorkflowError,r'Unknown record: SC-104\u3000\. A stored ID differs only by'):
            self.store.act('SC-104\u3000','start',data['requestor_id'],'2026-12-01T10:00:00Z')
        with self.assertRaisesRegex(w.WorkflowError,r'^Unknown record: SC-999$'):
            self.store.act('SC-999','start',data['requestor_id'],'2026-12-01T10:00:00Z')
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.store.act('SC-200','start',data['requestor_id'],'2026-12-01T10:00:00Z')['status'],'Legal Review')

    def test_a_single_stored_id_with_a_hidden_character_stops_every_step_and_can_still_be_read(self):
        data=self.legacy('SC-104\u00a0','SC-200'); before=self.path.read_bytes()
        for action in ('start','sign'):
            with self.subTest(action=action), self.assertRaisesRegex(w.WorkflowError,r'holds a space or hidden character: "SC-104\\u00a0" \(SC-104\[U\+00A0\]\)\. Nothing was written\. Check the request ID against the original review record\.'):
                self.store.act('SC-104\u00a0',action,data['requestor_id'],'2026-12-01T10:00:00Z')
        self.assertEqual(self.path.read_bytes(),before)
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(w.main(['--db',str(self.path),'show','SC-104\u00a0']),0)
        self.assertEqual(json.loads(out.getvalue())['id'],'SC-104\u00a0')
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err: code=w.main(['--db',str(self.path),'start','SC-104\u00a0','--actor',data['requestor_id'],'--at','2026-12-01T10:00:00Z'])
        self.assertEqual(code,2); self.assertIn('Nothing was written',err.getvalue()); self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.store.act('SC-200','start',data['requestor_id'],'2026-12-01T10:00:00Z')['status'],'Legal Review')

    def test_a_hidden_character_inside_a_stored_id_stops_the_step_too(self):
        data=self.legacy('SC-\u200b104','SC 105'); before=self.path.read_bytes()
        for value in ('SC-\u200b104','SC 105'):
            with self.subTest(value=value), self.assertRaisesRegex(w.WorkflowError,'holds a space or hidden character.*Nothing was written'):
                self.store.act(value,'start',data['requestor_id'],'2026-12-01T10:00:00Z')
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(w.ids_to_check(self.store.read()[1]),['SC 105','SC-\u200b104'])

    def test_ids_that_differ_only_by_letter_case_are_not_separate_requests(self):
        data=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        self.store.import_intakes({**data,'id':'SC-104'},self.rules,'demo_loader'); before=self.path.read_bytes()
        for value in ('sc-104','Sc-104'):
            with self.subTest(value=value), self.assertRaisesRegex(w.WorkflowError,r'may be a duplicate: the stored "SC-104" differs only by a space, a hidden character or letter case\. No import written'):
                self.store.import_intakes({**data,'id':value},self.rules,'demo_loader')
        with self.assertRaisesRegex(w.WorkflowError,'Import contains duplicate IDs'):
            self.store.import_intakes([{**data,'id':'SC-300'},{**data,'id':'sc-300'}],self.rules,'demo_loader')
        self.assertEqual(self.path.read_bytes(),before); self.assertEqual(list(self.store.read()[1]),['SC-104'])
        self.store.import_intakes({**data,'id':'SC-105'},self.rules,'demo_loader'); self.assertEqual(len(self.store.read()[1]),2)

    def test_steps_stop_when_two_stored_ids_differ_only_by_letter_case(self):
        data=self.legacy('SC-104','sc-104','SC-200'); before=self.path.read_bytes()
        for value in ('SC-104','sc-104'):
            with self.subTest(value=value), self.assertRaisesRegex(w.WorkflowError,'may be a duplicate.*letter case.*Nothing was written'):
                self.store.act(value,'start',data['requestor_id'],'2026-12-01T10:00:00Z')
        with self.assertRaisesRegex(w.WorkflowError,r'Unknown record: Sc-104\. A stored ID differs only by a space, a hidden character or letter case: "SC-104", "sc-104"\.'):
            self.store.act('Sc-104','start',data['requestor_id'],'2026-12-01T10:00:00Z')
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.store.act('SC-200','start',data['requestor_id'],'2026-12-01T10:00:00Z')['status'],'Legal Review')

    def test_letter_case_look_alikes_are_listed_and_noted(self):
        self.legacy('SC-104','sc-104','SC-200')
        result=w.report(self.store.read()[0],date(2026,12,2))
        self.assertEqual(result['request_ids_to_check'],['SC-104','sc-104'])
        notes={n['id']:n for n in result['request_id_checks']}
        self.assertEqual(notes['SC-104'],{'id':'SC-104','id_as_stored':'SC-104','check':'Same as sc-104 apart from a space, a hidden character or letter case','next_step':w.ID_DUPLICATE_STEP,'similar_ids':['sc-104']})
        self.assertIn('or from letter case): "SC-104", "sc-104"',w.slack_text(result))
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(w.main(['--db',str(self.path),'verify']),0)
        self.assertIn('CHECK: request IDs with a space or hidden character, or the same as another apart from one or from letter case: "SC-104", "sc-104".',out.getvalue())

    def test_a_clean_store_has_nothing_to_check_whatever_the_case_of_its_ids(self):
        self.legacy('SC-104','sc-105','Sc-106')
        self.assertEqual(w.ids_to_check(self.store.read()[1]),[])
        self.assertNotIn('request_id_checks',w.report(self.store.read()[0],date(2026,12,2)))

    def test_verify_and_report_name_ids_to_check_and_leave_other_stores_unchanged(self):
        self.legacy('SC-104','SC-104 ','SC-200')
        result=w.report(self.store.read()[0],date(2026,11,11))
        self.assertEqual(result['request_ids_to_check'],['SC-104','SC-104 ']); self.assertEqual(result['total_records'],3)
        self.assertIn('Request IDs to check',w.slack_text(result)); self.assertIn('"SC-104 "',w.slack_text(result))
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(w.main(['--db',str(self.path),'verify']),0)
        self.assertIn('PASS: 3 events; 3 records',out.getvalue()); self.assertIn('CHECK: request IDs',out.getvalue())
        clean=w.EventStore(Path(self.temp.name)/'clean.jsonl'); w.build_demo(clean,self.rules)
        result=w.report(clean.read()[0],date(2026,11,11))
        self.assertNotIn('request_ids_to_check',result); self.assertNotIn('Request IDs to check',w.slack_text(result))
        out=io.StringIO()
        with redirect_stdout(out): self.assertEqual(w.main(['--db',str(clean.path),'verify']),0)
        self.assertNotIn('CHECK',out.getvalue())

    def test_report_counts_and_definitions(self):
        w.build_demo(self.store,self.rules); r=w.report(self.store.read()[0],date(2026,11,11))
        self.assertEqual(r['week_start'],'2026-11-09')
        self.assertEqual((r['total_records'],r['submitted_this_week'],r['executed_this_week'],r['open_count']),(10,2,1,8))
        self.assertEqual(r['overdue_ids'],['SC-002','SC-004','SC-007'])
        self.assertEqual(r['queue_by_stage'],{'Business Approval':2,'Counterparty Signed':1,'Hold':1,'Intake':1,'Legal Review':2,'Ready for Signature':1})
        self.assertEqual(r['queue_by_owner']['senior_legal_001'],1)
        self.assertEqual(r['ageing_days']['SC-004'],14)
        due=[x['id'] for x in r['guarantee_status'] if x['status']=='Due within 30 days']
        self.assertEqual(due,['SC-003','SC-008']); self.assertEqual(r['execution_turnaround_sample_size'],1)
        self.assertEqual(r['review_turnaround_sample_size'],4)
        self.assertIn('No Slack message sent',w.slack_text(r))

    def test_as_of_snapshot_excludes_future_events_and_records(self):
        w.build_demo(self.store,self.rules); r=w.report(self.store.read()[0],date(2026,11,9))
        self.assertEqual(r['total_records'],9); self.assertEqual(r['executed_this_week'],0)
        self.assertEqual(next(x for x in r['rows'] if x['id']=='SC-008')['status'],'Counterparty Signed')

    def test_guarantee_expiry_boundaries_and_rejected_exclusion(self):
        events=[]
        base=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        for n,expiry,status in [(1,'2026-11-11','Intake'),(2,'2026-12-11','Intake'),(3,'2026-12-12','Intake'),(4,'2026-11-10','Intake'),(5,'2026-11-11','Rejected')]:
            r=w.make_record({**base,'id':str(n),'guarantee_required':True,'guarantee_reference':'G','guarantee_expiry_date':expiry},self.rules)
            r['status']=status
            events.append({'at':base['submitted_at'],'record_id':str(n),'record':r})
        ended={'planned_start_date':'2026-10-01','contract_expiry_date':'2026-11-10'}
        for n,expiry,status,extra in [(6,'2026-11-11','Intake',ended),(7,'2026-11-11','Executed',ended),(8,'2026-11-10','Executed',{})]:
            r=w.make_record({**base,**extra,'id':str(n),'guarantee_required':True,'guarantee_reference':'G','guarantee_expiry_date':expiry},self.rules)
            r['status']=status
            events.append({'at':base['submitted_at'],'record_id':str(n),'record':r})
        r=w.report(events,date(2026,11,11)); alerts={g['id']:g['status'] for g in r['guarantee_status']}
        # an open request past its contract end keeps its alert; an executed contract past its end drops out
        self.assertEqual(alerts,{'1':'Due within 30 days','2':'Due within 30 days','3':'Current','4':'Expired','6':'Due within 30 days','8':'Expired'})

    def test_insurance_uses_the_report_date_including_days_zero_and_thirty(self):
        events=w.EventStore(w.ROOT/'demo_events.jsonl').read()[0]
        for as_of,status in [('2027-04-30','Current'),('2027-05-01','Due within 30 days'),
                             ('2027-05-31','Due within 30 days'),('2027-06-01','Expired')]:
            with self.subTest(as_of=as_of):
                r=w.report(events,date.fromisoformat(as_of))
                proof=next(x for x in r['insurance_status'] if x['id']=='SC-008')
                self.assertEqual(proof['status'],status)
                self.assertEqual(proof['next_step'],w.INSURANCE_STEPS.get(status,''))
                self.assertEqual(proof['owner'],'Contract manager (role)' if status!='Current' else '')
                self.assertEqual(r['open_count'],8)

    def test_insurance_end_day_included_then_only_open_requests_remain(self):
        events=w.EventStore(w.ROOT/'demo_events.jsonl').read()[0]
        last=w.report(events,date(2027,6,30))
        self.assertIn('SC-008',{e['id'] for e in last['insurance_status']})
        after=w.report(events,date(2027,7,1))
        self.assertEqual(len(after['insurance_status']),8)
        for row in after['rows']:
            if row['id'] in ('SC-008','SC-009'):
                self.assertEqual((row['insurance_status'],row['insurance_owner'],row['insurance_next_step']),('n.a.','',''))
            else:
                self.assertEqual(row['insurance_status'],'Expired')
                self.assertTrue(row['insurance_owner'].startswith('requester_'))

    def test_missing_insurance_precedes_expiry_and_optional_proof_stays_out(self):
        sample=json.loads((w.ROOT/'example_intakes.json').read_text(encoding='utf-8'))[0]
        rows=[{**sample,'id':str(i),'insurance_reference':ref,'insurance_expiry_date':expiry,
               'insurance_required':required}
              for i,(ref,expiry,required) in enumerate([(' ','2026-10-01',True),('ref','',True),
                                                        ('','',False),('','2026-11-11',True)])]
        self.store.import_intakes(rows,self.rules,'loader')
        r=w.report(self.store.read()[0],date(2026,11,11))
        self.assertEqual(r['insurance_alert_counts'],{'Missing':3,'Expired':0,'Due within 30 days':0})
        self.assertEqual([x['id'] for x in r['insurance_status']],['0','1','3'])
        self.assertEqual(r['rows'][2]['insurance_status'],'Not required')
        self.assertEqual(r['rows'][2]['insurance_next_step'],'')
        self.assertIn('Obtain proof of insurance',w.slack_text(r))
        self.assertIn('reference',r['rows'][0]['document_issues'])

    def test_insurance_history_excludes_later_document_corrections(self):
        w.build_demo(self.store,self.rules)
        self.store.act('SC-001','documents','requester_001','2026-11-12T00:00:00Z',
                       changes={'insurance_reference':''})
        events=self.store.read()[0]
        old=w.report(events,date(2026,11,11))
        self.assertEqual(sum(old['insurance_alert_counts'].values()),0)
        self.assertEqual(len(old['insurance_status']),9)
        new=w.report(events,date(2026,11,12))
        self.assertEqual(new['insurance_alert_counts']['Missing'],1)
        first=new['rows'][0]
        self.assertEqual((first['current_owner'],first['insurance_owner']),('legal_001','requester_001'))
        self.assertEqual(first['insurance_next_step'],'Obtain proof of insurance')
        self.assertEqual(old['queue_by_owner'],new['queue_by_owner'])

    def test_parallel_alerts_do_not_reopen_execution(self):
        events=w.EventStore(w.ROOT/'demo_events.jsonl').read()[0]
        r=w.report(events,date(2027,6,1))
        item=next(x for x in r['rows'] if x['id']=='SC-008')
        self.assertEqual((item['status'],item['current_owner'],item['document_issues']),('Executed','',''))
        self.assertEqual((item['insurance_status'],item['guarantee_status']),('Expired','Expired'))
        self.assertEqual(item['insurance_next_step'],'Obtain current proof of insurance')
        self.assertIn('SC-008 (Executed, Expired, 2027-05-31)',w.slack_text(r))
        self.assertIn('does not verify coverage',w.slack_text(r))

    def test_copied_demo_three_exports_reconcile_and_preserve_events(self):
        shutil.copyfile(w.ROOT/'demo_events.jsonl',self.path)
        before=self.path.read_bytes()
        out=self.path.parent/'exports'
        with redirect_stdout(io.StringIO()):
            code=w.main(['--db',str(self.path),'report','--as-of','2027-05-01','--out-dir',str(out)])
        self.assertEqual(code,0)
        self.assertEqual(self.path.read_bytes(),before)
        parsed=json.loads((out/'weekly_report.json').read_text(encoding='utf-8'))
        self.assertEqual(parsed['insurance_alert_counts'],{'Missing':0,'Expired':4,'Due within 30 days':3})
        with (out/'weekly_register.csv').open(encoding='utf-8',newline='') as source:
            csv_rows={x['id']:x for x in csv.DictReader(source)}
        text=(out/'slack_ready.txt').read_text(encoding='utf-8')
        self.assertEqual(text,w.slack_text(parsed))
        for entry in parsed['insurance_status']:
            row=csv_rows[entry['id']]
            for k in ('status','expiry_date','owner','next_step'):
                self.assertEqual(row['insurance_'+k],entry[k])
            if entry['next_step']:
                self.assertIn(entry['owner']+': '+entry['next_step'],text)

    def test_share_copy_shows_request_ids_to_check_from_the_same_notes_as_the_report(self):
        self.legacy('SC-104','SC-104\u00a0','SC-200'); before=self.path.read_bytes()
        out=self.path.parent/'shared'
        with redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(w.main(['--db',str(self.path),'report','--as-of','2026-12-02','--out-dir',str(out),'--share-copy']),0)
        self.assertEqual(self.path.read_bytes(),before)   # the report writes nothing to the store
        result=json.loads((out/'weekly_report.json').read_text(encoding='utf-8'))
        notes={n['id']:n for n in result['request_id_checks']}
        self.assertEqual(result['request_ids_to_check'],['SC-104','SC-104\u00a0']); self.assertEqual(sorted(notes),['SC-104','SC-104\u00a0'])
        self.assertEqual(notes['SC-104\u00a0']['id_as_stored'],'SC-104[U+00A0]')
        self.assertEqual(notes['SC-104']['check'],'Same as SC-104[U+00A0] apart from a space, a hidden character or letter case')
        self.assertEqual(notes['SC-104\u00a0']['check'],'Holds a space or hidden character. Same as SC-104 apart from a space, a hidden character or letter case')
        self.assertEqual({n['next_step'] for n in notes.values()},{w.ID_DUPLICATE_STEP})
        with next(out.glob('weekly_register_as_of_*')).open(encoding='utf-8',newline='') as source:
            rows={r['id']:r for r in csv.DictReader(source)}
        self.assertEqual(sorted(rows),['SC-104','SC-104\u00a0','SC-200'])   # the ID itself stays as stored
        for key,note in notes.items():
            self.assertEqual((rows[key]['id_as_stored'],rows[key]['id_check'],rows[key]['id_next_step']),(note['id_as_stored'],note['check'],note['next_step']))
            self.assertEqual(rows[key]['status'],'Intake')   # the stored status is not rewritten
        self.assertEqual((rows['SC-200']['id_as_stored'],rows['SC-200']['id_check'],rows['SC-200']['id_next_step']),('SC-200','',''))
        text=(out/'slack_ready.txt').read_text(encoding='utf-8')
        self.assertIn('  SC-104[U+00A0]: '+notes['SC-104\u00a0']['check']+'. '+w.ID_DUPLICATE_STEP,text)
        with (out/'weekly_register.csv').open(encoding='utf-8',newline='') as source:
            self.assertEqual(csv.DictReader(source).fieldnames,list(w.WEEKLY_COLUMNS))   # the import file keeps its columns
        self.assertIn('Request ID notes are in weekly_report.json and slack_ready.txt and in the share copy. weekly_register.csv keeps its fixed columns for import',printed.getvalue())

    def test_several_look_alike_ids_each_name_the_others_and_a_separate_id_is_left_alone(self):
        self.legacy('SC-104','SC-104 ','SC-104\u00a0','SC-104\u3000','SC-105')
        result=w.report(self.store.read()[0],date(2026,12,2)); notes={n['id']:n for n in result['request_id_checks']}
        self.assertEqual(sorted(notes),['SC-104','SC-104 ','SC-104\u00a0','SC-104\u3000'])
        self.assertEqual(notes['SC-104']['check'],'Same as SC-104[U+0020], SC-104[U+00A0], SC-104[U+3000] apart from a space, a hidden character or letter case')
        self.assertEqual(notes['SC-104\u3000']['similar_ids'],['SC-104','SC-104 ','SC-104\u00a0'])
        self.assertNotIn('SC-105',notes)

    def test_a_single_id_with_a_hidden_character_is_worded_apart_from_a_possible_duplicate(self):
        self.legacy('SC-104\u00a0','SC-200')
        result=w.report(self.store.read()[0],date(2026,12,2))
        self.assertEqual(result['request_id_checks'],[{'id':'SC-104\u00a0','id_as_stored':'SC-104[U+00A0]',
            'check':'Holds a space or hidden character. No other stored ID matches it','next_step':w.ID_SINGLE_STEP,'similar_ids':[]}])
        self.assertNotIn('duplicate',w.slack_text(result).split('Request IDs to check')[1].split('Overdue')[0])
        out=self.path.parent/'plain'
        with redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(w.main(['--db',str(self.path),'report','--as-of','2026-12-02','--out-dir',str(out)]),0)
        self.assertIn('has no column for them; add --share-copy for a copy to forward.',printed.getvalue())
        self.assertEqual(sorted(p.name for p in out.iterdir()),['slack_ready.txt','weekly_register.csv','weekly_report.json'])

    def test_empty_weekly_csv_has_insurance_columns(self):
        out=self.path.parent/'exports'
        with redirect_stdout(io.StringIO()):
            self.assertEqual(w.main(['--db',str(self.path),'report','--out-dir',str(out)]),0)
        with (out/'weekly_register.csv').open(encoding='utf-8',newline='') as source:
            csv_rows=csv.DictReader(source)
            self.assertIn('insurance_next_step',csv_rows.fieldnames)
            self.assertEqual(list(csv_rows),[])

    def test_share_copy_keeps_the_utc_report_date_and_leaves_the_register_unchanged(self):
        shutil.copyfile(w.ROOT/'demo_events.jsonl',self.path)
        plain=self.path.parent/'plain'; shared=self.path.parent/'shared'
        with redirect_stdout(io.StringIO()):
            self.assertEqual(w.main(['--db',str(self.path),'report','--as-of','2026-11-11','--out-dir',str(plain)]),0)
        with redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(w.main(['--db',str(self.path),'report','--as-of','2026-11-11','--out-dir',str(shared),'--share-copy']),0)
        self.assertEqual(sorted(p.name for p in plain.iterdir()),['slack_ready.txt','weekly_register.csv','weekly_report.json'])
        self.assertEqual((plain/'weekly_register.csv').read_bytes(),(shared/'weekly_register.csv').read_bytes())
        copy=shared/'weekly_register_as_of_2026-11-11_UTC_event_38.csv'
        self.assertIn('Share copy: '+copy.name,printed.getvalue())
        with (shared/'weekly_register.csv').open(encoding='utf-8',newline='') as source:
            register=list(csv.DictReader(source))
        with copy.open(encoding='utf-8',newline='') as source:
            reader=csv.DictReader(source); rows=list(reader)
        self.assertEqual(reader.fieldnames,list(w.SHARE_COLUMNS)+['id']+list(w.SHARE_ID_COLUMNS)+list(w.WEEKLY_COLUMNS[1:]))
        last=w.EventStore(self.path).read()[0][-1]
        self.assertEqual({(r['as_of_date_utc'],r['log_last_event'],r['log_last_event_sha256'],r['events_counted']) for r in rows},
                         {('2026-11-11','38',last['hash'],'38')})
        for r in rows: self.assertRegex(r['exported_at_utc'],r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
        self.assertEqual([{k:v for k,v in r.items() if k not in w.SHARE_COLUMNS+w.SHARE_ID_COLUMNS} for r in rows],register)
        self.assertEqual({(r['id_as_stored']==r['id'],r['id_check'],r['id_next_step']) for r in rows},{(True,'','')})

    def test_same_day_share_copies_name_their_source_and_sit_side_by_side(self):
        shutil.copyfile(w.ROOT/'demo_events.jsonl',self.path)
        out=self.path.parent/'shared'
        report=lambda as_of: w.main(['--db',str(self.path),'report','--as-of',as_of,'--out-dir',str(out),'--share-copy'])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(report('2026-11-11'),0)
            requester=w.EventStore(self.path).read()[1]['SC-010']['requestor_id']
            self.assertEqual(w.main(['--db',str(self.path),'start','SC-010','--actor',requester,'--at','2026-11-11T10:00:00Z']),0)
            self.assertEqual(report('2026-11-11'),0)
            self.assertEqual(report('2026-11-10'),0)
        self.assertEqual(sorted(p.name for p in out.glob('weekly_register_as_of_*')),
                         ['weekly_register_as_of_2026-11-10_UTC_event_39.csv','weekly_register_as_of_2026-11-11_UTC_event_38.csv',
                          'weekly_register_as_of_2026-11-11_UTC_event_39.csv'])
        def read(name):
            with (out/name).open(encoding='utf-8',newline='') as source:
                rows=list(csv.DictReader(source))
            return {(r['log_last_event'],r['events_counted']) for r in rows},{r['id']:r['status'] for r in rows}
        source,status=read('weekly_register_as_of_2026-11-11_UTC_event_38.csv')
        self.assertEqual(source,{('38','38')}); self.assertEqual(status['SC-010'],'Intake')
        source,status=read('weekly_register_as_of_2026-11-11_UTC_event_39.csv')
        self.assertEqual(source,{('39','39')}); self.assertEqual(status['SC-010'],'Legal Review')
        # the day before leaves out what happened on November 11, including SC-010's intake and start
        source,status=read('weekly_register_as_of_2026-11-10_UTC_event_39.csv')
        self.assertEqual(source,{('39','37')}); self.assertNotIn('SC-010',status)

    def test_empty_share_copy_still_shows_its_date(self):
        out=self.path.parent/'exports'
        with redirect_stdout(io.StringIO()):
            self.assertEqual(w.main(['--db',str(self.path),'report','--as-of','2026-11-11','--out-dir',str(out),'--share-copy']),0)
        with (out/'weekly_register_as_of_2026-11-11_UTC_event_0.csv').open(encoding='utf-8',newline='') as source:
            reader=csv.DictReader(source)
            self.assertEqual(reader.fieldnames[:5],list(w.SHARE_COLUMNS))
            self.assertEqual(list(reader),[])

    def test_empty_report_has_no_fabricated_turnaround(self):
        r=w.report([],date(2026,11,11)); self.assertEqual(r['total_records'],0)
        self.assertIsNone(r['mean_execution_turnaround_days']); self.assertEqual(r['execution_turnaround_sample_size'],0)

if __name__=='__main__': unittest.main(verbosity=2)
