# Subcontract Workflow and Owner-Side Construction Issues

Ingrid Kao | Independent project | November 11, 2026

## Start here

1. Open `Ingrid_Kao_Subcontract_Workflow_Tracker.xlsx`. Start with **Weekly Report**, then review **Intake Register** and **Approval Rules**. Change the as-of date in B4 to see the week as it stood: the **Event Log** sheet holds the demonstration events, and the register reads each request's stage on that date. Approvals, signatures and next actions show the register as last updated. An execution entered in the register (Workflow stage Executed, with its Executed date) counts from that date, and the Event Log lists any stage change still to be added to the history.
2. Make a practice copy. Change SC-001's amount from 50,000 to 50,000.01 to add Finance to the approval route. Change **Nonstandard terms** to Yes to require Senior Legal review.
3. In a practice copy, leave the warning window at 30 days and set Weekly Report B4 to November 11, 2026. In Intake Register, change SC-008's insurance expiry (O14) to November 10, 2026. The guarantee is due within 30 days (AI14) and the insurance record has expired (AJ14). Next action (AM14) should show “Track guarantee renewal. Obtain current proof of insurance” and Weekly Report H10 should read 1. Assign a reviewer in R14.
4. Change AC14 to No or clear it. AL14 should read “Verify company signatory”. AM14 should now show three actions. Clear the execution date in AD14 and look for a fourth action to check the signatures and date. The two renewal reminders should still be visible. Restore AD14 to November 10, 2026 and AC14 to Yes. Only the guarantee and insurance actions remain. Restore O14 to May 31, 2027. H10 returns to 0 and the guarantee reminder remains.
5. Read the four-page workflow specification and the one-page owner-side construction issues comparison. The comparison cites AIA A201-2017 and the Taiwan PCC construction contract template dated December 30, 2025.
6. Open `Ingrid_Kao_Suspension_Resumption_Register_Example.xlsx` for a contract after signature. Start with **Review**, then read **Scope**, **Notices** and **Impacts**. Change the review date in Review B5 to December 14, 2026: the decking release takes effect with no readiness record, and the package reads Check readiness. In a fresh practice copy, enter December 10, 2026 in Scope Q9. The release, receipt and restart now share a date. Look for Resumed (check times), then check the times in the supporting records.

### One cent at the approval threshold

In a copy of the tracker, reduce SC-004 to $250,000 in Intake Register F10. Executive approval drops off the route in AF10, but AK10 reads Recheck draft. Open a new request. Leave the original approval history intact and document why the price dropped to the threshold.

In Approval Rules rows 35 to 54, record the reviewed ID, scope, counterparty, amount, nonstandard terms flag, guarantee requirement and insurance requirement as values. Use a fresh row for each request and the same ID in Intake Register. The workbook compares those seven fields and flags duplicate IDs. A row with data reads Check request ID and is held when its ID is missing, when the ID holds a space or hidden character or when another entry matches it apart from such a character. A row without a request ID keeps its guarantee and insurance alerts; Weekly Report names the row and lists what its totals leave out. It also says how many requests at Ready for Signature are on hold. Verify the full redline and approval evidence separately. These editable records cannot authenticate a document or detect every change.

### SC-006 / Guarantee or evidence

In a practice copy, change J12 to No. Removing a required guarantee changes the draft. Open a new request. In another copy, keep the requirement and supply the evidence. A reviewer must still document an authorized release, update Q12 and record the event. The Python prototype can clear a document-only hold after checking new evidence. Its document update cannot change the underlying requirement. [All seven steps](approval_checks_v240.md).

### SN-03 / A corrected receipt

Keep the review date at December 11, 2026. Correct the verified receipt in Scope J11 from December 8 to 9. N-04 moves to December 11 and reads Due today. The customer deadline remains December 12, leaving one day. Review H8 flags the late receipt. Confirm what the crew did before it received the stop order. Record the correction and retain both versions. [Date checks](notice_checks_v240.md).

[Review standby costs and invoicing under the scrubber subcontract](https://ingridkao.com/lab/scrubber-commissioning/).

[Subcontract reapproval matrix (Excel)](Subcontract_Reapproval_Matrix.xlsx). The separate SC-004 case assumes written decisions to carry approvals forward are allowed on price-only revisions. Enter Approve in E22. Try LEG-02 in G22, then replace it with FIN-02. Only the latter permits final human review. If scope or risk changes, obtain fresh approvals. The local engine still opens a separate request for each draft.

Excel contains editable demonstration records and live formulas. It does not authenticate approvers or create electronic signatures.

## Included files

- `Ingrid_Kao_Subcontract_Workflow_Specification.pdf`: fields, amount thresholds, nonstandard terms routing, signature order, date controls, reporting and connector mapping.
- `Ingrid_Kao_Subcontract_Workflow_Tracker.xlsx`: ten synthetic cases, editable policy controls, approval inputs, calculated next actions and a weekly scorecard.
- `Ingrid_Kao_Owner_Side_Construction_Issues.pdf`: one-page comparison of changes, delay, payment and termination, with proposed owner-side actions and official source links.
- `Ingrid_Kao_Suspension_Resumption_Register_Example.xlsx`, `Ingrid_Kao_Suspension_Resumption_Register.xlsx` and `Ingrid_Kao_Suspension_Resumption_Case.pdf`: a worked example of a partial stop order, a blank register and a one-page case. They are separate from the tracker and the engine.
- `engine/`: working Python workflow engine, policy configuration, synthetic cases, event history, reports and tests.

## Run the workflow locally

Requires Python 3.10+. No third-party packages or API credentials are needed. On Windows use `py`; on macOS/Linux use `python3` instead.

Open a terminal in the `engine` folder. Create a practice event file so the original examples stay available:

```text
py workflow.py --db practice_events.jsonl demo
py workflow.py --db practice_events.jsonl verify
py workflow.py --db practice_events.jsonl show SC-001
```

Progress SC-001 through two reviews and the ordered demonstration signatures:

```text
py workflow.py --db practice_events.jsonl approve SC-001 --actor legal_001 --note "Terms reviewed" --at 2026-11-11T10:00:00Z
py workflow.py --db practice_events.jsonl approve SC-001 --actor pm_001 --note "Scope and budget confirmed" --at 2026-11-11T11:00:00Z
py workflow.py --db practice_events.jsonl sign SC-001 --actor sub_signatory_001 --at 2026-11-11T12:00:00Z
py workflow.py --db practice_events.jsonl sign SC-001 --actor company_signatory_001 --at 2026-11-11T13:00:00Z
py workflow.py --db practice_events.jsonl report --as-of 2026-11-11 --out-dir practice_exports
```

Try a company signature before the subcontractor signature or use an unassigned reviewer. The engine rejects the transition. See `engine/README.md` for guided intake, document holds, reassignment, event history and tests.

The supplied report uses the unchanged ten-case baseline: 2 received this week, 1 executed this week, 8 open, 3 overdue, 2 guarantees expiring within 30 days and 1 missing required guarantee. Your practice report changes after you approve or sign a record.

## What has been built

- A working local intake and approval state machine with role/order checks, document holds, UTC events and a hash-chain verification command.
- A formula-based Excel register and weekly report using the same starting examples.
- Local CSV/JSON exports and Slack-ready report text.

The workbook and engine share the initial fixture; later edits do not synchronize automatically. Make/Slack wiring, identity authentication, production storage and an eSignature service require connection and deployment in the account where they will be used. No live message has been sent.
