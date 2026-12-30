"""Quotations, policy identity and required fields in the saved scorer. No model or network calls.
Every change is made in a temporary copy. The saved reviews stay intact."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
HELD, DEVELOPMENT = 'v2_heldout', 'v1_development'
REPORTS = ('document_scores.csv', 'results_summary.json', 'evidence_checks.csv')
AT = 'v2_heldout / NDA-18 / SOURCE_COMPLETENESS'
POLICY, LABELS = 'policy/nda_demo_policy.json', 'evaluation/reference_labels.json'


class SavedReviewRules(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def score(self, change=None, files=None):
        """Score a fresh copy after one change: change(NDA-18, its finding, every held-out review)."""
        work = Path(tempfile.mkdtemp(dir=self.root))
        for folder in ('inputs', 'policy', 'evaluation'):
            shutil.copytree(ROOT / folder, work / folder)
        (work / 'scripts').mkdir()
        for name in ('score_saved_results.py', 'quote_check.py'):
            shutil.copy2(HERE / name, work / 'scripts')
        for name in REPORTS:
            (work / 'evaluation' / name).write_text('unchanged prior run')
        if change:
            self.edit(work, f'evaluation/saved_reviews/{HELD}.json', lambda reviews: change(self.nda18(reviews), self.nda18(reviews)['issues'][0], reviews))
        for path, edit in (files or {}).items():
            self.edit(work, path, edit)
        done = subprocess.run([sys.executable, '-B', str(work / 'scripts/score_saved_results.py')], capture_output=True, text=True, encoding='utf-8')
        kept = all((work / 'evaluation' / name).read_text() == 'unchanged prior run' for name in REPORTS)
        return done, kept

    @staticmethod
    def nda18(reviews):
        return next(r for r in reviews if r['document_id'] == 'NDA-18')

    @staticmethod
    def edit(work, path, change):
        if path.endswith('.txt'):
            (work / path).write_text(change((work / path).read_text(encoding='utf-8')), encoding='utf-8')
            return
        data = json.loads((work / path).read_text(encoding='utf-8'))
        change(data)
        (work / path).write_text(json.dumps(data), encoding='utf-8')

    def counted(self, change, supported, *lines, **counts):
        done, kept = self.score(change)
        self.assertEqual((done.returncode, kept), (0, False), done.stderr)
        held = next(r for r in json.loads(done.stdout) if r['review'] == HELD)
        self.assertEqual(held['supported_matches'], supported, done.stderr)
        for name, value in counts.items():
            self.assertEqual(held[name], value, name)
        for line in lines:
            self.assertIn(line, done.stderr)
        if not lines:
            self.assertEqual(done.stderr, '')

    def stopped(self, *lines, change=None, files=None):
        done, kept = self.score(change, files)
        self.assertEqual((done.returncode, done.stdout, kept), (1, '', True), done.stderr)
        for line in lines:
            self.assertIn(line, done.stderr)
        self.assertIn('Scoring stopped. No reports were refreshed.', done.stderr)
        self.assertNotIn('Traceback', done.stderr)

    def test_a_quotation_with_nothing_to_check_is_not_a_match(self):
        for quote in (' ', '', '    ', '\n', '\u3000', '\u00a0', '.', '...', '\u201c\u201d', 'the', 'and the', 'T', None):
            with self.subTest(quote=quote):
                self.counted(lambda r, f, _: f.update(source_quote=quote), 15,
                             f'{AT}: source_quote has no words or numbers to check', unsupported_quotes=1)

    def test_a_short_quotation_with_content_is_kept(self):
        for quote in ('Appendix T has not been supplied.', 'Appendix T', 'two years'):
            with self.subTest(quote=quote):
                self.counted(lambda r, f, _: f.update(source_quote=quote), 16, unsupported_quotes=0, wrong_locations=0)

    def test_absent_cut_and_misplaced_quotations_are_told_apart(self):
        for fields, line in (({'source_quote': 'The supplied Appendix T is signed by both parties.'}, 'source_quote is not in the agreement'),
                             ({'source_quote': 'ppendix T has not been supplied.'}, 'source_quote is not in the agreement'),
                             ({'source_locator': 'Section 1'}, 'source_quote is in the agreement but not in Section 1'),
                             ({'source_locator': 'Section 99'}, 'source_locator Section 99 is not a Section of the agreement')):
            with self.subTest(fields=fields):
                self.counted(lambda r, f, _: f.update(fields), 15, f'{AT}: {line}')

    def test_a_real_quotation_from_another_section_is_named_for_a_person_to_read(self):
        self.counted(lambda r, f, _: f.update(source_quote='No purchase or supply commitment is created.', source_locator='Section 1'), 16,
                     f'{AT}: quotes Section 1, the reference quotes Section 5')

    def test_every_file_names_the_same_policy(self):
        other = {'policy_id': 'NDA-DEMO-2.0'}
        wrong = 'policy_id is "NDA-DEMO-2.0", the policy file has "NDA-DEMO-1.0"'
        self.stopped(f'v2_heldout / NDA-18: {wrong}', change=lambda r, f, _: r.update(other))
        self.stopped('v2_heldout / NDA-18: missing policy_id', change=lambda r, f, _: r.pop('policy_id'))
        self.stopped(f'v2_heldout / NDA-06: {wrong}', f'v2_heldout / NDA-20: {wrong}', change=lambda r, f, every: [x.update(other) for x in every])
        self.stopped(f'v1_development / NDA-01: {wrong}', files={f'evaluation/saved_reviews/{DEVELOPMENT}.json': lambda d: d[0].update(other)})
        for path, line in ((POLICY, f'{LABELS}: policy_id is "NDA-DEMO-1.0", {POLICY} has "NDA-DEMO-2.0"'),
                           (LABELS, f'{LABELS}: policy_id is "NDA-DEMO-2.0", {POLICY} has "NDA-DEMO-1.0"')):
            self.stopped(line, files={path: lambda d: d.update(other)})
            self.stopped(f'{path}: missing policy_id', files={path: lambda d: d.pop('policy_id')})
            for value, reason in ((None, 'null'), ('', 'blank'), ('   ', 'blank'), ('\n', 'blank'), (7, 'not text')):
                with self.subTest(path=path, value=value):
                    self.stopped(f'{path}: policy_id is {reason}', files={path: lambda d: d.update(policy_id=value)})

    def test_required_fields_are_filled_in(self):
        for field in ('finding', 'proposed_action', 'approval_owner'):
            for value in ('', '  ', '-', None):
                with self.subTest(field=field, value=value):
                    self.stopped(f'{AT}: {field} is blank', change=lambda r, f, _: f.update({field: value}))
        self.stopped(f'{AT}: missing proposed_action', change=lambda r, f, _: f.pop('proposed_action'))
        self.stopped(f'{AT}: missing source_quote', change=lambda r, f, _: f.pop('source_quote'))
        self.stopped('v2_heldout / NDA-18: missing risk', change=lambda r, f, _: r.pop('risk'))
        for path, field in ((POLICY, 'rules'), (LABELS, 'cases'), (LABELS, 'review_credit')):
            with self.subTest(path=path, field=field):
                self.stopped(f'{path}: missing {field}', files={path: lambda d: d.pop(field)})
                self.stopped(f'{path}: {field} is empty or not', files={path: lambda d: d.update({field: None})})
        self.stopped(f'{LABELS} / NDA-01: missing split', files={LABELS: lambda d: d['cases'][0].pop('split')})

    def test_the_set_is_complete_and_the_agreements_are_the_ones_labelled(self):
        self.stopped('v2_heldout: NDA-18 is missing', change=lambda r, f, every: every.remove(r))
        self.stopped('v2_heldout: NDA-18 appears more than once', change=lambda r, f, every: every.append(r))
        self.stopped(f'{AT}: more than one finding under this rule', change=lambda r, f, _: r['issues'].append(dict(f)))
        self.stopped('v2_heldout / NDA-18 / INVENTED: is not a rule of the policy', change=lambda r, f, _: f.update(rule_id='INVENTED'))
        self.stopped('inputs/heldout/NDA-18.txt: the agreement differs from the reference record',
                     files={'inputs/heldout/NDA-18.txt': lambda text: text + '\nSynthetic control.\n'})

    def test_a_full_count_does_not_hide_the_other_differences(self):
        self.counted(lambda r, f, _: f.update(severity='RED'), 16, f'{AT}: severity is RED, the reference has YELLOW', severity_differences=1)
        self.counted(lambda r, f, _: r.update(review_status='REVIEW_READY'), 16,
                     'v2_heldout / NDA-18: review_status is REVIEW_READY, the reference has NEED_SOURCE', status_differences=1)
        self.counted(lambda r, f, _: r.update(risk='GREEN'), 16, 'v2_heldout / NDA-18: risk is GREEN, the reference has YELLOW', route_differences=1)
        self.counted(lambda r, f, _: r.update(issues=[]), 15, f'{AT}: no supported finding for this reference issue')
        self.counted(lambda r, f, _: r.update(human_review_required=False), 16, 'v2_heldout / NDA-18: human_review_required is false, not true', human_gate_errors=1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
