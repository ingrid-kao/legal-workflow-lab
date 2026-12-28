# Subcontract workflow and construction contracts

**Approval routing · Contract administration · Workflow controls · Owner-side risk analysis**

A local Python workflow, an editable Excel register and two legal work samples show how a subcontract moves from intake through approval, ordered signature records and ongoing date tracking. The records and approval thresholds are fictional.

## Inspect the work

- [Workflow specification](Ingrid_Kao_Subcontract_Workflow_Specification.pdf): fields, approval rules, signature order, reporting and integration requirements.
- [Excel tracker](Ingrid_Kao_Subcontract_Workflow_Tracker.xlsx): ten requests, formula-based routing, date alerts and a weekly scorecard.
- [Suspension and resumption register](Ingrid_Kao_Suspension_Resumption_Register_Example.xlsx): a worked example of a partial stop order, with a [blank register](Ingrid_Kao_Suspension_Resumption_Register.xlsx) and a [one-page case](Ingrid_Kao_Suspension_Resumption_Case.pdf).
- [Owner-side construction issues](Ingrid_Kao_Owner_Side_Construction_Issues.pdf): AIA A201-2017 and Taiwan PCC model terms, with proposed owner-side actions.
- [Workflow source and operating guide](engine/README.md), [policy](engine/approval_rules.json) and [tests](engine/test_workflow.py).
- [Primary source register](SOURCE_REGISTER.md).

## Run the prototype

Python 3.10+ and its standard library are sufficient. From this folder:

```sh
cd engine
python3 -m unittest -v test_workflow.py
python3 workflow.py --db practice_events.jsonl demo
python3 workflow.py --db practice_events.jsonl verify
python3 workflow.py --db practice_events.jsonl report --as-of 2026-11-11 --out-dir practice_exports
```

On Windows, use `py` in place of `python3`. [Step-by-step walkthroughs](START_HERE.md) demonstrate approvals, document holds and the two signature events. These are local demonstration records; an eSignature provider and authenticated identities are separate integration requirements.

## Verified baseline

The Python engine passes 62 tests (checked December 28, 2026, Python 3.13). Regenerated JSON, CSV and Slack-ready exports match the saved outputs. The unchanged fixture produces these figures as of November 11, 2026:

| Measure | Result |
|---|---:|
| Received this week | 2 |
| Executed this week | 1 |
| Open requests | 8 |
| Overdue requests | 3 |
| Guarantees expiring within 30 days | 2 |
| Missing required guarantee | 1 |

At the default thresholds, Finance joins above $50,000 and Executive joins above $250,000. Nonstandard terms require Senior Legal at every value. If either threshold in Approval Rules B5:B6 is blank, nonnumeric or negative, B8 says so, and the workbook cannot determine whether Finance or Executive approval is required. On open requests, Legal and the Project Manager can still review the contract, as can Senior Legal when required. Signature stays on hold until B8 shows OK and all required approvals are complete. A request amount that is not a positive number with at most two decimal places reads Invalid amount. Until the amount, the received and needed-by dates, and the three Yes/No intake answers are filled in and valid, the signature gate reads Hold for intake completion, as the engine refuses an incomplete intake. A required guarantee or insurance document without a reference or a real expiry date reads Missing and holds signature. Approval does not establish authority to sign.

### One cent at the approval threshold

In a copy of the tracker, reduce SC-004 to $250,000 in Intake Register F10. Executive approval drops off the route in AF10, but AK10 reads Recheck draft. Open a new request. Leave the original approval history intact and document why the price dropped to the threshold.

In Approval Rules rows 35 to 54, record the reviewed ID, scope, counterparty, amount, nonstandard terms flag, guarantee requirement and insurance requirement as values. Use a fresh row for each request and the same ID in Intake Register. The workbook compares those seven fields and flags duplicate IDs. A row with data reads Check request ID and is held when its ID is missing, when the ID holds a space or hidden character or when another entry matches it apart from such a character. A row without a request ID keeps its guarantee and insurance alerts; Weekly Report names the row and lists what its totals leave out. It also says how many requests at Ready for Signature are on hold. Verify the full redline and approval evidence separately. These editable records cannot authenticate a document or detect every change.

### SC-006 / Guarantee or evidence

In a practice copy, change J12 to No. Removing a required guarantee changes the draft. Open a new request. In another copy, keep the requirement and supply the evidence. A reviewer must still document an authorized release, update Q12 and record the event. The Python prototype can clear a document-only hold after checking new evidence. Its document update cannot change the underlying requirement. [All seven steps](approval_checks_v240.md).

### SN-03 / A corrected receipt

Keep the review date at December 11, 2026. Correct the verified receipt in Scope J11 from December 8 to 9. N-04 moves to December 11 and reads Due today. The customer deadline remains December 12, leaving one day. Review H8 flags the late receipt. Confirm what the crew did before it received the stop order. Record the correction and retain both versions. [Date checks](notice_checks_v240.md).

[Review standby costs and invoicing under the scrubber subcontract](https://ingridkao.com/lab/scrubber-commissioning/).

[Subcontract reapproval matrix (Excel)](Subcontract_Reapproval_Matrix.xlsx). The separate SC-004 case assumes written decisions to carry approvals forward are allowed on price-only revisions. Enter Approve in E22. Try LEG-02 in G22, then replace it with FIN-02. Only the latter permits final human review. If scope or risk changes, obtain fresh approvals. The local engine still opens a separate request for each draft.

### Who could sign?

I keep the signed copy even when I still need to check who could sign. On an executed request, a blank or No in Signatory authorized? (AC) prompts a review in AL. Missing signatures or an execution date also trigger a check. AM lists these tasks alongside any guarantee and insurance reminders. The stage stays Executed. A flag asks for evidence and leaves the legal assessment to the reviewer.

[SC-008 checks (CSV)](validation/SC-008-signature-checks.csv). In a copy of the fictional SC-008 record, compare the expected and observed results for AL14, AM14 and Weekly Report H10. The 13 checks were recalculated from the exported workbook with a spreadsheet formula engine. Desktop Excel was not tested. Each row uses the same request. Clear the cell where indicated.

Weekly Report H10 counts missing or expired insurance records. An upcoming expiry prompts follow-up without increasing H10. After the contract end date, review any continuing obligations separately. The local Python report lists insurance alerts separately and suggests a follow-up. It uses a fixed 30-day window, matching the workbook's default. The owner shown for an executed agreement is a sample role. Confirm the actual assignment in the project file.

For a renewal, enter the person responsible in Current owner (R). Check the policy dates and endorsements, request missing evidence and refer any apparent lapse to the designated reviewer. Keep the earlier evidence and the reviewer's decision in the contract file before updating the reference and expiry. The workbook does not send notices or keep a history of those edits.

![Weekly scorecard](validation/weekly_report_preview.png)

[Download the decision record (CSV)](Field_decision_record.csv). Use the decision record for an exception after signature. Assign an owner, enter the deadline and link the resolution evidence. Keep the file with the project records.

## After signature: a partial stop order

The register follows a contract after signature. In the worked example the customer stops three work packages and releases them one at a time: steel fabrication has resumed, decking delivery is released from December 14, 2026, and field erection is on hold. Each release is recorded against the package it covers. The restart is a separate field record, and a restart entered before its release was in effect and received reads Restart before release. If two events fall on the same date, compare timestamps in the underlying records using a common time zone. Resumed (check times) counts as both a recorded restart and a record to check. Use the release, receipt and site log to establish the sequence, then file the reviewer's conclusion. The date reminder remains visible.

Each notice deadline runs from its own trigger. A notice from a subcontractor is paired with the customer notice it supports, and the register shows the margin between the two deadlines in days. In the example the company has five calendar days to notify the customer and the steel shop has four days to notify the company, so both notices fall due on December 12. Incurred cost, remaining forecast and unpriced exposure stay on separate lines; delay estimates can overlap and are never added.

The register is a separate workbook with five sheets: Review, Scope, Notices, Impacts and Guide. It does not read the tracker or the engine. Its dates are calendar days with no weekend or holiday adjustment, and its entries do not authorize work.

## Data and operating scope

The workbook and engine use the same starting register. Later edits do not synchronize automatically. The engine generates local reports; it does not send Slack messages. Event checks, source files, policy settings and expected outputs are available for inspection.
