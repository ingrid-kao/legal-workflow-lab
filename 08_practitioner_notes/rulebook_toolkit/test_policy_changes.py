"""A policy that changes under the same version, and quotations with nothing to read.

Run with python3 test_policy_changes.py. Standard library, fictional inputs only. Nothing here changes the saved policies.
"""
from copy import deepcopy
import unittest

from run import ROOT, evaluate, read_json, review_context, review_freshness


class PolicyChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {row['case_id']: row for row in read_json(ROOT / 'fixtures/annotated_scenarios.json')}
        cls.docs = {row['document_id']: row for row in read_json(ROOT / 'fixtures/source_documents.json')}
        cls.policy = read_json(ROOT / 'policies/v2.json')

    def compare(self, change, case_id='S06'):
        """The earlier review of a case against the policy after a change: (status, reason, result under the changed policy)."""
        case = self.cases[case_id]
        source = self.docs[case['document_id']]
        prior = review_context(case, source, self.policy)
        changed = deepcopy(self.policy)
        change(changed)
        fresh = review_freshness(prior, review_context(case, source, changed))
        self.assertEqual(prior, review_context(case, source, self.policy))  # the earlier record stays as it was
        return fresh['status'], fresh['reason'], evaluate(case, source, changed)['aggregate']

    def test_threshold_changed_under_the_same_version(self):
        def months(value, version='2.0'):
            return lambda p: (p['duration']['class_minimum_months'].update(source_code=value), p.update(version=version))
        self.assertEqual(self.compare(lambda p: None), ('CURRENT', 'same_policy_source_and_annotations', 'ESCALATE'))
        self.assertEqual(self.compare(months(59)), ('RECHECK_REQUIRED', 'policy_terms_sha256_changed', 'POLICY_MATCH'))
        self.assertEqual(self.compare(months(61)), ('RECHECK_REQUIRED', 'policy_terms_sha256_changed', 'ESCALATE'))
        self.assertEqual(self.compare(months(59, '2.1'))[:2], ('RECHECK_REQUIRED', 'policy_version_changed;policy_terms_sha256_changed'))
        self.assertEqual(self.compare(months(60, '2.1'))[:2], ('RECHECK_REQUIRED', 'policy_version_changed'))

    def test_every_other_instruction_counts(self):
        for change in (lambda p: p['duration'].update(required_start='effective_date'), lambda p: p['duration'].update(minimum_months=24),
                       lambda p: p['duration'].update(mixed_class_outcome='ESCALATE'), lambda p: p.update(scope='SOW'),
                       lambda p: p.update(permitted_purpose='any_business'), lambda p: p.update(allow_unrestricted_residuals=True)):
            case, source = self.cases['S01'], self.docs['D01']
            changed = deepcopy(self.policy)
            change(changed)
            fresh = review_freshness(review_context(case, source, self.policy), review_context(case, source, changed))
            self.assertEqual(fresh, {'status': 'RECHECK_REQUIRED', 'reason': 'policy_terms_sha256_changed'})

    def test_approval_and_effective_date_are_reported_apart(self):
        for field, value in (('approval_reference', 'FICTIONAL-NEXT'), ('effective_date', '2026-11-12'), ('policy_owner_role', 'procurement')):
            self.assertEqual(self.compare(lambda p: p.update({field: value}))[:2], ('RECHECK_REQUIRED', 'policy_basis_sha256_changed'))

    def test_a_policy_without_its_basis_is_never_current(self):
        case = self.cases['S06']
        source = self.docs[case['document_id']]
        for blank in ('', '   ', '\u3000', None):
            policy = dict(self.policy, approval_reference=blank)
            context = review_context(case, source, policy)
            self.assertEqual(review_freshness(context, context), {'status': 'RECHECK_REQUIRED', 'reason': 'policy_basis_sha256_missing'})

    def test_a_record_from_before_the_policy_hash(self):
        case = self.cases['S06']
        current = review_context(case, self.docs[case['document_id']], self.policy)
        earlier = {k: v for k, v in current.items() if not k.startswith('policy_') or k == 'policy_version'}
        self.assertEqual(review_freshness(earlier, current), {'status': 'RECHECK_REQUIRED', 'reason': 'policy_terms_sha256_missing;policy_basis_sha256_missing'})

    def test_the_note_and_the_order_of_fields_do_not_count(self):
        self.assertEqual(self.compare(lambda p: p.update(scope_note='Another note for readers.'))[0], 'CURRENT')
        case = self.cases['S06']
        source = self.docs[case['document_id']]
        turned = dict(reversed(self.policy.items()))
        self.assertEqual(review_context(case, source, turned), review_context(case, source, self.policy))

    def test_a_blank_quotation_supports_nothing(self):
        case = self.cases['S02']
        source = self.docs[case['document_id']]
        self.assertEqual(evaluate(case, source, self.policy)['aggregate'], 'POLICY_MATCH')
        for quote, expected in (('', 'NEEDS_REVIEW'), (' ', 'NEEDS_REVIEW'), ('   ', 'NEEDS_REVIEW'), ('\u3000', 'NEEDS_REVIEW'),
                                ('\u200b', 'NEEDS_REVIEW'), ('The document never said this.', 'NEEDS_REVIEW'), ('36 months', 'POLICY_MATCH')):
            with self.subTest(quote=quote):
                changed = deepcopy(case)
                changed['facts']['duration_months']['quote'] = quote
                self.assertEqual(evaluate(changed, source, self.policy)['aggregate'], expected)


if __name__ == '__main__':
    unittest.main()
