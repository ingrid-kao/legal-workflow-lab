PRAGMA foreign_keys = ON;

CREATE TABLE dataset_settings (
    singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
    as_of_date TEXT NOT NULL CHECK (date(as_of_date) = as_of_date),
    currency TEXT NOT NULL CHECK (currency = 'USD'),
    fictional INTEGER NOT NULL CHECK (fictional = 1),
    policy_id TEXT NOT NULL,
    threshold_yellow_usd NUMERIC NOT NULL,
    threshold_red_usd NUMERIC NOT NULL,
    near_term_days INTEGER NOT NULL,
    source_sha256 TEXT NOT NULL,
    source_notes TEXT NOT NULL,
    source_metadata_json TEXT NOT NULL,
    CHECK (threshold_yellow_usd >= 0),
    CHECK (threshold_red_usd >= threshold_yellow_usd)
);

CREATE TABLE contracts (
    contract_id TEXT PRIMARY KEY,
    contract_type TEXT NOT NULL,
    counterparty TEXT NOT NULL,
    business_owner TEXT NOT NULL,
    value_usd NUMERIC CHECK (value_usd IS NULL OR value_usd >= 0),
    risk_trigger TEXT,
    stage TEXT NOT NULL,
    next_action TEXT,
    approval_due TEXT,
    target_signature TEXT,
    actual_signature TEXT,
    renewal_date TEXT,
    -- No affinity: SQLite must not convert a text period or a real into an integer.
    notice_days CHECK (notice_days IS NULL OR
                       (typeof(notice_days) = 'integer' AND notice_days >= 0)),
    notice_basis TEXT,
    notice_method TEXT,
    notice_source_verified TEXT,
    coi_required TEXT,
    coi_expiry TEXT,
    coi_evidence TEXT,
    entity_verified TEXT,
    signature_authority TEXT,
    template_unchanged TEXT,
    personal_data TEXT,
    controlled_technology TEXT,
    other_red_flag TEXT,
    reviewer_check TEXT,
    source_locator TEXT NOT NULL,
    review_notes TEXT,
    expected_rag TEXT NOT NULL CHECK (expected_rag IN ('GREEN','YELLOW','RED','NEEDS INPUT'))
);

-- Retain the original JSON value when the period requires source review.
CREATE TABLE notice_day_exceptions (
    contract_id TEXT PRIMARY KEY REFERENCES contracts(contract_id),
    original_json TEXT NOT NULL
);

CREATE TABLE obligations (
    obligation_id TEXT PRIMARY KEY,
    contract_id TEXT NOT NULL REFERENCES contracts(contract_id),
    milestone TEXT NOT NULL,
    description TEXT NOT NULL,
    owner TEXT NOT NULL,
    planned_date TEXT,
    actual_date TEXT,
    budget_usd NUMERIC,
    committed_usd NUMERIC,
    actual_cost_usd NUMERIC,
    invoice_number TEXT,
    invoiced_usd NUMERIC,
    paid_usd NUMERIC,
    acceptance_required TEXT,
    acceptance_evidence TEXT,
    reviewer_check TEXT,
    source_locator TEXT NOT NULL
);

CREATE TABLE compliance_calendar (
    compliance_id TEXT PRIMARY KEY,
    entity TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    obligation TEXT NOT NULL,
    owner TEXT NOT NULL,
    planned_due TEXT,
    completed_date TEXT,
    source TEXT NOT NULL,
    reviewer_check TEXT
);

CREATE INDEX idx_contracts_renewal ON contracts(renewal_date);
CREATE INDEX idx_contracts_value ON contracts(value_usd);
CREATE INDEX idx_obligations_contract ON obligations(contract_id);
CREATE INDEX idx_obligations_due ON obligations(planned_date, actual_date);
CREATE INDEX idx_calendar_due ON compliance_calendar(planned_due, completed_date);

-- Apply Unicode White_Space to a working copy only. Include pasted zero-width
-- spaces and byte order marks. The original entries stay intact.
CREATE VIEW v_review_whitespace AS
SELECT char(9,10,11,12,13,32,133,160,5760,8192,8193,8194,8195,8196,8197,
            8198,8199,8200,8201,8202,8232,8233,8239,8287,12288,8203,65279) AS characters;

-- The reports read option fields (Yes, No, Verified, Payment and the like) through
-- these comparison copies: surrounding white space and letter case are ignored and
-- nothing else. The tables keep every entry as typed. A copy that matches none of a
-- field's options is an unknown answer. It is listed for review, never read as No.
CREATE VIEW v_contract_options AS
SELECT c.*,
       lower(trim(ifnull(c.contract_type, ''), w.characters)) AS contract_type_option,
       lower(trim(ifnull(c.risk_trigger, ''), w.characters)) AS risk_trigger_option,
       lower(trim(ifnull(c.stage, ''), w.characters)) AS stage_option,
       lower(trim(ifnull(c.notice_basis, ''), w.characters)) AS notice_basis_option,
       lower(trim(ifnull(c.notice_source_verified, ''), w.characters)) AS notice_source_verified_option,
       lower(trim(ifnull(c.coi_required, ''), w.characters)) AS coi_required_option,
       lower(trim(ifnull(c.coi_evidence, ''), w.characters)) AS coi_evidence_option,
       lower(trim(ifnull(c.entity_verified, ''), w.characters)) AS entity_verified_option,
       lower(trim(ifnull(c.signature_authority, ''), w.characters)) AS signature_authority_option,
       lower(trim(ifnull(c.template_unchanged, ''), w.characters)) AS template_unchanged_option,
       lower(trim(ifnull(c.personal_data, ''), w.characters)) AS personal_data_option,
       lower(trim(ifnull(c.controlled_technology, ''), w.characters)) AS controlled_technology_option,
       lower(trim(ifnull(c.other_red_flag, ''), w.characters)) AS other_red_flag_option,
       lower(trim(ifnull(c.reviewer_check, ''), w.characters)) AS reviewer_check_option
FROM contracts c
CROSS JOIN v_review_whitespace w;

CREATE VIEW v_obligation_options AS
SELECT o.*,
       lower(trim(ifnull(o.milestone, ''), w.characters)) AS milestone_option,
       lower(trim(ifnull(o.acceptance_required, ''), w.characters)) AS acceptance_required_option,
       lower(trim(ifnull(o.acceptance_evidence, ''), w.characters)) AS acceptance_evidence_option
FROM obligations o
CROSS JOIN v_review_whitespace w;

-- The computed result does not read expected_rag. Reference labels are retained
-- only for fixture verification, not as approval decisions.
CREATE VIEW v_contract_risk AS
SELECT c.*,
    CASE
        WHEN c.personal_data_option = 'yes'
          OR c.controlled_technology_option = 'yes'
          OR c.other_red_flag_option = 'yes'
          OR c.risk_trigger_option IN (
              'residuals','personal data','shared-model training',
              'controlled technology','sanctions alert','export-control alert',
              'unlimited liability','exclusivity','noncompete'
          )
          OR c.value_usd >= s.threshold_red_usd
        THEN 'RED'
        WHEN c.value_usd IS NULL
          OR typeof(c.value_usd) NOT IN ('integer', 'real')
          OR c.value_usd < 0
          OR trim(ifnull(c.contract_id, '')) = ''
          OR c.contract_type_option NOT IN ('nda','saas','services','hardware supply','equipment','lease','subcontract')
          OR c.risk_trigger_option NOT IN ('none','nonstandard term')
          OR c.entity_verified_option NOT IN ('yes','no')
          OR c.signature_authority_option NOT IN ('yes','no')
          OR (c.contract_type_option = 'nda' AND c.template_unchanged_option NOT IN ('yes','no'))
          OR c.personal_data_option NOT IN ('yes','no')
          OR c.controlled_technology_option NOT IN ('yes','no')
          OR c.other_red_flag_option NOT IN ('yes','no')
          OR c.reviewer_check_option NOT IN ('verified','pending')
        THEN 'NEEDS INPUT'
        WHEN c.value_usd >= s.threshold_yellow_usd
          OR c.risk_trigger_option <> 'none'
          OR c.entity_verified_option <> 'yes'
          OR c.signature_authority_option <> 'yes'
          OR (c.contract_type_option = 'nda' AND c.template_unchanged_option = 'no')
          OR c.reviewer_check_option <> 'verified'
        THEN 'YELLOW'
        ELSE 'GREEN'
    END AS computed_rag
FROM v_contract_options c
CROSS JOIN dataset_settings s;

-- q01 and q05 use the same decision. A draft date still requires a signature.
CREATE VIEW v_notice_review AS
WITH reviewed AS (
    SELECT c.*, s.as_of_date,
           CASE
               WHEN c.renewal_date IS NULL THEN 'NO RENEWAL DATE RECORDED'
               WHEN c.notice_basis_option <> 'calendar' THEN 'MANUAL REVIEW - NOTICE BASIS'
               WHEN x.contract_id IS NOT NULL THEN 'MANUAL REVIEW - INVALID NOTICE DAYS'
               WHEN c.notice_days IS NULL THEN 'MANUAL REVIEW - MISSING NOTICE DAYS'
               WHEN typeof(c.notice_days) <> 'integer' OR c.notice_days < 0
                    OR c.notice_days > julianday(c.renewal_date) - julianday('0001-01-01')
                    OR julianday(c.renewal_date) IS NULL THEN 'MANUAL REVIEW - INVALID NOTICE DAYS'
               WHEN c.notice_source_verified_option <> 'yes' THEN 'MANUAL REVIEW - SOURCE UNVERIFIED'
               WHEN length(trim(ifnull(c.notice_method, ''), w.characters)) = 0
                    THEN 'MANUAL REVIEW - MISSING NOTICE METHOD'
           END AS hold
    FROM v_contract_options c
    LEFT JOIN notice_day_exceptions x ON x.contract_id = c.contract_id
    CROSS JOIN dataset_settings s
    CROSS JOIN v_review_whitespace w
)
SELECT contract_id, counterparty, business_owner,
       renewal_date, notice_days, notice_basis, notice_method,
       notice_source_verified, source_locator,
       CASE WHEN hold IS NULL THEN date(renewal_date, '-' || notice_days || ' days')
       END AS calculated_notice_date,
       CASE
           WHEN hold IS NOT NULL THEN hold
           WHEN actual_signature IS NULL OR date(actual_signature) > date(as_of_date)
           THEN 'DRAFT ESTIMATE - CONFIRM SIGNATURE BEFORE RELYING ON THIS DATE'
           ELSE 'CALCULATED - VERIFY NOTICE DELIVERY'
       END AS notice_gate
FROM reviewed;
