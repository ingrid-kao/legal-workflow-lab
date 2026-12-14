"""Independent W13 boundary check. Run from toolkit with Python 3.10+.

Keeps the published 12-case dataset unchanged. All identifiers are fictional.
The test uses a fresh in-memory database, even if operations.db is present.
"""
import json
import unittest
from run import ROOT, Program, ProgramError, ClosureBlocked, load_json


class DecisionRevision(unittest.TestCase):
    def setUp(self):
        cfg = load_json(ROOT / 'config.json')
        self.program = p = Program(':memory:', cfg, load_json(ROOT / 'canonical_field_mapping.json'))
        self.addCleanup(p.db.close)
        intake = dict(load_json(ROOT / 'fixtures/external_intake.json')[0],
                      ticket_id='external-W13', subject='Fictional revised legal instruction',
                      source_ref='fixture://sanitized/W13')
        self.case = c = p.intake(intake)
        self.owner = cfg['routing'][intake['case_kind']]['suggested_owner']
        p.assign(c, self.owner)
        p.accept_handoff(c, self.owner)
        p.record_decision(c, 'D1')
        p.record_execution(c, 'R1', self.owner, decision_revision=1)

    def test_revised_instruction_same_source(self):
        p, c = self.program, self.case
        p.record_decision(c, 'D2')
        row = p.row(c)
        self.assertEqual(row['source_version'], 'v1')
        self.assertEqual(row['decision_revision'], 2)
        self.assertIsNone(row['execution_receipt_ref'])
        with self.assertRaises(ClosureBlocked) as stop:
            p.close(c)
        self.assertEqual(stop.exception.reasons, ['current_execution_receipt_missing'])
        self.assertEqual(p.row(c)['state'], 'blocked')
        for revision in (None, 1):
            with self.assertRaisesRegex(ProgramError, 'CURRENT_DECISION_REVISION_REQUIRED'):
                p.record_execution(c, 'R2', self.owner, decision_revision=revision)
        with self.assertRaisesRegex(ProgramError, 'FRESH_RECEIPT_REFERENCE_REQUIRED'):
            p.record_execution(c, 'R1', self.owner, decision_revision=2)
        self.assertIsNone(p.row(c)['execution_receipt_ref'])
        p.record_execution(c, 'R2', self.owner, decision_revision=2)
        p.close(c)
        self.assertEqual(p.row(c)['state'], 'closed')
        entries = [json.loads(evt['details_json']) for evt in
                   p.db.execute("SELECT details_json FROM audit_events WHERE case_id=? "
                                "AND event_type='execution_recorded' ORDER BY event_id", (c,))]
        self.assertEqual([(item['decision_ref'], item['receipt_ref']) for item in entries],
                         [('D1', 'R1'), ('D2', 'R2')])

    def test_repeated_entry_is_idempotent(self):
        p, c = self.program, self.case
        p.record_decision(c, 'D1')
        self.assertEqual(p.row(c)['decision_revision'], 1)
        self.assertEqual(p.row(c)['execution_receipt_ref'], 'R1')
        p.close(c)
        self.assertEqual(p.row(c)['state'], 'closed')

    def test_return_to_an_earlier_instruction(self):
        p, c = self.program, self.case
        p.record_decision(c, 'D2')
        p.record_decision(c, 'D1')
        self.assertEqual(p.row(c)['decision_revision'], 3)
        with self.assertRaisesRegex(ProgramError, 'FRESH_RECEIPT_REFERENCE_REQUIRED'):
            p.record_execution(c, 'R1', self.owner, decision_revision=3)
        with self.assertRaises(ClosureBlocked):
            p.close(c)

    def test_current_source_cannot_hide_stale_receipt_revision(self):
        p, c = self.program, self.case
        p.record_decision(c, 'D2')
        p.update(c, execution_receipt_ref='R1', execution_source_version='v1',
                 receipt_decision_revision=1)
        with self.assertRaises(ClosureBlocked):
            p.close(c)


if __name__ == '__main__':
    unittest.main(verbosity=2)
