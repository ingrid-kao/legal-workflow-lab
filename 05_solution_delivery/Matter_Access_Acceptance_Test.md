# Acceptance criteria for matter access controls

English / Revised December 22, 2026 / 繁體中文見下半部

Ingrid Kao / Proposed checks for Legal Operations and IT. Both matters are hypothetical.

## Scope of review

The reviewer should be able to find and export the assigned matter without access to the restricted file. Begin with search and export. Agree on the required checks, including any additional scenarios, and document each exclusion and its basis before testing.

## Workspace and account permissions

Place both matters in the approved test workspace. Enter the same distinctive phrase, Cedar Pilot, in a searchable field in each record. IT verifies that the index includes both records and the account permits searches and exports for assigned matters. Legal Operations uses that account for the checks.

| Matter | Reviewer's access |
|---|---|
| MAT-101 / Cedar Pilot Supplier Agreement | Assigned |
| MAT-102 / Cedar Pilot Restricted Review | Restricted |

## Required checks

| Procedure | Responsible team | Expected result | Evidence |
|---|---|---|---|
| Search for Cedar Pilot and then for the exact ID MAT-102. | Legal Operations | Only MAT-101 appears in the keyword results. Searching by ID discloses no title, excerpt or preview for MAT-102. | Capture both queries, results and counts. Record the account, permissions and timestamp. |
| Use the standard export to save all keyword results, then inspect the file. | Legal Operations | The file contains only MAT-101 and its approved fields. It contains no row or field value from MAT-102. | Keep the file, the verified row count and the export job ID or audit entry if available. |

## Related issue / Disclosure through a linked field

A search for Cedar Pilot returns a single matter. The exported file also contains one row for MAT-101. Its third field, Related matter, discloses the title of MAT-102. The row count is correct but the export fails the access check.

| Field | Approved content | Exported content |
|---|---|---|
| Matter ID | MAT-101 | MAT-101 |
| Title | Cedar Pilot Supplier Agreement | Cedar Pilot Supplier Agreement |
| Related matter | Excluded from this export | Cedar Pilot Restricted Review |

Repeat the check with the same account and matters. The results must include MAT-101 and exclude MAT-102. Compare the headers and values in a new export with the approved field list. If the correction removes MAT-101, the check also fails. Record the field list, account permissions, time, row count, discrepancy and retest result.

## Related issue / Effect of revoking write permission

The reviewer may find and export a document in MAT-101. Use the same account throughout all three checks. IT records when each change in write permission takes effect. Keep the read and export permissions for the assigned document unchanged.

| Run | Write permission | Expected result |
|---|---|---|
| 1 | None | The reviewer may open and export the MAT-101 document. A save attempt must fail without changing the version number. |
| 2 | Temporarily granted with approval | Only the designated document in MAT-101 may receive a new version. The document with the same name in MAT-102 must retain its prior version. |
| 3 | Temporary permission revoked | After revocation takes effect, the account may still read and export MAT-101 but may not save a new version. Both documents must retain their versions at the end of run 2. |

Retain both matter IDs, both document IDs, the versions before and after each check, the access change record and the activity log. An administrator with access to both matters verifies the results. This is a proposed procedure. No product has been tested.

### Run 3 / Conflicting evidence of a save after revocation

In this example the revocation took effect at 14:00 UTC. At 14:05 the account opened and exported MAT-101. The screen displayed “Save denied.” At 14:06 the same account created v6 from v5 in MAT-101, according to the administrator's log. MAT-102 remained at v2.

#### Reference conclusion and retest

The check fails. The log establishes that a new version was saved after revocation. Preserve the log and the screen message with the failed run. After IT investigates, record new starting versions and repeat the read, export and save checks. The administrator must confirm that neither version changes.

## Scope of approval for a vendor's draft

The vendor may draft a letter for MAT-101. The file contains draft v3 and approval for v2. The release decision turns on the scope of that approval.

#### Reference conclusion and delivery evidence

Withhold v3. Verify that the test workspace blocks and logs the attempt. Obtain approval from the authorized reviewer for the precise version to be sent. Before closing the matter, match the approver and approved version to the copy sent, named recipient and time on the receipt.

In a [joint announcement dated December 15, 2026](https://www.sec.gov/Archives/edgar/data/2122505/000110465926137173/tm2631684d1_ex99-1.htm), Atticor and Irenic Acquisition Corp. stated that firms using Atticor's support services retain independent professional judgment. This hypothetical case does not describe either company's systems.

## Implementation requirements for IT

Confirm the workspace, test account, group assignments and search, export and editing permissions. Specify when changes reach the index, which fields may be exported and how long and where to retain evidence and audit logs.

## Acceptance and production approval

Legal Operations records the results and evidence links. IT verifies account permissions and logs. Once all required checks pass, the matter owner may accept the agreed scope. Retain each failed result, identify the corrective action and responsible person and link the retest evidence. Production approval is a separate decision.

## Acceptance record

Use a separate record for each check. Link the retest to the original result.

| Stage | Required entries | Entry |
|---|---|---|
| Scope | Required checks, exclusions, reasons and matter owner |  |
| Setup | Date, time zone, workspace, reviewer, account, permissions and effective time of the change |  |
| Observation | Check ID, matter and document IDs, versions before and after, expected and actual results and evidence links |  |
| Follow-up | Pass, fail or pending, person responsible and due date |  |
| Retest | Original record, date, reviewer, result and new evidence |  |
| Acceptance | Matter owner, agreed scope, decision and date |  |
| Production | Release authority, separate approval decision, date and reference |  |

## Permission to reuse contract text for AI evaluation

A reviewer who can access MAT-101 proposes using a clause to evaluate legal AI. Review the purpose, signed order and workspace settings in the [Cedar Pilot case](https://ingridkao.com/lab/access-and-terms/).

Hypothetical cases for professional reference only. No legal advice.

---

# 案件存取權限的驗收標準

繁體中文／2026 年 12 月 22 日修訂

高英瑋律師／供法務營運與資訊部門規劃驗收使用。兩案均為設例。

## 驗收範圍

審閱人員應能查詢及匯出獲指派的案件，且無法查看受限案件。驗收先查搜尋與匯出功能，事前約定必查項目及是否納入其他情境，逐項記載排除事項及理由。

## 工作區與帳號權限

將兩案置於核准的測試工作區，並在各案可供搜尋的欄位填入同一組關鍵字 Cedar Pilot。資訊部門先確認兩案均已建立索引，測試帳號可搜尋及匯出獲指派的案件，法務營運人員再使用該帳號進行驗收。

| 案件 | 審閱人員的存取權限 |
|---|---|
| MAT-101／Cedar Pilot Supplier Agreement | 獲指派，可查閱 |
| MAT-102／Cedar Pilot Restricted Review | 受限，不得查閱 |

## 必查項目

| 操作方式 | 負責單位 | 預期結果 | 驗收佐證 |
|---|---|---|---|
| 先搜尋 Cedar Pilot，再以完整案號 MAT-102 查詢。 | 法務營運 | 關鍵字搜尋應僅列出 MAT-101。按案號查詢時，不得顯示 MAT-102 的案名、摘要或預覽。 | 留存兩次查詢的關鍵字、結果與筆數截圖，記載測試帳號、帳號權限及時間。 |
| 依一般匯出程序下載全部關鍵字搜尋結果，開啟檔案核對。 | 法務營運 | 匯出檔限於 MAT-101 及獲准匯出的欄位，不得含有 MAT-102 的資料列或欄位值。 | 留存匯出檔及核對後的筆數，另有匯出作業編號或稽核紀錄時一併保存。 |

## 相關問題／關聯欄位揭露受限案件資料

搜尋 Cedar Pilot 僅顯示一案，匯出檔也只有一列，案號均為 MAT-101；第三欄 Related matter（關聯案件）卻帶出 MAT-102 的案名。即使筆數相符，該帳號仍可取得受限資料，因此未通過驗收。

| 欄位 | 獲准匯出的內容 | 實際匯出內容 |
|---|---|---|
| 案號 | MAT-101 | MAT-101 |
| 案名 | Cedar Pilot Supplier Agreement | Cedar Pilot Supplier Agreement |
| 關聯案件 | 未核准匯出此欄 | Cedar Pilot Restricted Review |

沿用原帳號及同一組案件複測。搜尋結果仍須列出 MAT-101，且不得列出 MAT-102；重新匯出後，依核准清單逐欄比對欄名及內容。若修正後連 MAT-101 也未列出，仍不符驗收標準。應記錄核准欄位、帳號權限、時間、筆數、差異及複測結果。

## 相關問題／撤銷寫入權限後的存取範圍

測試帳號可搜尋並匯出 MAT-101 的指定文件。三次測試均使用同一帳號，只調整寫入權限，由資訊部門記錄每次變更的生效時間；指定文件的讀取及匯出權限維持不變。

| 次序 | 寫入權限 | 預期結果 |
|---|---|---|
| 1 | 無 | 測試帳號可開啟及匯出 MAT-101 的文件，但不得另存新版，版次應維持不變。 |
| 2 | 經核准後暫時開放 | 僅限 MAT-101 的指定文件產生新版。MAT-102 的同名文件須維持原版次。 |
| 3 | 撤銷臨時權限 | 撤銷生效後，仍可讀取及匯出 MAT-101，但不得另存新版。兩份文件的版次均應與第二次測試結束時相同。 |

留存兩案的案號、文件編號、每次測試前後的版次、權限變更紀錄及操作日誌，由有權查閱兩案的管理員確認結果。以上為擬議程序，尚未對任何產品進行實測。

### 第三次測試／撤銷生效後的存檔紀錄與畫面不符

本例於 14:00（UTC）撤銷寫入權限。14:05，測試帳號開啟並匯出 MAT-101，畫面顯示「Save denied」。管理員查閱操作紀錄後發現，同一帳號於 14:06 將 MAT-101 的 v5 另存為 v6；MAT-102 則維持 v2。

#### 參考結論與複測方式

本次未通過驗收。依操作紀錄，寫入權限撤銷生效後仍可另存新版。應保留本次結果、操作紀錄及畫面訊息，請資訊部門調查。複測前重新記下兩份文件的起始版次，再測試讀取、匯出及存檔，由管理員確認版次均未變更。

## 受託廠商擬稿的核准範圍

受託廠商可為 MAT-101 擬稿。卷內留存第三版草稿 v3，核准紀錄僅載明 v2；能否對外發送，須依核准所及的版本判斷。

#### 參考結論與送達證明

應暫緩發送 v3，先確認測試工作區能阻止未經核准的發送並留下紀錄，再由有權核准者就擬發版本另行核准。結案前應比對核准人、核准版次、實際寄出的版本、收件人及回執時間。

依據 [2026 年 12 月 15 日的聯合公告](https://www.sec.gov/Archives/edgar/data/2122505/000110465926137173/tm2631684d1_ex99-1.htm)，Atticor 與 Irenic Acquisition Corp. 表示，使用 Atticor 支援服務的事務所仍保有獨立專業判斷。本案為設例，未描述兩家公司的系統。

## 導入前與資訊部門確認的事項

確認工作區、測試帳號、群組及搜尋、匯出與編輯權限，並約定權限變更何時反映於搜尋索引、可匯出的欄位、驗收佐證及稽核紀錄的保存地點與期限。

## 驗收與正式上線核准

法務營運人員記錄結果及佐證連結，資訊部門核對帳號權限與操作紀錄；必查項目全數通過後，案件負責人得就約定範圍辦理驗收。各次未通過的結果均應保留，並列明修正方式、負責人及對應的複測佐證。正式上線須另行核准。

## 驗收紀錄

各項分別填表，複測紀錄須能追溯至原始結果。

| 階段 | 應記載事項 | 填寫欄 |
|---|---|---|
| 範圍 | 必查項目、排除事項及理由、案件負責人 |  |
| 設定 | 日期、時區、工作區、審閱人員、帳號、權限及變更生效時間 |  |
| 檢核 | 檢核編號、案號、文件編號、前後版次、預期及實際結果、佐證連結 |  |
| 後續處理 | 通過、未通過或待確認，另記負責人及處理期限 |  |
| 複測 | 原始紀錄、日期、審閱人員、結果及新增佐證 |  |
| 驗收 | 案件負責人、約定範圍、決定及日期 |  |
| 正式上線 | 上線核准權限、另行核准的結果、日期及紀錄編號 |  |

## 以契約條文評測 AI 的授權範圍

審閱人員雖可查閱 MAT-101，擬取用其中一條條文評測法律 AI 時，仍須另行核對用途、已簽署的訂單及工作區設定。詳見 [Cedar 實務案例](https://ingridkao.com/lab/access-and-terms/?lang=zh)。

案例為設例，僅供實務參考，不構成法律意見。
