# Contract operations

I built this sample to connect contract intake with risk routing, delivery, acceptance, invoicing and renewal work. The workbook, database and local intake script use fictional records and proposed thresholds.

As in-house counsel, I evaluated Ironclad, working on launch forms, templates and conditional approvals. My contract platform experience also includes DocuSign CLM. This collection makes the underlying process decisions inspectable through local examples.

## Legal intake evaluation case

Read [Legal Intake Evaluation](Ingrid_Kao_Legal_Intake_Implementation_Case.pdf) for my evaluation of Jira Service Management as an intake tool, including the Confluence guidance I maintained, when I was in-house counsel. The second page provides illustrative configuration and acceptance checks.

## Transit Terms work sample

Read [Transit Terms](Ingrid_Kao_Transit_Terms.pdf) for three clauses reviewed for a fictional vehicle transport platform piloting its service with a credit union: a delivery guarantee, a ban on processing shipment data with AI and a confidentiality period. The first page gives my position on each clause; the second shows how each answer changes when the facts do.

## Explore the tracker

Open **Contract_Operations_Tracker.xlsx** and start with the Dashboard. Blue text marks editable inputs. Dark text marks calculated results. In Controls, change the As-of date, the review thresholds or the near-term window; the status words and Dashboard labels follow the window. If a threshold is missing, or RED is not above YELLOW, Controls B8 says so, and routing by contract value pauses until it is fixed. Controls C4 checks the As-of date, and C7 checks that the near-term window is a whole number of days, 0 or more. While either check fails, the statuses and Dashboard counts that need that input name the cell to fix instead of showing zero. A contract with a known RED trigger, such as a sanctions alert, still reads RED and goes to Senior Legal / Finance / Owner; the others read CHECK THRESHOLDS. A milestone or task completed after the As-of date shows as still open on it, as in the SQL reports. Each contract has a Budget check that compares its allocated obligation budget with its value, so an obligation filed under the wrong contract shows on both contracts even when the totals still agree. Notice days must be a whole number, zero or more. Maintain the Contracts, Obligations and Compliance tables as work progresses. The Dashboard prints on one landscape page, and the three tables repeat their header row and ID column on each printed page.

**Can one payment need two follow-ups?** For a payment with both amounts entered, the row shows one status at a time. If required acceptance evidence is unverified and money has gone out, the row reads “Paid exception review”. If the Acceptance required entry is blank or is neither Yes nor No, the row reads “Confirm acceptance requirement”, even when the evidence is marked Verified. Otherwise a payment against a zero invoice reads “Paid without invoice: review”. An excess over a positive invoice reads “Overpaid by $N: review”. The Dashboard counts overpayments independently. If either amount is blank, the row reads “Missing amount” and the overpayment check skips that line. The Dashboard counts it as a missing amount. A payment line with either amount entered also stays in the acceptance holds until its Acceptance required entry is No, or is Yes with verified evidence. For this status and the acceptance holds, Yes, No, Verified and the milestone type are read without regard to letter case or to spaces around the entry, including non-breaking, full-width and zero-width spaces. A line whose Milestone is blank or is not Payment, Invoice, Delivery or Acceptance reads “Confirm milestone type”, and the Dashboard names it beside the acceptance holds.

In a copy of the fictional example OB006, change the payment to $32,001. Leave the $32,000 invoice and missing acceptance evidence as they are. The row flags acceptance. With the same inputs in the database, SQL query q06 lists both exceptions. I’d check who can locate the acceptance record and who can reconcile the extra dollar. A signed acceptance record would still leave that dollar unexplained.

<img src="../assets/illustrations/case-budget-400-960.webp" width="440" alt="Two contract boxes, C001 and C002. A $400 slip sits in C002, circled in red: it belongs to C001.">

The sample contains 24 contracts, 48 obligations and 12 illustrative calendar tasks. Known contract value totals **$2,141,498**; one contract value remains unknown. Two obligation rows allocate each contract budget 60% / 40%, so budget totals reconcile without double counting.

Four contracts (C001, C007, C013 and C016) show payments totaling $143,400 but no recorded signature date. Reconcile each against the executed agreement and the payment records. The register dates each milestone’s completion, not each payment, so it cannot show whether a payment went out before signature.

The proposed risk bands use inclusive thresholds: **$100,000 starts YELLOW** and **$250,000 starts RED**. Known critical risk takes priority over missing facts. Missing or invalid required inputs return NEEDS INPUT. The tracker’s GREEN risk band is separate from the stricter NDA workflow eligibility test in the intake script.

Calendar notice dates calculate only when the source, method and calendar-day basis are verified. Business-day terms require manual review. The Dashboard’s notice counts include records that are not yet signed: on the sample’s as-of date, November 10, 2026, both notice dates that have passed are on unsigned records (C018 and C021), and two of the five dates due within 30 days are on signed contracts (C010 and C014). The Dashboard labels for these two counts say how many are not yet signed. Queries q01 and q05 in the SQLite example show each contract’s stage beside its notice date. On a record not yet signed, that date is a draft estimate, and both reports ask for the signature before anyone relies on it. A COI supports insurance review; confirm the policy and endorsements. The calendar tasks are sample schedules rather than statutory deadline statements.

When adding records, extend the table formulas and the Dashboard’s bounded source ranges. Keep contract IDs stable so related obligations remain connected.

## Run the SQLite example

Python 3.10 or later is sufficient. The script uses only the standard library and runs from any working directory.

```bash
python3 database/build_database.py
```

This rebuilds `database/contracts_demo.sqlite` from `synthetic_data.json` and exports the six queries in `database/queries.sql` to CSV:

| Query | Operating question |
|---|---|
| q01 | Which renewal dates fall within 90 days? |
| q02 | Which values meet the review thresholds? |
| q03 | Which required insurance records need attention? |
| q04 | Which acceptance or payment milestones lack recorded completion? |
| q05 | Which notice dates need action or manual review? |
| q06 | Which budgets, invoices, payments or acceptance records show exceptions? |

Use `--as-of 2026-12-01` to change the reporting date. A milestone completed after that date is still listed as open (q04), and a contract signed after it counts as not yet signed (q01, q05). Only these two are dated: other stages, such as Negotiation or Approval, come from the saved register, which keeps no history of them. A draft's estimated notice date carries a prompt to confirm the signature first; the delivery prompts stay with signed contracts. Invoiced and paid amounts come from the saved register, which has no dated payment entries, so q04 and q06 do not show how much had been paid by the report date. CSV exports use `\N` for SQL NULL; an empty field preserves an original empty string. Missing money remains unknown rather than becoming zero.

Give each reporting date its own folder so the November 10 files are not overwritten. For December 1, 2026, with dated copies for forwarding:

```bash
python3 database/build_database.py --as-of 2026-12-01 --output-dir reports/2026-12-01 --audit-dir reports/2026-12-01 --share-copies
```

After the checks pass, `--share-copies` writes a copy of each result named with its reporting date, such as `q04_overdue_acceptance_payment_milestones_as_of_2026-12-01.csv`, with the date repeated in a first column, `as_of_date`. The date is a calendar day, as in the rest of the database. The six standard CSV files keep their names and columns, and a copy with no rows still shows its date in the file name.

The database, six reports and any dated copies are prepared together. If validation fails, the previous files stay in place. Check the error shown in the terminal. With `--audit-dir`, each failure also has its own log in that folder.

Use a new, empty folder for each run, even when the report date stays the same. To share the reports, include `--share-copies` and send only the files from that successful run. If a folder already holds share copies for the report date and a later run leaves the option out, the run stops before anything is replaced. The summary printed after each run lists the files it wrote.

Option fields such as Yes, No, Verified and Payment are read without regard to spaces around the entry or its letter case. The tables and the CSV files keep each entry as typed. An entry that matches none of a field’s options is never read as No: q03, q04 and q06 list the record for confirmation, and the summary names the record and the field.

In q01 and q05, a missing or invalid notice period leaves the date open for manual review. Check the original agreement for the number of calendar days and the method of notice. The period must be a nonnegative integer and the method cannot be blank. In q06, an invoice number consisting only of whitespace counts as missing when the invoiced amount is positive. The database preserves the original entries, including tabs, nonbreaking spaces and full-width spaces.

**Invoice balances in q06**

For a $48,000 invoice and a payment of $48,000.01, q06 flags an overpayment and shows a balance of −$0.01. If either amount is missing, the balance remains unknown. Enter both totals in dollars. The query subtracts the payment from the invoice in integer cents. The builder checks the result against the original amounts and stops for review if either total includes a fraction of a cent. The difference between actual cost and budget is worked out the same way, and budget, committed and actual cost amounts follow the same whole-cent rule.

## Run the local intake example

Use Node.js 18 or later. No packages are required. Open the `automation` folder inside `02_legal_ops` and run these commands there. The bundled example assumes the reference policy has been validated.

```bash
node run_demo.js
node test_triage.js
node test_normalize_conflicts.js
node test_import_headers.js
```

In the same folder, copy `demo_request.json` to `my_request.json` and edit the copy. The first command below uses the default for imported files. Use the second only after independently confirming the applicable policy.

```bash
node run_demo.js my_request.json
node run_demo.js --policy-validated my_request.json
```

The importer reads the field ID before the first vertical bar. Spaces around the ID or bar do not change the field. If two columns name the same field, or one field has multiple answers, the reviewer must resolve the conflict. The output preserves the original column positions, labels and values in `conflict_sources`. Check unfamiliar columns in `unmapped_inputs` before completing intake.

If `personal_data` says No and `personal_data | Current` says Yes, the request stays on hold even with an extra space before the bar. A separate critical risk still routes the request to RED. The conflict remains open in either column order.

The `legal_reference_policy_validated` field in an imported file cannot validate the policy. The command-line flag sets `policyValidated` for that run only. Without it, an otherwise eligible imported NDA goes to Legal and Finance. The importer also flags ambiguous currency formats for review. A request ID or business owner that holds only spaces or invisible characters counts as missing. The result lists the field in `unreadable_fields` with the characters entered, gives `null` for an unreadable request ID and holds the request. The original request is not changed. Two answers for the same field are reported as a conflict instead. The command line compares the amount as written in the file with the USD 100,000 and USD 250,000 thresholds, so a long decimal just below a threshold is not rounded up to it.

For a full local record, run `node run_demo.js --audit my_request.json`. The audit pairs each original column with its field ID and lists the values used for routing. It includes the entire form. Limit access to the reviewers who need it.

The route identifies reviewers and outstanding information. Only a routine, unchanged NDA that satisfies the policy, identity, authority and risk checks can enter the approved self-service workflow. Signature authority remains a separate decision.

The flow diagram shows how intake connects to that review and then to contract obligations. The scripts run locally and make no external service calls.
