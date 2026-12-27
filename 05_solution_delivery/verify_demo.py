#!/usr/bin/env python3
"""Compare the seven archived files and run the control tests without modifying the sample."""
from __future__ import annotations

import argparse
import io
import json
import sys
import unittest

sys.dont_write_bytecode = True
from migration_demo import verified_snapshot
from test_migration import MigrationTests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print verification data to standard output")
    args = parser.parse_args()
    try:
        reports, files = verified_snapshot()
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    compared = sorted(files)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(MigrationTests)
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=1).run(suite)
    if not result.wasSuccessful() or result.skipped or not result.testsRun:
        print(log.getvalue(), file=sys.stderr)
        return 1
    facts = {
        'schema': 'MIGRATION-DEMO-FACTS-1.0',
        'data_classification': 'eight fictional contracts; seeded defects',
        'test_count': result.testsRun,
        'tests_passed': result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
        'failures': len(result.failures),
        'errors': len(result.errors),
        'archived_reports_match_fresh_run': True,
        'verified_report_files': compared,
        'scenarios': {
            name: {key: report[key] for key in (
                'source_records', 'destination_records', 'clean_records', 'held_records',
                'exception_groups', 'exception_count', 'exception_types',
                'source_identity_reconciled', 'counts_reconcile', 'release_status',
                'release_approved', 'source_known_value_usd', 'source_records_with_unknown_value'
            )}
            for name, report in reports.items()
        },
        'test_command': 'python3 test_migration.py',
        'reproduce_command': 'python3 migration_demo.py',
        'verification_command': 'python3 verify_demo.py',
        'release_decision': 'Metadata checks never authorize release. Record-owner signoff and platform checks remain required.'
    }
    if args.json:
        print(json.dumps(facts, indent=2))
    else:
        print(f"{facts['tests_passed']}/{facts['test_count']} tests pass. {len(compared)} archived reports match a fresh run.")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
