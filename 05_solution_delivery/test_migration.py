"""Behavior tests for the local synthetic metadata reconciliation example."""
import copy
import csv
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from migration_demo import (IDENTIFIER_FORMAT, IDENTIFIERS, SCHEMA, normalize_source, normalized_money, read_json, valid_date,
                            validate_migration, write_reports)

HERE = Path(__file__).resolve().parent


class MigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = normalize_source(HERE / 'fixtures/source_contracts.xml', HERE / 'field_mapping.json')
        cls.corrected = read_json(HERE / 'fixtures/target_corrected.json')
        cls.flawed = read_json(HERE / 'fixtures/target_flawed.json')

    def report(self, rows):
        return validate_migration(self.source, rows, 'test')

    def codes(self, rows):
        return [issue['code'] for issue in self.report(rows)['exceptions']]

    def edited(self, *edits):
        """The corrected import with some values changed: (destination row, field, value)."""
        rows = copy.deepcopy(self.corrected)
        for number, field, value in edits:
            rows[number - 1][field] = value
        return rows

    def assert_held(self, report, rows, missing=()):
        """The held rows by number, the counts that follow from them and the missing source IDs."""
        self.assertEqual(report['held_destination_rows'], list(rows))
        self.assertEqual(report['held_records'], len(rows))
        self.assertEqual(report['clean_records'], report['destination_records'] - len(rows))
        self.assertEqual(report['missing_source_ids'], list(missing))
        self.assertFalse(report['validation_gate_passed'])
        self.assertEqual(report['release_status'], 'HOLD_FOR_CORRECTION')
        self.assertFalse(report['release_approved'])

    def test_source_and_destination_counts(self):
        self.assertEqual((len(self.source), len(self.corrected), len(self.flawed)), (8, 8, 8))

    def test_xml_mapping_preserves_all_fields(self):
        self.assertEqual(self.source, self.corrected)
        self.assertEqual(self.source[2]['value_usd'], '48000.50')

    def test_exact_four_seeded_defects(self):
        self.assertCountEqual(self.codes(self.flawed), [
            'REQUIRED_METADATA', 'DUPLICATE_REPOSITORY_ID', 'INVALID_DATE', 'SOURCE_REVISION_MISMATCH'])

    def test_corrected_data_has_no_exceptions(self):
        report = self.report(self.corrected)
        self.assertEqual(report['exceptions'], [])
        self.assertTrue(report['validation_gate_passed'])
        self.assertEqual(report['release_status'], 'READY_FOR_OWNER_SIGNOFF')
        self.assertFalse(report['release_approved'])

    def test_missing_record_is_not_silently_accepted(self):
        self.assertIn('SOURCE_RECONCILIATION', self.codes(self.corrected[:-1]))

    def test_repeated_source_record_is_detected(self):
        self.assertIn('SOURCE_RECONCILIATION', self.codes(self.corrected + [self.corrected[0]]))

    def test_unknown_source_id_is_quarantined(self):
        rows = copy.deepcopy(self.corrected)
        rows[0]['source_record_id'] = 'UNKNOWN-001'
        self.assertIn('UNKNOWN_SOURCE_ID', self.codes(rows))
        self.assertIn('SOURCE_RECONCILIATION', self.codes(rows))

    def test_zero_value_is_retained(self):
        self.assertEqual(self.corrected[1]['value_usd'], '0.00')
        self.assertNotIn('INVALID_VALUE', self.codes(self.corrected))

    def test_blank_value_is_not_zero(self):
        rows = copy.deepcopy(self.corrected)
        rows[1]['value_usd'] = ''
        self.assertIn('INVALID_VALUE', self.codes(rows))

    def test_ambiguous_or_impossible_dates_are_rejected(self):
        for value in ['11/10/2026', '2027-02-30', '2026-1-1', '', None]:
            with self.subTest(value=value):
                self.assertFalse(valid_date(value))
        self.assertTrue(valid_date('2028-02-29'))

    def test_nonfinite_negative_and_subcent_values_rejected(self):
        for value in ['NaN', 'Infinity', '-1', '1.001']:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalized_money(value)

    def test_permissions_metadata_mismatch_is_visible(self):
        rows = copy.deepcopy(self.corrected)
        rows[0]['access_group'] = 'Everyone'
        self.assertIn('FIELD_MISMATCH', self.codes(rows))

    def test_identity_collision_does_not_delete_a_source(self):
        report = self.report(self.flawed)
        self.assertEqual(report['source_records'], report['destination_records'])
        self.assertEqual((report['clean_records'], report['held_records']), (3, 5))
        self.assertTrue(report['counts_reconcile'])
        duplicate = next(x for x in report['exceptions'] if x['code'] == 'DUPLICATE_REPOSITORY_ID')
        self.assertEqual(duplicate['source_record_id'], 'LEG-001, LEG-003')

    def test_case_insensitive_destination_collision_is_held(self):
        rows = copy.deepcopy(self.corrected)
        rows[2]['repository_record_id'] = ' rep-001 '
        report = self.report(rows)
        self.assertIn('DUPLICATE_REPOSITORY_ID', [i['code'] for i in report['exceptions']])
        self.assertEqual((report['clean_records'], report['held_records']), (6, 2))

    def test_unknown_amount_stays_null_and_zero_stays_known(self):
        self.assertIsNone(self.source[6]['value_usd'])
        self.assertIsNone(self.corrected[6]['value_usd'])
        self.assertEqual(self.source[1]['value_usd'], '0.00')
        self.assertEqual(self.report(self.corrected)['source_records_with_unknown_value'], 1)

    def test_unknown_source_amount_cannot_become_zero(self):
        rows = copy.deepcopy(self.corrected)
        rows[6]['value_usd'] = '0.00'
        self.assertIn('FIELD_MISMATCH', self.codes(rows))

    def test_independent_target_edit_is_detected(self):
        rows = copy.deepcopy(self.corrected)
        rows[0]['value_usd'] = '120001.00'
        rows[0]['counterparty'] = 'A different fictional company'
        self.assertEqual(sum(x == 'FIELD_MISMATCH' for x in self.codes(rows)), 2)

    def test_boolean_revision_cannot_masquerade_as_integer(self):
        rows = copy.deepcopy(self.corrected)
        rows[2]['source_revision'] = True
        self.assertIn('SOURCE_REVISION_MISMATCH', self.codes(rows))

    def test_source_reconciliation_fails_even_if_counts_match(self):
        rows = copy.deepcopy(self.corrected)
        rows[-1]['source_record_id'] = rows[0]['source_record_id']
        report = self.report(rows)
        self.assertEqual(report['source_records'], report['destination_records'])
        self.assertFalse(report['source_identity_reconciled'])
        self.assertFalse(report['counts_reconcile'])

    def assert_source_rejected(self, raw):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'source.xml'
            path.write_bytes(raw if isinstance(raw, bytes) else raw.encode('utf-8'))
            with self.assertRaises(ValueError):
                normalize_source(path, HERE / 'field_mapping.json')

    def test_dtd_and_entity_declarations_rejected_before_mapping(self):
        self.assert_source_rejected('<!DOCTYPE contracts [<!ENTITY x "payload">]><contracts fictional="true"/>')
        self.assert_source_rejected('<!DOCTYPE contracts SYSTEM "file:///etc/passwd"><contracts fictional="true"/>')

    def test_utf16_cannot_bypass_xml_preflight(self):
        self.assert_source_rejected('<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE contracts><contracts fictional="true"/>'.encode('utf-16'))

    def test_repeated_mapped_source_field_rejected(self):
        raw = (HERE / 'fixtures/source_contracts.xml').read_text()
        self.assert_source_rejected(raw.replace('<owner>Maya Chen</owner>', '<owner>Maya Chen</owner><owner>Other owner</owner>', 1))

    def test_unexpected_source_record_not_silently_ignored(self):
        raw = (HERE / 'fixtures/source_contracts.xml').read_text()
        self.assert_source_rejected(raw.replace('</contracts>', '<unmapped_contract id="LEG-009"/></contracts>'))

    def test_unapproved_source_access_group_is_rejected(self):
        raw = (HERE / 'fixtures/source_contracts.xml').read_text()
        self.assert_source_rejected(raw.replace('<visibility_group>Legal</visibility_group>', '<visibility_group>Everyone</visibility_group>', 1))

    def test_malformed_destination_identity_does_not_crash_checker(self):
        rows = copy.deepcopy(self.corrected)
        rows[0]['source_record_id'] = ['LEG-001']
        report = self.report(rows)
        self.assertFalse(report['validation_gate_passed'])
        self.assertEqual(report['held_records'], 1)

    def test_xml_serialization_roundtrip(self):
        tree = ET.parse(HERE / 'fixtures/source_contracts.xml')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'roundtrip.xml'
            tree.write(path, encoding='utf-8', xml_declaration=True)
            actual = normalize_source(path, HERE / 'field_mapping.json')
        self.assertEqual(actual, self.source)

    def test_json_serialization_roundtrip(self):
        self.assertEqual(json.loads(json.dumps(self.corrected)), self.corrected)

    def test_failed_gate_never_grants_release(self):
        report = self.report(self.flawed)
        self.assertFalse(report['validation_gate_passed'])
        self.assertFalse(report['release_approved'])
        self.assertEqual(report['release_status'], 'HOLD_FOR_CORRECTION')

    def test_repeatable_output(self):
        self.assertEqual(self.report(self.flawed), self.report(self.flawed))

    def test_reports_are_json_csv_and_markdown(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            report = self.report(self.flawed)
            write_reports(report, directory)
            self.assertEqual(read_json(directory / 'test_report.json'), report)
            csv_text = (directory / 'test_exceptions.csv').read_text()
            markdown = (directory / 'test_summary.md').read_text()
            self.assertEqual(csv_text.count('\n'), 5)
            self.assertIn('Exception groups: **4**', markdown)
            self.assertIn('HOLD_FOR_CORRECTION', markdown)

    # Identifiers: a value that cannot be read is held as received, never cleaned and matched.

    def test_destination_id_without_visible_text_is_held(self):
        for value, point in [('\u200b', 'U+200B'), ('\ufeff', 'U+FEFF'), ('\u2060', 'U+2060'), (' \u200b ', 'U+200B')]:
            with self.subTest(point=point, value=ascii(value)):
                report = self.report(self.edited((1, 'repository_record_id', value)))
                self.assert_held(report, [1])
                [found] = report['exceptions']
                self.assertEqual((found['code'], found['field'], found['actual']),
                                 ('INVALID_IDENTIFIER', 'repository_record_id', value))
                self.assertEqual(found['action'], f'The destination ID in row 1 contains an invisible character ({point}). '
                                 'Check the original export and the ID crosswalk before requesting signoff.')

    def test_hidden_character_is_not_removed_to_find_a_match(self):
        for value in ['REP-002\u200b', 'RE\u200bP-002', 'REP-001\u00a0', 'REP-001\t', 'REP\u00ad-001']:
            with self.subTest(value=ascii(value)):
                report = self.report(self.edited((1, 'repository_record_id', value)))
                self.assert_held(report, [1])
                self.assertEqual([(x['code'], x['actual']) for x in report['exceptions']], [('INVALID_IDENTIFIER', value)])

    def test_look_alike_letters_and_symbols_alone_are_held(self):
        for value, reason in [('R\u0415P-001', 'contains a character outside the ID format (U+0415)'),
                              ('REP-\uff10\uff11', 'contains characters outside the ID format (U+FF10, U+FF11)'),
                              ('\u3164', 'contains a character outside the ID format (U+3164)'),
                              ('\u200b\u2060', 'contains invisible characters (U+200B, U+2060)'),
                              ('---', 'has no letter or digit')]:
            with self.subTest(value=ascii(value)):
                report = self.report(self.edited((4, 'repository_record_id', value)))
                self.assert_held(report, [4])
                self.assertIn(f'The destination ID in row 4 {reason}.', report['exceptions'][0]['action'])

    def test_blank_destination_id_is_reported_as_missing(self):
        for value in ['', ' \t', '\u00a0', None]:
            with self.subTest(value=ascii(value)):
                report = self.report(self.edited((1, 'repository_record_id', value)))
                self.assert_held(report, [1])
                self.assertEqual([x['code'] for x in report['exceptions']], ['REQUIRED_METADATA'])

    def test_id_format_covers_source_ids_and_contract_numbers(self):
        report = self.report(self.edited((2, 'source_record_id', 'LEG-002\u200b'), (5, 'contract_number', 'SYN-005\u200b')))
        self.assert_held(report, [2, 5], missing=['LEG-002'])
        found = [x for x in report['exceptions'] if x['code'] == 'INVALID_IDENTIFIER']
        self.assertEqual([(x['source_record_id'], x['field'], x['destination_rows'], x['source_record_ids']) for x in found],
                         [('destination row 2', 'source_record_id', [2], ['LEG-002\u200b']), ('LEG-005', 'contract_number', [5], ['LEG-005'])])
        self.assertEqual(len(report['exceptions']), 3)

    def test_names_are_not_subject_to_the_id_format(self):
        source, rows = copy.deepcopy(self.source), copy.deepcopy(self.corrected)
        for record in (source[0], rows[0]):
            record.update(counterparty='Caf\u00e9 \u677e\u9f61 Ltd.', business_owner='Zo\u00eb \u9673')
        self.assertTrue(validate_migration(source, rows, 'test')['validation_gate_passed'])

    def test_source_export_with_a_hidden_character_in_an_id_is_rejected(self):
        raw = (HERE / 'fixtures/source_contracts.xml').read_text(encoding='utf-8')
        for old, new in [('id="LEG-001"', 'id="LEG-001\u200b"'), ('>SYN-001<', '>SYN\u2060-001<')]:
            self.assertEqual(raw.count(old), 1)
            self.assert_source_rejected(raw.replace(old, new))

    def test_mapping_states_the_id_format_in_use(self):
        mapping = read_json(HERE / 'field_mapping.json')
        self.assertEqual((mapping['schema'], mapping['identifier_fields'], mapping['identifier_format']),
                         (SCHEMA, list(IDENTIFIERS), IDENTIFIER_FORMAT))

    def test_amounts_accept_only_the_digits_0_to_9(self):
        report = self.report(self.edited((1, 'value_usd', '\uff11\uff12\uff10\uff10\uff10\uff10')))
        self.assert_held(report, [1])
        self.assertEqual([x['code'] for x in report['exceptions']], ['INVALID_VALUE'])

    # Held records: destination rows by number, each counted once.

    def test_two_source_ids_in_one_cell_hold_that_row_only(self):
        for value in ['LEG-091, LEG-092', 'LEG-002, LEG-003', 'LEG-002, LEG-003, LEG-005', 'LEG-002, LEG-002', 'LEG-091,LEG-092']:
            with self.subTest(value=value):
                report = self.report(self.edited((1, 'source_record_id', value)))
                self.assert_held(report, [1], missing=['LEG-001'])
                self.assertEqual([(x['code'], x['destination_rows'], x['source_record_ids']) for x in report['exceptions']],
                                 [('SOURCE_RECONCILIATION', [], ['LEG-001']), ('UNKNOWN_SOURCE_ID', [1], [value])])

    def test_added_row_with_two_source_ids_is_held(self):
        extra = {**self.corrected[0], 'source_record_id': 'LEG-091, LEG-092', 'repository_record_id': 'REP-009'}
        self.assert_held(self.report(self.corrected + [extra]), [9])

    def test_faults_in_two_rows_hold_two_rows(self):
        report = self.report(self.edited((1, 'source_record_id', 'LEG-002, LEG-003'), (4, 'business_owner', '')))
        self.assert_held(report, [1, 4], missing=['LEG-001'])

    def test_missing_source_is_listed_without_a_destination_row(self):
        report = self.report(self.corrected[:-1])
        self.assert_held(report, [], missing=['LEG-008'])
        self.assertEqual((report['clean_records'], report['exceptions'][0]['destination_rows']), (7, []))

    def test_repeated_source_holds_every_row_that_has_it(self):
        report = self.report([{**self.corrected[1], 'repository_record_id': 'REP-001'}] + self.corrected[1:])
        self.assert_held(report, [1, 2], missing=['LEG-001'])

    def test_several_exceptions_in_one_row_count_once(self):
        report = self.report(self.edited((3, 'repository_record_id', 'REP-001'), (3, 'business_owner', ''), (3, 'expiry_date', '2027-02-30')))
        self.assert_held(report, [1, 3])
        self.assertEqual(report['exception_count'], 3)

    def test_flawed_import_lists_the_rows_of_every_exception(self):
        report = self.report(self.flawed)
        self.assert_held(report, [1, 2, 3, 6, 8])
        self.assertEqual({x['code']: x['destination_rows'] for x in report['exceptions']}, {
            'DUPLICATE_REPOSITORY_ID': [1, 3], 'REQUIRED_METADATA': [2], 'INVALID_DATE': [6], 'SOURCE_REVISION_MISMATCH': [8]})

    def test_order_of_the_import_does_not_matter(self):
        self.assertTrue(self.report(self.corrected[::-1])['validation_gate_passed'])
        self.assert_held(self.report(self.flawed[::-1]), [1, 3, 6, 7, 8])

    def test_csv_and_summary_name_the_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            write_reports(self.report(self.flawed + [{**self.corrected[0], 'source_record_id': 'LEG-091|LEG-092', 'repository_record_id': 'REP-009'}]), Path(temp))
            with (Path(temp) / 'test_exceptions.csv').open(encoding='utf-8', newline='') as stream:
                rows = list(csv.DictReader(stream))
            summary = (Path(temp) / 'test_summary.md').read_text(encoding='utf-8')
        self.assertEqual(list(rows[0]), ['issue_id', 'code', 'source_record_id', 'field', 'expected', 'actual', 'owner', 'action',
                                         'destination_rows', 'source_record_ids'])
        self.assertEqual((json.loads(rows[0]['destination_rows']), json.loads(rows[0]['source_record_ids'])), ([1, 3], ['LEG-001', 'LEG-003']))
        self.assertIn('Held destination rows: **1, 2, 3, 6, 8, 9**. Missing source records: **none**.', summary)
        self.assertIn('| UNKNOWN_SOURCE_ID | LEG-091\\|LEG-092 | 9 | source_record_id |', summary)


if __name__ == '__main__':
    unittest.main(verbosity=2)
