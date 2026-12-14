# Matter access acceptance test

Ingrid Kao

One-page sample for Legal Operations and IT. Both matters are fictional.

## Purpose

Verify that a pilot reviewer can find and export an assigned matter while a restricted matter stays out of both results.

## Test setup

Place both matters in the approved test workspace. Put the same unique keyword, Cedar Pilot, in a searchable field on each matter. IT confirms that both records are indexed and that the pilot reviewer has search and export rights for assigned matters. Legal Operations runs the checks using the pilot reviewer account.

| Fictional matter | Pilot reviewer access |
|---|---|
| MAT-101: Cedar Pilot Supplier Agreement | Assigned |
| MAT-102: Cedar Pilot Restricted Review | Restricted |

## Checks

| Check | Responsible | Expected result | Acceptance evidence |
|---|---|---|---|
| Search for Cedar Pilot, then search for MAT-102 by exact ID. | Legal Operations tester | The keyword search returns MAT-101 only. The exact-ID search reveals no title, snippet, or preview for MAT-102. | Screenshots of both searches showing the query, results, and result count. Record the test account, role, and timestamp. |
| Export the full keyword result set using the normal export action. Open the generated file. | Legal Operations tester | The export contains one matter, MAT-101, with the approved fields. It contains no row or data from MAT-102. | Keep the generated test file, the checked row count, and the export job ID or audit entry if available. |

## Extension / One exported row can still disclose a second matter

The reviewer searches for Cedar Pilot. The screen lists one matter and the export has one row, both MAT-101. But the row has a third column, Related matter, that contains the title of MAT-102. The row count passed. The export failed.

| Field | Allowed in the export | Observed |
|---|---|---|
| Matter ID | MAT-101 | MAT-101 |
| Title | Cedar Pilot Supplier Agreement | Cedar Pilot Supplier Agreement |
| Related matter | Not an approved field in this test | Cedar Pilot Restricted Review |

Retest with the same two fictional matters and the same account. MAT-101 must still appear, and MAT-102 must stay out of the results. Compare each header and value in a fresh export with the approved field list. A fix that also removes MAT-101 fails too. Record the approved fields, the account role, the test time, the row count, the difference and the retest result.

## Extension / Read access is not write access

The reviewer can find and export a document in MAT-101. Can the same reviewer save a new version? I’d run the test twice, changing only the reviewer’s write permission.

| Run | Write permission on the test account | Expected result |
|---|---|---|
| 1 | None | The reviewer can open and export the MAT-101 document but cannot save a new version. The version number stays the same. |
| 2 | Granted for the test, with approval | The new version appears only on the designated MAT-101 document. The document with the same name in MAT-102 stays unchanged. |

Keep the matter and document IDs, the version numbers before and after, and the activity log. A test administrator with access to both matters confirms the result. This is a proposed test. No product has been tested.

## Confirm with IT before adoption

Confirm the approved workspace, test account and group memberships, and the access rules that should apply to search and export. Agree on when permission changes reach the search index, which fields the export may include, and where test evidence and audit records should be stored and for how long.

## Sign-off

Legal Operations records the result and evidence links. IT verifies the role configuration and available logs. The matter data owner accepts the test when both checks pass. If either check fails, record the observed result, assign a remediation owner, and retest before sign-off.

## Run record

| Date | Workspace | Tester | Result | Approver |
|---|---|---|---|---|
| &nbsp; | &nbsp; | &nbsp; | &nbsp; | &nbsp; |
