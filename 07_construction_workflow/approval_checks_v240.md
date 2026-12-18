# SC-006 | A missing guarantee

The project team has its approvals. The subcontractor asks to drop the guarantee so work can start. Agreeing would shift risk back to the contractor. Delivering the promised guarantee would leave the bargain intact.

In the previous tracker, changing J12 to `No` prompted a signature request while Q12 still showed `Hold`. The revised [tracker](Ingrid_Kao_Subcontract_Workflow_Tracker.xlsx) checks the reviewed terms, the supporting documents and the current stage separately.

## Reproduce the decision

Use a copy with **Weekly Report B4** set to November 11, 2026. Each row below starts from the original **Intake Register** unless it refers to a previous step. Read the approval gate in AK, the signature gate in AL and the next action in AM.

| Test | Change | Observed result |
| --- | --- | --- |
| 1. Missing guarantee | Leave SC-006 unchanged. | AK12 shows `Complete`. AL12 shows `Hold for guarantee`. Obtain or verify the guarantee. |
| 2. Proposed waiver | Change J12 to `No`. | AK12 shows `Recheck draft`. AL12 shows `Hold for approvals`. AM12 directs a new request. Changing Q12 to `Ready for Signature` cannot cure the mismatch. |
| 3. Proof received | Keep J12 at `Yes`. Enter `G-006-DEMO` in K12 and June 30, 2027 in L12. Leave Y12 at `No`. | The reference and date alone leave the signature on hold. |
| 4. Proof checked | After step 3, set Y12 to `Yes`. Keep Q12 at `Hold`. | AK12 remains `Complete`. AL12 shows `Hold for release`. AM12 calls for a review of the hold and a record of any authorized release. |
| 5. Release recorded | After step 4, assume an authorized release. Set Q12 to `Ready for Signature`. Log the change as described below. | AL12 shows `Subcontractor signs first`. AM12 now prompts delivery for signature. The weekly Hold count falls from one to zero. |
| 6. Insurance waiver | In SC-003, change M9 to `No`. | A previously signable request returns to `Recheck draft` and `Hold for approvals`. |
| 7. One cent | In SC-004, reduce F10 from $250,000.01 to $250,000. | Executive review drops off the route in AF10. AK10 still reads `Recheck draft`. Keep the earlier approvals with the prior draft and document the price change. |

For step 5, enter `SC-006` in **Event Log B44**, November 11, 2026 in C44, `documents` in E44 and `Ready for Signature` in F44. Columns G and H build the lookup key. Until the event is logged, Q reflects the current stage while AO and the weekly report retain the last logged stage.

## Scope and evidence

**Approval Rules A35:G54** holds a fixed copy of each request ID, scope, counterparty, amount and three Yes/No answers. Save a new draft under a new ID. Keep the redline and the reviewer's decision separately. These editable rows cannot authenticate a release or detect an unrecorded change to the amount, duration or exclusions of coverage.

On December 16, 2026, 47 recalculated spreadsheet cases passed 174 cell checks, including the 13 [executed-contract checks](validation/SC-008-signature-checks.csv). Separate LibreOffice Calc runs reproduced the earlier waiver defect and confirmed the revised waiver and logged-release results. Desktop Excel was not tested.

The [Python demo](engine/README.md) allows reference and date updates only. It rejected attempts to change either requirement through a document update. Supplying the sample guarantee cleared the document hold automatically and preserved the approvals. The workbook requires a manual stage change.
