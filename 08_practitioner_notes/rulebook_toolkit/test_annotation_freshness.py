"""Run with python3 test_annotation_freshness.py. Standard library, fictional inputs only."""
from copy import deepcopy
import unittest

from run import ROOT, annotation_digest, evaluate, read_json, review_context, review_freshness


class AnnotationChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {row['case_id']: row for row in read_json(ROOT / 'fixtures/annotated_scenarios.json')}
        cls.docs = {row['document_id']: row for row in read_json(ROOT / 'fixtures/source_documents.json')}
        cls.v1 = read_json(ROOT / 'policies/v1.json')
        cls.v2 = read_json(ROOT / 'policies/v2.json')

    def setUp(self):
        self.case = deepcopy(self.cases['S02'])
        self.doc = self.docs[self.case['document_id']]
        self.prior = review_context(self.case, self.doc, self.v2)

    def test_dispute(self):
        for cid, initial_v2 in [('S02', 'POLICY_MATCH'), ('S05', 'ESCALATE')]:
            with self.subTest(case=cid):
                original = self.cases[cid]
                source = self.docs[original['document_id']]
                amended = deepcopy(original)
                amended['facts']['information_class']['conflicting'] = True
                for policy, before, after in [(self.v1, 'POLICY_MATCH', 'POLICY_MATCH'),
                                               (self.v2, initial_v2, 'NEEDS_REVIEW')]:
                    prior = review_context(original, source, policy)
                    current = review_context(amended, source, policy)
                    self.assertEqual([k for k in prior if prior[k] != current[k]], ['annotation_sha256'])
                    self.assertEqual(review_freshness(prior, current),
                                     {'status': 'RECHECK_REQUIRED', 'reason': 'annotation_sha256_changed'})
                    self.assertEqual(evaluate(original, source, policy)['aggregate'], before)
                    self.assertEqual(evaluate(amended, source, policy)['aggregate'], after)
                    self.assertEqual(prior, review_context(original, source, policy))

    def test_each_annotation_component(self):
        for key, value in [('clause_id', 'C4'), ('source_version', '0'), ('quote', 'other wording'),
                           ('value', 'source_code'), ('conflicting', True)]:
            with self.subTest(field=key):
                altered = deepcopy(self.case)
                altered['facts']['information_class'][key] = value
                self.assertNotEqual(annotation_digest(altered), annotation_digest(self.case))

    def test_record_order_and_answer_key(self):
        self.case['facts'] = dict(reversed(self.case['facts'].items()))
        self.case['expected'] = {}
        self.assertEqual(review_freshness(self.prior, review_context(self.case, self.doc, self.v2))['status'], 'CURRENT')

    def test_missing_or_invalid_digest(self):
        for value in (None, '', 0, 'g' * 64, 'abc'):
            malformed = {**self.prior, 'annotation_sha256': value}
            self.assertEqual(review_freshness(malformed, malformed)['status'], 'RECHECK_REQUIRED')
        legacy = self.prior.copy()
        del legacy['annotation_sha256']
        self.assertEqual(review_freshness(legacy, legacy)['status'], 'RECHECK_REQUIRED')
        self.assertEqual(review_freshness(legacy, self.prior)['reason'], 'annotation_sha256_missing')

    def test_unrelated_document(self):
        with self.assertRaises(ValueError):
            review_context(self.case, self.docs['D05'], self.v2)

    def test_concurrent_changes(self):
        self.case['facts']['purpose']['conflicting'] = True
        current = review_context(self.case, self.doc, self.v1)
        self.assertEqual(review_freshness(self.prior, current)['reason'],
                         'policy_version_changed;policy_terms_sha256_changed;policy_basis_sha256_changed;annotation_sha256_changed')


if __name__ == '__main__':
    unittest.main()
