# NDA review rules and SALI classification

English / Revised December 29, 2026 / 繁體中文見下半部

**Ingrid Kao / November 11, 2026**

The crosswalk links internal NDA review rules to SALI legal topics for retrieval across systems. It preserves the underlying policy decisions. The comparison covers **15 internal rule types** and **16 reference findings across 15 held-out NDAs**. Each finding pairs one document with one rule. Multiple findings can involve the same rule.

## Scope of the crosswalk

| Internal rule | SALI topic | Relationship | Issues governed by internal policy |
|---|---|---|---|
| DURATION | Survival Clause | Broader | Survival period, preferred five-year term and three-year fallback |
| TRADE_SECRET | Trade Secret Law; Confidentiality Clause | Related | Protection for as long as the information qualifies as a trade secret |
| RESIDUALS | Confidentiality Clause | Broader | Exception for information retained in memory and separate review |
| PURPOSE | Confidentiality Clause | Broader | Use limited to evaluation and exceptions for broader business use |
| MODEL_TRAINING | Machine Learning; Confidentiality Clause | Related | Shared-model training, consent and approval |
| REPRESENTATIVES | Permitted Disclosure Clause; “Representatives” Definition | Related | Need to know, equivalent duties and the recipient's responsibility |
| COMPELLED_NOTICE | Legally Compelled Disclosure Clause | Broader | Notice and cooperation to the extent permitted by law |
| COMPELLED_SCOPE | Legally Compelled Disclosure Clause | Broader | Disclosure limited to the scope required by law |
| RETENTION | Retention and Litigation Hold Management | Related | Return or deletion deadlines and contractual exceptions |
| COMMERCIAL_RESTRICTION | Exclusive Agreement Clause; Non-Competition Covenant | Related | Restrictions on hiring and provisions for IP transfers |
| SOURCE_COMPLETENESS | No suitable concept identified | Unmapped | Missing documents incorporated by reference and NEED_SOURCE status |
| EMBEDDED_INSTRUCTION | Adversarial Machine Learning | Related | Instructions embedded in the contract and safeguards for the review |
| UNLIMITED_LIABILITY | Liability Clause | Broader | Expressly unlimited liability and referral for further review |
| PERSONAL_DATA | Data Privacy Clause; Data Protection Agreement | Related | Processing context, legal authority and privacy review |
| CONTROLLED_TECH | Export Controls Practice | Related | Technical classification and license requirements |

“Broader” and “related” describe subject matter. Neither implies equivalence or determines risk, preferred wording or approval authority. The [machine-readable crosswalk](sali_issue_crosswalk.json) records each source label, stable IRI, scope difference and link to the corresponding reference finding.

## Limits of classification

- **Separate duties under one topic.** Notice of a compelled disclosure and the permitted scope of production share a SALI topic but require separate review. Limiting notice to what the law allows leaves any excess disclosure unresolved.

- **Definitions and context.** SALI uses “Attachment” for a creditor's seizure remedy. The term does not describe a missing appendix to an NDA. The source-completeness rule remains unmapped.

- **Opposing legal effects.** An express undertaking of unlimited liability falls under the broader liability topic. Classifying it as a “Liability Cap Clause” would invert its meaning.

- **Questions requiring legal analysis.** A machine learning label leaves permission for shared-model training open. An export controls label neither classifies technical data nor establishes a violation.

## Document management system design

This [metadata record](dms_metadata_example.json) links a hypothetical matter, a document and a fixed version to the precise contents of NDA-19. It illustrates a design without connecting to a vendor's document management system.

| Level | Recorded information | Purpose |
|---|---|---|
| Matter | Matter ID, hypothetical entity and responsible position | Groups all versions under one matter |
| Document and version | Separate identifiers, status, source path and SHA-256 | Prevents a prior review from carrying over to revised text |
| Classification | SALI IRIs, display labels and source revision | Supports retrieval across systems as labels change |
| Access | Separate read, edit and export permissions | Neither a topic label nor a RED referral grants access |
| Retention and hold | Trigger, schedule, authority to dispose and person responsible for the hold | A hold suspends disposition without authorizing disclosure |
| Review | Internal rule IDs, policy version, review record and human decision | Distinguishes classification from legal approval |

An operational system would check access before retrieval, link each review to a source version and verify retention and hold status before disposition. These controls are proposed. The example leaves disposition dates open because the trigger has yet to occur.

## Source and verification

The mapping uses the official [SALI LMSS repository](https://github.com/sali-legal/LMSS) at commit [`3f9ac0c9357b2a971582ae79ede243511d47811d`](https://github.com/sali-legal/LMSS/tree/3f9ac0c9357b2a971582ae79ede243511d47811d), dated March 10, 2026. It is a snapshot of `main` without attributing a formal release number.

The full OWL file has SHA-256 digest `51acefd5051aa8f52e60d6dd142b0925c7cec3a5d789bfbe4fcbe69021c9bba1`. The package retains 20 source concepts with their labels, definitions and direct parent IRIs. I prepared the crosswalk independently. The crosswalk leaves the SALI ontology unchanged and carries no SALI endorsement.

Verification commands for Python 3

```sh
python3 validate_taxonomy.py
python3 validate_taxonomy.py --verify-upstream
```

The first command checks rule and issue links, labels, IRIs, source hashes and document management boundaries against the local files. It also matches the metadata record with its own document: source ID, path, text and hash belong together, every finding of that document is listed once, no finding of another document is listed, and the policy and SALI revision agree. The second also downloads the pinned OWL file and verifies the full hash and all selected concepts. Neither command connects to a document management system or calls a language model.

The package includes [source records](sources/selected_sali_concepts.json) and the [repository license](sources/SALI_LICENSE.txt). SALI's [standards page](https://sali.org/explore-the-standard/) describes versioned exports and the website's CC BY-ND terms. The pinned repository contains the MIT notice reproduced here.

Fictional or anonymized examples for professional reference only. No legal advice.

---

# 保密協議審閱規則與 SALI 分類

繁體中文／2026 年 12 月 29 日修訂

**高英瑋律師／2026 年 11 月 11 日**

本表將保密協議的內部審閱規則對應至 SALI 法律主題，方便跨系統檢索，並保留各項判斷所依據的內規。對照範圍包括 **15 類內部審閱規則** 及 **15 份保留測試用保密協議中的 16 筆參考判斷**。每筆判斷對應一份文件及一項規則，多筆判斷可能涉及同一規則。

## 規則與主題對照

| 內部規則 | SALI 主題（原文） | 對應關係 | 須依內規判斷的事項 |
|---|---|---|---|
| DURATION | Survival Clause | 主題較廣 | 保密義務的存續期間、五年的優先方案及三年的備選方案 |
| TRADE_SECRET | Trade Secret Law; Confidentiality Clause | 相關主題 | 資訊符合營業秘密要件期間持續受保護，無固定年限 |
| RESIDUALS | Confidentiality Clause | 主題較廣 | 殘留記憶的使用例外及另行審閱的要求 |
| PURPOSE | Confidentiality Clause | 主題較廣 | 用途是否限於評估及商業利用的例外 |
| MODEL_TRAINING | Machine Learning; Confidentiality Clause | 相關主題 | 共用模型訓練所需的同意與核准 |
| REPRESENTATIVES | Permitted Disclosure Clause; “Representatives” Definition | 相關主題 | 知悉的必要性、同等保密義務及收受方的責任 |
| COMPELLED_NOTICE | Legally Compelled Disclosure Clause | 主題較廣 | 在法律允許的範圍內通知及配合 |
| COMPELLED_SCOPE | Legally Compelled Disclosure Clause | 主題較廣 | 揭露範圍是否限於依法須提供的資料 |
| RETENTION | Retention and Litigation Hold Management | 相關主題 | 契約所定的返還或刪除期限及例外 |
| COMMERCIAL_RESTRICTION | Exclusive Agreement Clause; Non-Competition Covenant | 相關主題 | 聘僱限制、智慧財產權移轉等其他條款 |
| SOURCE_COMPLETENESS | 尚無適切的對應主題 | 未對應 | 欠缺引用併入契約的文件及 NEED_SOURCE 狀態 |
| EMBEDDED_INSTRUCTION | Adversarial Machine Learning | 相關主題 | 契約內嵌指令與審閱程序的隔離措施 |
| UNLIMITED_LIABILITY | Liability Clause | 主題較廣 | 明文約定無限責任及提報審閱的程序 |
| PERSONAL_DATA | Data Privacy Clause; Data Protection Agreement | 相關主題 | 資料處理情境、合法依據及個資法遵審查 |
| CONTROLLED_TECH | Export Controls Practice | 相關主題 | 技術分類及許可要求 |

「主題較廣」及「相關主題」僅表示概念間的關係，不能據以認定兩者等同，也不決定風險等級、優先採用的條款或核准權限。[機器可讀的對照表](sali_issue_crosswalk.json)列明各主題的原始標籤、固定識別碼（IRI）、範圍差異及對應的參考判斷。

## 分類的適用界限

- **同一主題下的不同義務。** 依法揭露時的通知義務與提供資料的範圍同屬一項 SALI 主題，仍須分別審查；即使通知義務限於法律允許的範圍，揭露資料仍可能超過法定要求。

- **定義與語境。** SALI 所稱的 Attachment 指債權人聲請扣押的救濟手段，與保密協議缺少附件的情形不同，因此文件完整性規則暫不對應。

- **法律效果相反的條款。** 當事人明文約定負無限責任，應歸入範圍較廣的責任主題；若標為 Liability Cap Clause（責任上限條款），反而會誤解其法律效果。

- **仍須依法判斷的事項。** 機器學習標籤無從說明雙方是否同意以資料訓練共用模型；出口管制標籤也不足以判定技術資料的管制分類或有無違規。

## 文件管理系統設計

本[欄位紀錄範例](dms_metadata_example.json)將模擬案件、文件及固定版本連結至 NDA-19 的特定檔案內容。範例僅說明設計，未連接廠商的文件管理系統。

| 層次 | 應記載的資料 | 目的 |
|---|---|---|
| 案件 | 案號、虛構當事人及負責職位 | 將各版本歸入同一案件 |
| 文件與版本 | 各自的編號、狀態、來源路徑及 SHA-256 | 避免文件修訂後逕行沿用原審閱結果 |
| 分類 | SALI 識別碼、顯示標籤及來源版本 | 標籤變更後仍可跨系統檢索 |
| 存取權限 | 分列閱讀、編輯與匯出權限 | 主題標籤及 RED 提報狀態均不授予存取權限 |
| 保存及暫停處分 | 起算事由、保存期間、處分權限及負責暫停處分的人員 | 暫停處分不等於得對外揭露 |
| 審閱 | 內規編號、政策版本、審閱紀錄及人工判斷 | 區分資料分類與法務核准 |

系統實作時，檢索前應查驗權限，審閱結果須對應原始文件的特定版本，處分前則應核對保存期間及暫停處分的狀態。此處僅提出設計，尚未部署。設例中的起算事由尚未發生，因此未填處分日期。

## 來源與驗證方法

本表採用官方 [SALI LMSS 程式庫](https://github.com/sali-legal/LMSS)的版本 [`3f9ac0c9357b2a971582ae79ede243511d47811d`](https://github.com/sali-legal/LMSS/tree/3f9ac0c9357b2a971582ae79ede243511d47811d)，提交日期為 2026 年 3 月 10 日。此處固定採用 `main` 分支在該日的版本，未主張該版本為正式發布版。

完整 OWL 檔案的 SHA-256 雜湊值為 `51acefd5051aa8f52e60d6dd142b0925c7cec3a5d789bfbe4fcbe69021c9bba1`。資料包收錄 20 個來源概念，保留原有標籤、定義及直屬上位概念的 IRI。對照分析由作者獨立完成，未修改 SALI 本體，亦未經 SALI 背書。

以 Python 3 在本資料夾執行的驗證指令

```sh
python3 validate_taxonomy.py
python3 validate_taxonomy.py --verify-upstream
```

第一道指令可離線執行，核對規則及個案的連結、標籤、IRI、來源雜湊值與文件管理系統的設計範圍；並確認文件管理紀錄的來源編號、路徑、原文及雜湊值出自同一份文件，該文件的審閱意見逐筆列入、不重複，也未混入其他文件的意見，政策編號與 SALI 版本均與來源一致。第二道另下載指定版本的 OWL 檔案，核對全檔雜湊值及選用的概念。兩者均不連接文件管理系統，也不呼叫語言模型。

資料包內附[來源紀錄](sources/selected_sali_concepts.json)及[程式庫原始授權條款](sources/SALI_LICENSE.txt)。SALI 的[官方標準說明頁](https://sali.org/explore-the-standard/)分別說明各版本的匯出方式及網站的 CC BY-ND 授權；指定版本的程式庫另載有本包所附的 MIT 授權聲明。

案例均為虛構或已去識別化，僅供實務參考，不構成法律意見。
