# Migration quality: make the release decision inspectable

Ingrid Kao

At a legal AI startup, I validated a migration of more than 10,000 contract records. The checks included field mapping, post-import verification and manual review of a 500-record sample. This local sample applies that method to eight fictional records. It compares an XML source with an independently supplied JSON destination export.

## The decision in one minute

| Batch | Source / destination | Clean | Held | Exception types | Next action |
|---|---:|---:|---:|---:|---|
| Flawed | 8 / 8 | 3 | 5 | 4 | Correct and retest |
| Corrected | 8 / 8 | 8 | 0 | 0 | Obtain record-owner signoff |

The four planted defects are a missing owner, a shared destination ID affecting two source records, an impossible date and a stale revision. Every exception identifies the source record, destination row, field, expected and actual values, owner and next action. The corrected batch clears these metadata checks; it does not authorize release.

**Inspect:** [flawed report](results/flawed_summary.md) · [corrected report](results/corrected_summary.md) · [pilot decision](Pilot_Decision_Brief.md) · [machine-readable results](results/demo_facts.json)

## Run it

**[Download migration ZIP](migration-review.zip)**. The ZIP contains all 14 required files and a bilingual guide. [Review the file list](#evidence-and-files).

Keep the ZIP intact and extract a working copy. Open a terminal in `05_solution_delivery` and run one command at a time with Python 3.10 or later. The standard library is sufficient.

Compare the seven archived files in `results/` and check that all 48 tests pass. If a file differs or is missing, stop and investigate. Keep the original and the working copy for comparison.

```sh
python3 verify_demo.py
python3 test_migration.py
python3 migration_demo.py --output scratch-output
```

The second command lists each test. The last command checks the archive again and saves fresh reports in `scratch-output/`. Choose a new, empty folder for each run. Both the verifier and the report generator leave `results/` intact.

The checks cover record identity, field values, calendar dates, revisions, exact amounts and access metadata. They distinguish a missing amount from zero. The results apply to the eight fictional contracts.

## What is checked

| Source | Destination | Decision rule |
|---|---|---|
| `@id` / `@revision` | `source_record_id` / `source_revision` | Every source appears once; revision matches |
| Source-to-destination crosswalk | `repository_record_id` | Valid ID format; unique after trimming and case folding |
| `owner` | `business_owner` | Required, named and unchanged |
| `signed_on` / `expires_on` | `signed_date` / `expiry_date` | Real ISO dates, correct order and exact source match |
| `amount_usd` | `value_usd` | Exact decimal string; unknown stays null; zero stays known |
| `visibility_group` | `access_group` | Approved group and exact source match |

Record IDs and contract numbers need at least one letter or digit and only printable ASCII characters. When an ID falls outside this format, its row is held and the value is kept as received. The report names the row, the field and the code point, for example U+200B for a zero-width space. Company names and free text are not restricted.

Rows are counted from 1 in the order of the import. A row counts once as held, however many exceptions it has. A source record missing from the import is listed by its source ID and adds no held row.

Report schema 1.2 adds `destination_rows` and `source_record_ids` to each exception, and `held_destination_rows` and `missing_source_ids` to each report. The fields of schema 1.1 keep their names and meaning.

The source parser accepts UTF-8 XML only and rejects DTD/entity declarations, repeated mapped fields and unexpected records. Metadata access checks do not test the destination platform's actual permissions.

## Evidence and files

Keep the folder names and file names as listed. Use files from the same download throughout the comparison.

**Programs and field mapping**

- [verify_demo.py](verify_demo.py)
- [test_migration.py](test_migration.py)
- [migration_demo.py](migration_demo.py)
- [field_mapping.json](field_mapping.json)

**Source and destination records**

- [fixtures/source_contracts.xml](fixtures/source_contracts.xml)
- [fixtures/target_flawed.json](fixtures/target_flawed.json)
- [fixtures/target_corrected.json](fixtures/target_corrected.json)

**Archived comparison files**

- [results/corrected_exceptions.csv](results/corrected_exceptions.csv)
- [results/corrected_report.json](results/corrected_report.json)
- [results/corrected_summary.md](results/corrected_summary.md)
- [results/flawed_exceptions.csv](results/flawed_exceptions.csv)
- [results/flawed_report.json](results/flawed_report.json)
- [results/flawed_summary.md](results/flawed_summary.md)
- [results/normalized_source.json](results/normalized_source.json)


The fictional source contains seven stated amounts totaling USD 622,000.50 and one unknown amount. That is a source-register total, not a transaction outcome or a savings claim. Actual document completeness, permissions, retention and production change approval remain separate release gates.

For the permissions gate, the [matter access acceptance test](Matter_Access_Acceptance_Test.md) starts with two fictional matters, one reviewer, two searches and one export. Follow the extensions to check related fields, revoke temporary write access and trace an approved draft to the version delivered.
