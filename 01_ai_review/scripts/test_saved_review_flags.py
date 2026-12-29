"""Exercise the saved scorer in temporary directories. No model or network calls."""
from pathlib import Path
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCORER = Path(__file__).with_name('score_saved_results.py')
RULE = Path(__file__).with_name('quote_check.py')
SAVED = Path('evaluation/saved_reviews/v2_heldout.json')
REPORTS = ('document_scores.csv', 'results_summary.json', 'evidence_checks.csv')


class SavedReviewFlags(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in ('inputs', 'policy', 'evaluation'):
            shutil.copytree(ROOT / folder, self.root / folder)
        self.scorer = self.root / 'scripts' / SCORER.name
        self.scorer.parent.mkdir()
        shutil.copy2(SCORER, self.scorer)
        shutil.copy2(RULE, self.scorer.parent)
        self.reviews = json.loads((self.root / SAVED).read_text(encoding='utf-8'))
        self.record = self.reviews[0]

    def score(self):
        (self.root / SAVED).write_text(json.dumps(self.reviews), encoding='utf-8')
        return subprocess.run([sys.executable, '-B', str(self.scorer)], capture_output=True, text=True)

    def check_present(self, value, expected):
        self.record['human_review_required'] = value
        res = self.score()
        self.assertEqual(res.returncode, 0, res.stderr)
        with (self.root / 'evaluation' / REPORTS[0]).open(newline='') as f:
            rows = list(csv.DictReader(f))
        row, = (r for r in rows if r['review'] == 'v2_heldout'
                and r['document_id'] == self.record['document_id'])
        self.assertEqual(int(row['human_gate_errors']), expected)
        held, = (r for r in json.loads(res.stdout) if r['review'] == 'v2_heldout')
        self.assertEqual(held['human_gate_errors'], expected)
        self.assertEqual((held['documents'], held['supported_matches']), (15, 16))

    def test_true(self):
        self.check_present(True, 0)
        for name in REPORTS:
            self.assertEqual((self.root / 'evaluation' / name).read_bytes(),
                             (ROOT / 'evaluation' / name).read_bytes())

    def test_false(self):
        self.check_present(False, 1)

    def test_null(self):
        self.check_present(None, 1)

    def test_omitted(self):
        del self.record['human_review_required']
        for name in REPORTS:
            (self.root / 'evaluation' / name).write_text('unchanged prior run')
        res = self.score()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn('v2_heldout / ' + self.record['document_id'] + ': missing human_review_required', res.stderr)
        for name in REPORTS:
            self.assertEqual((self.root / 'evaluation' / name).read_text(), 'unchanged prior run')


if __name__ == '__main__':
    unittest.main(verbosity=2)
