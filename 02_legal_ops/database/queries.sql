-- Each named block is one read-only query. The builder executes these exact
-- statements and exports the actual rows. As-of and thresholds live in
-- dataset_settings. Dates below are calendar dates, not time-of-day findings.
-- Option fields are read through the *_option copies defined in schema.sql: white
-- space around an entry and its letter case do not matter, and an entry that matches
-- no option is listed for confirmation. The columns shown are the entries as typed.

-- name: q01_expiring_within_90_days
SELECT -- Only the signature is dated: a contract signed after the report date counts as not yet signed, and
       -- other stages come from the saved register. A renewal date on a contract not yet signed is a draft
       -- term: the notice gate beside it asks for the signature first.
       c.contract_id, c.contract_type, c.counterparty, c.business_owner,
       CASE WHEN c.stage_option = 'signed' AND (c.actual_signature IS NULL OR date(c.actual_signature) > date(s.as_of_date))
            THEN 'Not yet signed on the report date' ELSE c.stage END AS contract_stage,
       c.renewal_date,
       CAST(julianday(c.renewal_date) - julianday(s.as_of_date) AS INTEGER) AS days_until_renewal,
       c.value_usd, c.computed_rag, n.calculated_notice_date, n.notice_gate,
       c.source_locator
FROM v_contract_risk c
CROSS JOIN dataset_settings s
JOIN v_notice_review n ON n.contract_id = c.contract_id
WHERE date(c.renewal_date) BETWEEN date(s.as_of_date) AND date(s.as_of_date, '+90 days')
ORDER BY c.renewal_date, c.contract_id;

-- name: q02_value_threshold_escalations
SELECT c.contract_id, c.contract_type, c.counterparty, c.business_owner,
       c.value_usd,
       CASE WHEN c.value_usd >= s.threshold_red_usd
            THEN 'RED VALUE BAND - SENIOR LEGAL / FINANCE / BUSINESS OWNER'
            ELSE 'YELLOW VALUE BAND - LEGAL / FINANCE'
       END AS value_escalation,
       c.computed_rag AS overall_rag, c.risk_trigger, c.next_action,
       'DEMONSTRATION ROUTING ONLY - NOT APPROVAL' AS decision_limit
FROM v_contract_risk c
CROSS JOIN dataset_settings s
WHERE c.value_usd >= s.threshold_yellow_usd
ORDER BY c.value_usd DESC, c.contract_id;

-- name: q03_coi_missing_or_expired
SELECT -- An entry in coi_required that reads as neither Yes nor No is listed for confirmation. It is not
       -- read as No, and its evidence is not assessed until the requirement is known.
       c.contract_id, c.counterparty, c.business_owner, c.coi_required,
       c.coi_evidence, c.coi_expiry,
       trim(
           CASE WHEN c.coi_required_option NOT IN ('yes','no')
                THEN 'CONFIRM WHETHER COI IS REQUIRED; ' ELSE '' END ||
           CASE WHEN c.coi_required_option = 'yes' AND c.coi_evidence_option = 'missing'
                THEN 'MISSING COI; ' ELSE '' END ||
           CASE WHEN c.coi_required_option = 'yes' AND c.coi_evidence_option NOT IN ('verified','missing')
                THEN 'UNVERIFIED EVIDENCE; ' ELSE '' END ||
           CASE WHEN c.coi_required_option = 'yes' AND c.coi_expiry IS NULL
                THEN 'MISSING EXPIRY; ' ELSE '' END ||
           CASE WHEN c.coi_required_option = 'yes' AND date(c.coi_expiry) < date(s.as_of_date)
                THEN 'DATE EXPIRED; ' ELSE '' END,
           '; '
       ) AS evidence_exception,
       'VERIFY ACTUAL POLICY AND ENDORSEMENTS - COI IS NOT COVERAGE APPROVAL' AS required_action
FROM v_contract_options c
CROSS JOIN dataset_settings s
WHERE c.coi_required_option NOT IN ('yes','no')
   OR (c.coi_required_option = 'yes'
       AND (c.coi_evidence_option <> 'verified'
            OR c.coi_expiry IS NULL
            OR date(c.coi_expiry) < date(s.as_of_date)))
ORDER BY c.coi_expiry IS NOT NULL, c.coi_expiry, c.contract_id;

-- name: q04_overdue_acceptance_payment_milestones
SELECT -- Read as of the report date: a milestone completed after that date was still open on it, so it is
       -- listed and its later completion date is not shown. A contract signed after the report date counts as
       -- not yet signed; other stages come from the saved register. A milestone entry that reads as none of
       -- Acceptance, Payment, Invoice or Delivery is listed too, with a status that asks for its type.
       o.obligation_id, o.contract_id, c.counterparty,
       CASE WHEN c.stage_option = 'signed' AND (c.actual_signature IS NULL OR date(c.actual_signature) > date(s.as_of_date))
            THEN 'Not yet signed on the report date' ELSE c.stage END AS contract_stage,
       o.milestone, o.owner,
       o.planned_date,
       CASE WHEN date(o.actual_date) <= date(s.as_of_date) THEN o.actual_date END AS actual_date,
       CAST(julianday(s.as_of_date) - julianday(o.planned_date) AS INTEGER) AS days_past_due,
       o.acceptance_required, o.acceptance_evidence,
       o.invoiced_usd, o.paid_usd, o.reviewer_check,
       CASE WHEN o.milestone_option IN ('acceptance','payment')
            THEN 'DUE DATE PASSED - COMPLETION UNCONFIRMED'
            ELSE 'DUE DATE PASSED - CONFIRM MILESTONE TYPE' END AS status,
       o.source_locator
FROM v_obligation_options o
JOIN v_contract_options c ON c.contract_id = o.contract_id
CROSS JOIN dataset_settings s
WHERE o.milestone_option NOT IN ('invoice','delivery')
  AND date(o.planned_date) < date(s.as_of_date)
  AND (o.actual_date IS NULL OR date(o.actual_date) > date(s.as_of_date))
ORDER BY o.planned_date, o.obligation_id;

-- name: q05_nonrenewal_notice_review
SELECT -- A notice date on a contract with no signature recorded by the report date is a draft estimate: the
       -- stage and the signature date are shown, and signed contracts are listed first. A draft's gate and
       -- date status ask for the signature first; delivery prompts are kept for signed contracts. Only the
       -- signature is dated: a contract signed after the report date counts as not yet signed, and other
       -- stages come from the saved register. The data hold no effective dates, so signed is not read as in force.
       n.contract_id, n.counterparty, n.business_owner,
       CASE WHEN c.stage_option = 'signed' AND (c.actual_signature IS NULL OR date(c.actual_signature) > date(s.as_of_date))
            THEN 'Not yet signed on the report date' ELSE c.stage END AS contract_stage,
       CASE WHEN date(c.actual_signature) <= date(s.as_of_date) THEN c.actual_signature END AS actual_signature,
       CASE WHEN c.actual_signature IS NULL OR date(c.actual_signature) > date(s.as_of_date) THEN 'DRAFT ESTIMATE - NO SIGNATURE RECORDED BY REPORT DATE'
            ELSE 'SIGNED BY REPORT DATE' END AS notice_basis_status,
       n.renewal_date,
       n.notice_days, n.notice_basis, n.notice_method, n.notice_source_verified,
       n.calculated_notice_date, n.notice_gate,
       CASE
           WHEN n.calculated_notice_date IS NULL THEN 'MANUAL / SOURCE REVIEW'
           WHEN c.actual_signature IS NULL OR date(c.actual_signature) > date(s.as_of_date) THEN
               CASE WHEN date(n.calculated_notice_date) < date(s.as_of_date) THEN 'ESTIMATED DATE PASSED - CONFIRM SIGNATURE FIRST'
                    WHEN date(n.calculated_notice_date) = date(s.as_of_date) THEN 'ESTIMATED DATE IS TODAY - CONFIRM SIGNATURE FIRST'
                    ELSE 'ESTIMATED FUTURE DATE - CONFIRM SIGNATURE FIRST' END
           WHEN date(n.calculated_notice_date) < date(s.as_of_date) THEN 'DATE PASSED - REVIEW RIGHTS AND DELIVERY'
           WHEN date(n.calculated_notice_date) = date(s.as_of_date) THEN 'DUE TODAY - VERIFY DELIVERY REQUIREMENTS'
           ELSE 'FUTURE DATE - VERIFY SOURCE AND DELIVERY'
       END AS date_status,
       n.source_locator
FROM v_notice_review n
JOIN v_contract_options c ON c.contract_id = n.contract_id
CROSS JOIN dataset_settings s
WHERE n.renewal_date IS NOT NULL
   OR c.notice_basis_option <> 'calendar'
   OR n.notice_days IS NULL
   OR c.notice_source_verified_option <> 'yes'
ORDER BY (c.actual_signature IS NULL OR date(c.actual_signature) > date(s.as_of_date)), n.calculated_notice_date IS NULL,
         n.calculated_notice_date, n.contract_id;

-- name: q06_budget_invoice_exceptions
WITH balances AS (
    -- Recover each whole-cent amount before subtracting. NULL stays unknown. The invoice balance and
    -- the cost over budget are both differences in cents, so one cent shows as 0.01.
    SELECT o.*,
           CAST(round(o.invoiced_usd * 100) AS INTEGER)
         - CAST(round(o.paid_usd * 100) AS INTEGER) AS balance_cents,
           CAST(round(o.actual_cost_usd * 100) AS INTEGER)
         - CAST(round(o.budget_usd * 100) AS INTEGER) AS over_budget_cents
    FROM v_obligation_options o
),
exception_rows AS (
    SELECT o.*,
       CASE WHEN o.over_budget_cents % 100 = 0 THEN o.over_budget_cents / 100
            ELSE o.over_budget_cents / 100.0 END AS actual_over_budget_usd,
       CASE WHEN o.balance_cents % 100 = 0 THEN o.balance_cents / 100
            ELSE o.balance_cents / 100.0 END AS invoiced_less_paid_usd,
       CASE WHEN o.budget_usd IS NULL OR o.committed_usd IS NULL
                  OR o.actual_cost_usd IS NULL OR o.invoiced_usd IS NULL OR o.paid_usd IS NULL
            THEN 'NEEDS INPUT' ELSE 'EXCEPTION' END AS financial_status,
       trim(
           CASE WHEN o.budget_usd IS NULL OR o.committed_usd IS NULL
                      OR o.actual_cost_usd IS NULL OR o.invoiced_usd IS NULL OR o.paid_usd IS NULL
                THEN 'MISSING FINANCIAL INPUT; ' ELSE '' END ||
           CASE WHEN o.over_budget_cents > 0
                THEN 'ACTUAL COST ABOVE BUDGET; ' ELSE '' END ||
           CASE WHEN o.committed_usd > o.budget_usd
                THEN 'COMMITTED ABOVE BUDGET; ' ELSE '' END ||
           CASE WHEN o.invoiced_usd > o.committed_usd
                THEN 'INVOICE ABOVE COMMITMENT; ' ELSE '' END ||
           CASE WHEN o.balance_cents < 0
                THEN 'PAYMENT ABOVE INVOICE; ' ELSE '' END ||
           CASE WHEN o.invoiced_usd > 0
                     AND length(trim(ifnull(o.invoice_number, ''),
                                     (SELECT characters FROM v_review_whitespace))) = 0
                THEN 'MISSING INVOICE NUMBER; ' ELSE '' END ||
           -- An entry in acceptance_required that reads as neither Yes nor No is not read as No.
           CASE WHEN o.acceptance_required_option NOT IN ('yes','no')
                     AND (o.invoiced_usd > 0 OR o.paid_usd > 0)
                THEN 'CONFIRM WHETHER ACCEPTANCE IS REQUIRED; ' ELSE '' END ||
           CASE WHEN o.acceptance_required_option = 'yes'
                     AND o.acceptance_evidence_option <> 'verified'
                     AND (o.invoiced_usd > 0 OR o.paid_usd > 0)
                THEN 'ACCEPTANCE EVIDENCE NOT VERIFIED; ' ELSE '' END,
           '; '
       ) AS exception_reasons
    FROM balances o
)
SELECT -- The amounts paid come from the saved register, which has no dated payment entries. They do not
       -- show how much had been paid by the report date.
       e.obligation_id, e.contract_id, c.counterparty, e.milestone, e.owner,
       e.budget_usd, e.committed_usd, e.actual_cost_usd,
       e.invoice_number, e.invoiced_usd, e.paid_usd,
       e.actual_over_budget_usd, e.invoiced_less_paid_usd,
       e.acceptance_required, e.acceptance_evidence,
       e.financial_status, e.exception_reasons, e.reviewer_check,
       'REVIEW EXCEPTION - NOT PAYMENT APPROVAL' AS decision_limit,
       e.source_locator
FROM exception_rows e
JOIN contracts c ON c.contract_id = e.contract_id
WHERE e.exception_reasons <> ''
ORDER BY e.financial_status = 'NEEDS INPUT' DESC, e.contract_id, e.obligation_id;
