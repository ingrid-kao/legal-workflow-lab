# One corrected receipt, two notice deadlines

Ingrid Kao | Suspension and resumption register | December 16, 2026

The erection crew says it received stop notice SN-03 a day later than the site log shows. That one day changes the follow-up call. Under the fictional subcontract, the crew's schedule notice could still be timely. The site manager also needs to find out what happened between the effective date of the stop and the crew's receipt.

## Reproduce the change

1. Open a copy of the [worked example](Ingrid_Kao_Suspension_Resumption_Register_Example.xlsx). Keep `Review!B5` at December 11, 2026. The [one-page case](Ingrid_Kao_Suspension_Resumption_Case.pdf) shows the original facts.
2. Find WP-03 in `Scope` and check the evidence reference in `I11`. Assume a verified receipt establishes delivery on December 9. Change only `Scope!J11` from December 8 to December 9. Leave the stop effective date in `H11` alone.
3. Recalculate and compare N-04 with the customer notice, N-01. The addresses below assume the original row order.

| Record | Original | Corrected |
| --- | --- | --- |
| Stop record, `Scope!U11` | Recorded | Late stop receipt |
| Restart status, `Scope!C11` | On hold | On hold |
| N-04 trigger, `Notices!J12` | Dec 8 | Dec 9 |
| N-04 deadline, `Notices!D12` | Dec 10 | Dec 11 |
| N-04 status, `Notices!E12` | Overdue | Due today |
| N-01 deadline, `Notices!D9` | Dec 12 | Dec 12 |
| Deadline margin, `Notices!R12` | 2 days | 1 day |
| Stop or restart records to check, `Review!H8` | 0 | 1 |
| Notices due today or overdue, `Review!B8` | 2 | 2 |

SC-16 § 6.1 allows two calendar days after receipt. With a December 9 receipt, December 10 is day one and December 11 is day two. The prime contract runs from a different event. The company received S-01 on December 7, so the five-day deadline under § 9.2 stays December 12. The company already served N-01 on December 10. The margin compares deadlines. It says nothing about how much time the team actually had to prepare that notice.

The combined count in B8 stays at two because N-03 and N-04 now both fall due today. Follow up with the crew before the applicable cutoff, preserve its reply and compare the December 8 site log with the stop instructions. WP-03 still needs a written release before restart.

## How the dates travel

In the [blank register](Ingrid_Kao_Suspension_Resumption_Register.xlsx), set the order, project and review date first. Enter one notice per row. Select a source in `Notices!U`. Columns I and J calculate the event and date. Columns Y and Z show the source check and any linked evidence reference.

| Source in U | Inputs on Notices | Date used |
| --- | --- | --- |
| Order receipt | V holds the order ID from `Review!D5`. | `Scope!D5`, with the receipt reference in F5 |
| Stop receipt | V holds SN-03 and W holds WP-03. | J on the unique Scope row for WP-03. Column I must identify the same notice and its proof, for example `SN-03 / receipt C1`. |
| Notice service | V holds the earlier notice ID, such as N-01. | O on the matching Notices row, with delivery proof in P |
| Other | V describes a separate event. Leave W blank and cite its evidence in T. | Enter this event's own date in X. Leave X blank on linked rows. |

The customer notice ID in Q selects the deadline for comparison. It does not supply the subcontractor's receipt date. The Manual option in K sets a separate due date and requires a basis in N. For example, changing N-01's service date changes N-05's trigger, while the agreed December 18 deadline in letter C-18 stays fixed.

## Additional checks

Start each test with a fresh copy of the example and recalculate.

| Edit | Expected result |
| --- | --- |
| Enter December 10, then December 11 in `Scope!J11`. | The margin moves to zero, then minus one. The customer deadline now comes first. |
| Clear `Scope!J11`, duplicate WP-03 in `Scope!A12`, or change `Notices!W12` to WP-01. Try each separately. | N-04 reads Check trigger. Its trigger date, deadline and margin are blank. Inspect Y and Z and escalate the uncertainty immediately. |
| Enter a second date in `Notices!X12` while Stop receipt is selected. | Y12 reads Check extra date. The register withholds the deadline. |
| Set U12 to Other, describe a separate inspection in V12, clear W12 and enter December 9 in X12. Record the inspection reference in T12. | N-04 uses the inspection date. Its deadline is December 11 even though WP-03 still shows a December 8 receipt. |
| Use the December 9 correction, then enter a December 10 restart in `Scope!Q11` and a fictional field log reference in R11. | C11 reads Restart before release. H8 counts this work package once despite both flags. |

## Keep the correction traceable

Save a dated copy before editing. Retain the original proof and the correction. Record the old and new dates, reason, evidence reference, reviewer and review date in the project file. Cite that record in `Scope!W` for a stop receipt or `Notices!T` for a separate notice event. A disputed receipt calls for a review of both dates. Work to the earlier plausible deadline while the team resolves the discrepancy.

These are fictional contract terms. The register checks recorded dates and references. It cannot authenticate evidence, resolve competing accounts, verify an hourly cutoff or authorize a restart. It keeps no automatic edit history. Work in the input cells and keep complete rows together when sorting. Pasting over a formula can disable a check. A blank deadline leaves the notice obligation unresolved.
