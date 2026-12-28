# Subcontract Workflow: Local Prototype

Independent legal-operations work sample. All projects, companies, people, amounts and decisions are fictional. The policy is a configurable example and does not establish company approval authority or an operating policy.

This is a working rule-based Python command-line prototype, using only the Python standard library. It validates intake, routes sequential reviews, records demonstration signatures, prevents invalid transitions, retains a local event history and exports a weekly report. No external account is needed; no Slack, Make, contract platform or eSignature integration is built or called.

## Quick start

Requires Python 3.10+ on native Windows, Linux or macOS, with no extra packages. Run these commands from this `engine` folder. On Windows, use `py` wherever the examples show `python` if that is your installed launcher:

```bash
python workflow.py verify
python workflow.py list
python workflow.py report --as-of 2026-11-11 --out-dir exports
python -m unittest -v test_workflow.py
```

The included `demo_events.jsonl` already contains ten synthetic cases. To build a separate fresh copy, choose an unused file:

```bash
python workflow.py --db practice_events.jsonl demo
python workflow.py --db practice_events.jsonl show SC-006
python workflow.py --db practice_events.jsonl history SC-006
```

`demo` refuses to overwrite any nonempty store. The default deterministic report date is November 11, 2026; specify another `--as-of` date to reconstruct the available history at that date. Mutation commands use the current UTC time unless given `--at`.

## Intake form and JSON import

A guided form prompts for each field, including yes/no required-document flags. A JSON object or list can also be imported. Both create **Intake** records; an explicit `start` begins Legal Review. Importing a final register does not import its approval/signature/status fields: state always starts fresh.

```bash
python workflow.py --db intake_practice.jsonl intake --actor demo_loader
python workflow.py --db imported_intakes.jsonl import example_intakes.json --actor demo_loader
python workflow.py --db imported_intakes.jsonl start SC-001 --actor requester_001 --at 2026-11-09T10:00:00Z
```

Use a different unused database file for each independent run. IDs are unique within a store. Duplicate-ID or invalid-field imports write no partial batch. An ID that holds a space or hidden character is refused, and a step for a stored ID that holds one stops. If a stored ID matches another apart from such a character or letter case, an import or a step stops and names both; `verify` and the weekly report list them. `show` still reads the record. The engine does not merge or correct IDs.

| Field | Format / check |
|---|---|
| `id`, `project_name`, `subcontractor_name`, `scope` | Required nonblank text |
| `requestor_id`, `subcontractor_signatory_id` | Required local demonstration identities; the two signature parties must differ |
| `amount_usd` | Positive decimal with at most two decimal places; boundary calculations use `Decimal` |
| `currency` | USD only; defaults to USD |
| `submitted_at` | Explicit UTC ISO timestamp, e.g. `2026-11-09T09:00:00Z` |
| `needed_by_date` | Required YYYY-MM-DD; used for overdue reporting |
| `planned_start_date`, `contract_expiry_date` | Required YYYY-MM-DD; contract expiry cannot precede planned start |
| `exceptional_terms` | Strict JSON boolean; true requires nonblank `exception_notes` |
| `guarantee_required`, `insurance_required` | Strict JSON booleans |
| `guarantee_reference`, `guarantee_expiry_date` | Reference text and YYYY-MM-DD; may be blank at intake |
| `insurance_reference`, `insurance_expiry_date` | Reference text and YYYY-MM-DD; may be blank at intake |

The examples use synthetic document references rather than actual attachments. Presence and date checks do not establish document authenticity, coverage adequacy or legal enforceability.

## Fictional policy and states

The route is **Legal → Senior Legal if nonstandard terms → Project Manager → Finance when required → Executive when required**. Legal review applies at every value. The two business threshold tests are strictly `> 50,000` and `> 250,000`.

| Amount in USD | Business approval sequence after Legal / any Senior Legal |
|---|---|
| ≤ $50,000.00 | Project Manager |
| $50,000.01–$250,000.00 | Project Manager → Finance |
| ≥ $250,000.01 | Project Manager → Finance → Executive |

`approval_rules.json` defines the thresholds, route, local owner IDs and authorized company signatory. Each new record stores its required route and owner assignments, so later rule edits do not silently rewrite existing records. A deliberate `assign` command can change a pending reviewer, with an audit event.

The finite states are **Intake, Legal Review, Business Approval, Ready for Signature, Counterparty Signed, Executed, Rejected and Hold**. Reviews must follow the stored order. The actor must match the next assigned reviewer, and the requester cannot approve or reject their own request. Decisions require a note.

A missing or expired guarantee or proof of insurance does not prevent intake or review. If the required document is still missing or expired when review ends, the record goes on Hold. Document checks also run before each signature. An attempted signature by the correct signatory with a required document missing or expired records a `signature_blocked` event, sets Hold and records no signature. A required document expires after the date stated; it is considered current on that date. Dates are illustrative checks, not a determination of actual coverage.

Both signature steps occur only after all required approvals. The subcontractor signs first, followed by the configured authorized company signatory. Each is a local **demonstration record only**, with actor and UTC timestamp; no binding electronic signature is created. Executed records have an execution date. Executed and Rejected are terminal: create a new intake for new work.

### A safe local run

The following commands operate on `practice_events.jsonl`, created by the fresh-demo command above. SC-006 is held for a missing guarantee. Supply it, then record the two demonstration signatures:

```bash
python workflow.py --db practice_events.jsonl documents SC-006 --actor requester_006 --at 2026-11-11T10:00:00Z --file guarantee_update_example.json
python workflow.py --db practice_events.jsonl sign SC-006 --actor sub_signatory_006 --at 2026-11-11T11:00:00Z
python workflow.py --db practice_events.jsonl sign SC-006 --actor company_signatory_001 --at 2026-11-11T12:00:00Z
python workflow.py --db practice_events.jsonl history SC-006
```

A rejected transition exits with code 2 and a specific reason. `check-docs` can recheck document references and expiry dates and place a ready/counterparty-signed record on Hold. Supplying current documents releases Hold to the correct signature stage while preserving a previously recorded subcontractor signature.

To review SC-001 and demonstrate business routing:

```bash
python workflow.py --db practice_events.jsonl approve SC-001 --actor legal_001 --at 2026-11-11T13:00:00Z --note "Synthetic Legal review complete"
python workflow.py --db practice_events.jsonl approve SC-001 --actor pm_001 --at 2026-11-11T14:00:00Z --note "Synthetic project approval complete"
```

To reassign a pending reviewer, use the configured workflow admin and an independent reviewer ID:

```bash
python workflow.py --db practice_events.jsonl assign SC-005 --actor ops_001 --at 2026-11-11T15:00:00Z --role senior_legal --reviewer-id senior_legal_backup
```

## Weekly report and local exports

```bash
python workflow.py report --as-of 2026-11-11 --out-dir exports
python workflow.py export-register --as-of 2026-11-11 --file live_register.json
```

`report` writes `weekly_report.json`, `weekly_register.csv` and `slack_ready.txt`. The Slack-ready text is a local copy/paste draft; no message is sent. `export-register` produces a flat JSON register comparable to `sample_register.json`.

To forward the register, add `--share-copy` and give each report date its own `--out-dir`, so earlier exports are not overwritten:

```bash
python workflow.py report --as-of 2026-11-11 --out-dir shared/2026-11-11 --share-copy
```

This also writes `weekly_register_as_of_2026-11-11_UTC_event_38.csv`. The file name gives the report date, a UTC calendar day, and the number of the last event in the log when the copy was made. Copies made on the same day after further actions therefore sit side by side, and a copy with no rows still shows both in its name. The first columns repeat the report date (`as_of_date_utc`), the last event and its SHA-256 hash (`log_last_event`, `log_last_event_sha256`), the number of events dated on or before the report date (`events_counted`) and the export time (`exported_at_utc`). After `id`, three columns carry the request ID notes: `id_as_stored` writes a space or hidden character as its code point (`SC-104[U+00A0]`), and `id_check` and `id_next_step` are filled for each ID to check, as in `weekly_report.json`. `weekly_register.csv` keeps its fixed columns for import and has no column for these notes. The three standard files are unchanged.

For the included fixture as of November 11, 2026:

| Metric | Result |
|---|---:|
| Total cases | 10 |
| Open queue (excludes Executed and Rejected) | 8 |
| Submitted this week, November 9–11 | 2 |
| Executed this week, November 9–11 | 1 |
| Active overdue cases | 3 |
| Guarantee expiry within 30 days | 2 |
| Missing required guarantee | 1 |
| Insurance proof alerts (missing, expired or due within 30 days) | 0 |

Definitions:

- The report week starts Monday and ends on the selected as-of date, inclusive, in UTC. Historical snapshots exclude future events rather than applying current state to earlier dates.
- Volume counts submitted/executed dates within that interval. Queue counts show all active records as of the date, grouped by stage and current owner.
- Aging is calendar days since intake for active cases. Overdue means the needed-by date is before as-of; due today is not overdue. Executed and Rejected are excluded.
- Execution turnaround is elapsed UTC days from intake to company signature. Review turnaround is elapsed UTC days from intake to the final required approval, only where all required reviews are complete. Means include all available completed cases as of the date, not only this week's cases, and display their sample sizes. The fixture has one completed execution (12.125 elapsed days) and four completed review sequences (2.625 elapsed days mean); rounded display is 12.12 and 2.62 respectively. The workbook counts calendar days from receipt to execution instead, so it shows 12 days for the same case.
- For each required document, the weekly report includes open requests and executed contracts through the contract end date. It excludes rejected requests. After the end date, only open requests remain in the alert list. Check the signed terms separately for obligations that continue after expiry.
- A missing reference or expiry date takes priority. An expiry before the report date reads `Expired`. The 30-day window includes the report date and day 30. The engine uses a fixed 30-day window, which matches the workbook’s default. On November 11, guarantees for SC-003 and SC-008 fall within that window. SC-006 lacks a required guarantee.
- The report checks proof of insurance. A date or reference cannot establish coverage. The JSON field `insurance_status` lists all monitored records, including those marked `Current`. The counts in `insurance_alert_counts` separate missing, expired and upcoming records. To compare with workbook cell H10, add only missing and expired records.
- The CSV and JSON rows keep `current_owner` for the workflow. For an insurance alert, `insurance_owner` identifies the requester before execution and suggests the contract manager’s role after execution. `insurance_next_step` describes the follow-up. The local text draft lists the same alerts. These suggestions do not change assignments or reopen signed records. Record any renewal evidence for an executed contract separately.
- For example, run `python workflow.py report --as-of 2027-05-01 --out-dir may_review`. SC-008 has an expired guarantee and proof of insurance dated to expire on May 31. Both appear in the report. The insurance alert reads `Track insurance renewal` through May 31 and `Obtain current proof of insurance` from June 1 through June 30. The contract drops out of both alert lists on July 1.
- No saved-time or productivity outcome has been measured.

## Audit and operating limits

Every successful mutation appends a UTC-timestamped event with actor, action, record snapshot, sequence number and SHA-256 link to the previous event. The CLI has no edit/delete-history command. `verify` checks sequence and hash-chain integrity before reporting success; reads/mutations also validate the chain. Invalid transitions do not alter history. File writes are locally locked and flushed. A portable exclusive `<database filename>.lock` file prevents overlapping writers; contention fails clearly rather than waiting. The lock is removed automatically after success or a handled failure. An interrupted or forcibly terminated process may leave a stale lock. Confirm that no workflow process is running before manually deleting that `.lock` file, then retry. Do not delete an active writer’s lock.

This is not a production authorization system. Actor IDs are typed by the operator; identities, permissions, signatory authority, attachments and consent are not authenticated. The chain detects edits without recomputed hashes, but does not prevent an operator with filesystem access from truncating or rebuilding the complete file; no external audit anchor exists. No production deployment, secure storage, notification delivery, retention program or account integration is supplied.

## Validation

`python -m unittest -v test_workflow.py` passed **62 tests** on December 28, 2026 (Python 3.13), including portable-locking and UTF-8 checks. Coverage includes threshold boundaries, exception escalation, required fields and UTC dates, self-approval, order/actor checks, premature signatures, document Hold/release, expiry between the two signatures, immutable terminal states, audit integrity, portable lock contention/release, UTF-8 audit round trips, atomic duplicate import, request IDs that differ only by a space, a hidden character or letter case, a stored ID that holds one, their notes in the share copy, historical snapshots, guarantee and insurance date boundaries, and reconciliation of all three weekly exports against a copy of the event history. No external network or service is used by tests.

`make_sample.py` regenerates the fictional input/final-register JSON fixtures; it does not build the audited event store. `demo` builds the event store through workflow transitions. Keep fixtures unchanged when comparing the included workbook and report.

## Display terminology and schema compatibility

The visible terms are **Requester**, **nonstandard terms** and **Request ID**. The existing JSON keys `requestor_id`, `exceptional_terms`, `id` and `ageing_days` are retained for schema compatibility; they represent Requester ID, the nonstandard-terms flag, Request ID and aging in days. Synthetic actor identifiers use `requester_001` naming.
