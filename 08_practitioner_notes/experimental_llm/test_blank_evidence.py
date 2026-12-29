"""The scorer on its own: a finding without a readable quotation or reason, and the rule missing from an issue group.

Run with python3 test_blank_evidence.py. The saved response, the keys and the saved counts stay as they are.
"""
import copy
import json
import unittest

import evaluate_exploration as evaluation

BLANKS = ('', ' ', '   ', '\u3000', '\u200b')


class BlankEvidence(unittest.TestCase):
    def setUp(self):
        read = lambda name: json.loads((evaluation.ROOT / name).read_text(encoding='utf-8'))
        self.given = [read(n) for n in ('documents.json', 'provisional_answer_key.json', 'adjudicated_answer_key.json',
                                        'raw_model_response.json', 'adjudication_record.json')]

    def score(self, change=None):
        given = copy.deepcopy(self.given)
        if change:
            change(given[3]['reviews'], given[4])
        return evaluation.score_reviews(*given)

    def test_a_blank_quotation_or_reason_is_refused(self):
        for field in ('quote', 'reason'):
            for blank in BLANKS:
                with self.subTest(field=field, value=blank):
                    with self.assertRaisesRegex(ValueError, 'Empty finding evidence or reason'):
                        self.score(lambda reviews, record: reviews[1]['findings'][0].update({field: blank}))

    def test_the_author_record_needs_readable_evidence_too(self):
        for field, message in (('quote', 'quote does not match'), ('reason', 'reason is missing')):
            for blank in BLANKS:
                with self.subTest(field=field, value=blank):
                    with self.assertRaisesRegex(ValueError, message):
                        self.score(lambda reviews, record: record['decisions'][0].update({field: blank}))

    def test_a_group_names_the_rule_that_is_missing(self):
        self.assertTrue(all(g['missing_rule_ids'] == [] for g in self.score()[2]))
        for kept, missing, pairs, groups, complete in (('PURPOSE', ['RESIDUALS'], 7, 6, 5), ('RESIDUALS', ['PURPOSE'], 7, 6, 5),
                                                       (None, ['PURPOSE', 'RESIDUALS'], 6, 5, 5)):
            with self.subTest(kept=kept):
                def change(reviews, record):
                    reviews[3]['findings'] = [f for f in reviews[3]['findings'] if f['rule_id'] == kept]
                metrics, _, rows = self.score(change)
                group = next(g for g in rows if g['document_id'] == 'A04')
                self.assertEqual((group['primary_rule_id'], sorted(group['missing_rule_ids'])), ('RESIDUALS', missing))
                self.assertEqual((metrics['adjudicated_key_pairs_supported'], metrics['supported_actionable_issue_groups'],
                                  metrics['issue_groups_with_all_labels_supported']), (pairs, groups, complete))


if __name__ == '__main__':
    unittest.main()
