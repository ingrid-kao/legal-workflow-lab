"""Records with a gap: blank versions and references, times without a zone, ticket numbers that look alike.

Run from toolkit with Python 3.10+. Fictional records in memory only; the twelve published scenarios stay as they are.
"""
import copy
import json
import os
import time
import unittest
from run import ROOT, ClosureBlocked, Program, ProgramError, load_json, validate_output

BLANKS = ('', '   ', '\u3000', '\u200b', None, 7)  # empty, spaces, a full-width space, an invisible character, not text


class RecordChecks(unittest.TestCase):
    def setUp(self):
        self.config = load_json(ROOT / 'config.json')
        self.mapping = load_json(ROOT / 'canonical_field_mapping.json')
        self.base = load_json(ROOT / 'fixtures/external_intake.json')[0]
        self.owner = self.config['routing'][self.base['case_kind']]['suggested_owner']

    def new(self, **config):
        program = Program(':memory:', dict(copy.deepcopy(self.config), **config), self.mapping)
        self.addCleanup(program.db.close)
        return program

    def ready(self, **fields):
        """A case with an accepted owner, decision D1 and receipt R1."""
        p = self.new()
        c = p.intake(dict(self.base, **fields))
        p.assign(c, self.owner)
        p.accept_handoff(c, self.owner)
        p.record_decision(c, 'D1')
        p.record_execution(c, 'R1', self.owner)
        return p, c

    def state(self, p):
        return [[tuple(r) for r in p.db.execute('SELECT * FROM ' + t)] for t in ('cases', 'audit_events')]

    def refused(self, p, code, call, *args, **kwargs):
        """The call stops with this code and leaves every record as it was."""
        before = self.state(p)
        with self.assertRaisesRegex(ProgramError, code):
            call(*args, **kwargs)
        self.assertEqual(self.state(p), before)

    def test_new_version_needs_a_version_and_a_reference(self):
        p, c = self.ready()
        for blank in BLANKS:
            with self.subTest(value=blank):
                self.refused(p, 'SOURCE_VERSION_REQUIRED', p.update_source, c, blank, 'fixture://case/v2')
                self.refused(p, 'SOURCE_REFERENCE_REQUIRED', p.update_source, c, 'v2', blank)
        p.close(c)
        self.assertEqual(p.row(c)['state'], 'closed')

    def test_the_same_version_is_not_a_new_one(self):
        p, c = self.ready()
        for version in ('v1', 'v1 ', '\u3000v1', 'v1\u200b', 'V1'):
            with self.subTest(version=version):
                self.refused(p, 'NEW_SOURCE_VERSION_REQUIRED', p.update_source, c, version, 'fixture://case/v1')

    def test_a_complete_version_needs_its_own_decision_and_receipt(self):
        p, c = self.ready()
        first = p.row(c)['source_ref']
        p.update_source(c, ' v2 ', 'fixture://case/v2')
        self.assertEqual((p.row(c)['source_version'], p.row(c)['source_ref']), ('v2', 'fixture://case/v2'))
        with self.assertRaises(ClosureBlocked):
            p.close(c)
        p.record_decision(c, 'D2')
        p.record_execution(c, 'R2', self.owner, decision_revision=2)
        p.close(c)
        change = json.loads(p.db.execute("SELECT details_json FROM audit_events WHERE event_type LIKE 'source_changed%'").fetchone()[0])
        self.assertEqual((change['previous_version'], change['previous_ref'], change['new_ref']), ('v1', first, 'fixture://case/v2'))

    def test_a_preservation_decision_needs_its_basis(self):
        p, c = self.ready()
        p.request_preservation(c)
        for blank in BLANKS:
            self.refused(p, 'PRESERVATION_DECISION_REQUIRED', p.decide_preservation, c, 'active', blank, 'records', '2026-11-11T12:00:00Z')
        self.refused(p, 'PRESERVATION_OWNER_REQUIRED', p.decide_preservation, c, 'active', 'P1', '   ', '2026-11-11T12:00:00Z')
        self.refused(p, 'TIME_ZONE_REQUIRED', p.decide_preservation, c, 'active', 'P1', 'records', '2026-11-11T12:00:00')
        for unreadable in ('', 'next week', '2026-11-31T12:00:00Z'):
            self.refused(p, 'TIME_FORMAT', p.decide_preservation, c, 'active', 'P1', 'records', unreadable)
        p.decide_preservation(c, 'active', 'P1', 'records', '2026-11-11T20:00:00+08:00')
        self.assertEqual(p.row(c)['preservation_next_review'], '2026-11-11T12:00:00Z')
        with self.assertRaises(ClosureBlocked) as stop:
            p.close(c)
        self.assertEqual(stop.exception.reasons, ['preservation_custodian_not_accepted'])
        p.accept_preservation(c, 'records')
        p.close(c)
        self.assertEqual(p.row(c)['state'], 'closed')

    def test_closing_lists_gaps_in_an_older_record(self):
        p, c = self.ready()
        p.decide_preservation(c, 'active', 'P1', 'records', '2026-11-11T12:00:00Z')
        p.accept_preservation(c, 'records')
        p.update(c, source_ref='   ', preservation_decision_ref='\u3000', preservation_next_review='2026-11-11T12:00:00')
        with self.assertRaises(ClosureBlocked) as stop:
            p.close(c)
        self.assertEqual(stop.exception.reasons, ['source_reference_missing', 'preservation_next_review_missing_or_due',
                                                  'preservation_decision_reference_missing'])
        # The missing reference can be supplied for the version on file. Counsel then decides again.
        p.update_source(c, 'v1', 'fixture://case/v1')
        self.assertIsNone(p.row(c)['decision_evidence_ref'])

    def test_a_time_needs_its_zone_on_every_computer(self):
        zones = ('UTC0', 'MST7', 'CST-8') if hasattr(time, 'tzset') else (None,)
        self.addCleanup(self.zone, os.environ.get('TZ'))
        for zone in zones:
            self.zone(zone)
            p = self.new()
            self.refused(p, 'TIME_ZONE_REQUIRED', p.intake, dict(self.base, reported_at='2026-11-08T10:00:00'))
            for n, moment in enumerate(('2026-11-08T10:00:00-07:00', '2026-11-08T17:00:00Z', '2026-11-09T01:00:00+08:00')):
                with self.subTest(zone=zone, moment=moment):
                    c = p.intake(dict(self.base, ticket_id='PHX-%d' % n, reported_at=moment))
                    self.assertEqual(p.row(c)['due_at'], '2026-11-10T17:00:00Z')
            exact = p.intake(dict(self.base, ticket_id='PHX-9', reported_at='2026-11-08T12:00:00Z'))
            self.assertEqual(p.row(exact)['due_at'], self.config['as_of'])
            self.assertEqual(p.report()['overdue_cases'], [])

    @staticmethod
    def zone(name):
        if hasattr(time, 'tzset'):
            os.environ.pop('TZ', None) if name is None else os.environ.update(TZ=name)
            time.tzset()

    def test_one_moment_in_another_offset_is_the_same_request(self):
        p = self.new()
        c = p.intake(dict(self.base, reported_at='2026-11-08T10:00:00-07:00'))
        self.assertEqual(p.intake(dict(self.base, reported_at='2026-11-09T01:00:00+08:00')), c)
        kept = json.loads(p.db.execute("SELECT details_json FROM audit_events WHERE event_type = 'intake_created'").fetchone()[0])
        self.assertEqual(kept['reported_at'], '2026-11-08T10:00:00-07:00')

    def test_the_report_clock_needs_a_zone_too(self):
        late = dict(self.base, reported_at='2026-11-08T10:00:00Z')
        lists = []
        for clock in ('2026-11-10T12:00:00Z', '2026-11-10T05:00:00-07:00'):
            p = self.new(as_of=clock)
            p.intake(late)
            lists.append(p.report()['overdue_cases'])
        self.assertEqual(lists[0], lists[1])
        self.assertEqual(lists[0][0]['synthetic_age_hours'], 50)
        with self.assertRaisesRegex(ProgramError, 'TIME_ZONE_REQUIRED'):
            self.new(as_of='2026-11-10T12:00:00')

    def test_ticket_numbers_from_two_sources(self):
        p = self.new()
        first = p.intake(dict(self.base, ticket_id='PHX-042'))
        second = p.intake(dict(self.base, ticket_id='TPE-042'))
        self.assertEqual((first, second), ('CASE-PHX-042', 'CASE-TPE-042'))
        self.assertEqual(p.intake(dict(self.base, ticket_id='PHX-042')), first)
        with self.assertRaisesRegex(ProgramError, 'IDEMPOTENCY_CONFLICT'):
            p.intake(dict(self.base, ticket_id='PHX-042', subject='changed'))
        for alike in ('phx-042', 'external-PHX-042'):
            with self.assertRaisesRegex(ProgramError, 'CASE_ID_CONFLICT.*PHX-042'):
                p.intake(dict(self.base, ticket_id=alike))
        self.assertEqual(p.report()['total_cases'], 2)
        self.assertEqual(p.row(first)['external_key'], 'PHX-042')
        self.assertEqual(self.new().intake(self.base), 'CASE-W01')

    def test_the_output_gate_checks_its_own_index(self):
        documents = {d['document_id']: d for d in load_json(ROOT / 'fixtures/source_documents.json')}
        output = json.loads(load_json(ROOT / 'fixtures/output_cases.json')[0]['raw_output'])
        self.assertEqual(validate_output(json.dumps(output), documents, self.config)['gate'], 'READY_FOR_HUMAN_REVIEW')
        for blank in (' ', '\u3000', '\u200b'):
            self.assertEqual(validate_output(json.dumps(dict(output, quote=blank)), documents, self.config)['code'], 'EMPTY_QUOTE')
        clauses = documents[output['document_id']]['clauses']
        clauses[1]['text'] = clauses[0]['text']
        for clause in ('1', '2'):
            self.assertEqual(validate_output(json.dumps(dict(output, clause_id=clause)), documents, self.config),
                             {'gate': 'BLOCKED', 'code': 'SOURCE_INDEX_MISMATCH'})


if __name__ == '__main__':
    unittest.main(verbosity=2)
