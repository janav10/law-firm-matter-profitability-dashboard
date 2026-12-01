-- 02_matter_metrics.sql
-- One row per matter with the core law firm financial KPIs.
--
-- Definitions (standard law firm finance terms):
--   Worked value         hours x timekeeper standard rate
--   Billed value         amount actually invoiced after discounts, AFAs and write-downs
--   Billing realization  billed value / worked value
--   Collection realization  collected / billed (paid invoices only)
--   Overall realization  collected / worked value
--   Matter margin        (collected - timekeeper cost) / collected
--   Budget consumed      hours to date / budgeted hours

CREATE OR REPLACE VIEW v_matter_metrics AS
WITH time_by_matter AS (
    SELECT
        matter_id,
        SUM(hours)            AS hours,
        SUM(worked_value)     AS worked_value,
        SUM(billed_value)     AS billed_value,
        SUM(write_down_value) AS write_down_value,
        SUM(cost_value)       AS cost_value,
        SUM(CASE WHEN invoice_id IS NULL THEN billed_value ELSE 0 END) AS unbilled_wip
    FROM fact_time_entry
    GROUP BY matter_id
),
invoices_by_matter AS (
    SELECT
        matter_id,
        SUM(billed_amount)                                                AS invoiced_amount,
        SUM(collected_amount)                                             AS collected_amount,
        SUM(CASE WHEN status = 'Paid' THEN billed_amount ELSE 0 END)      AS paid_invoice_billed,
        SUM(CASE WHEN status = 'Outstanding' THEN billed_amount ELSE 0 END) AS accounts_receivable
    FROM fact_invoice
    GROUP BY matter_id
)
SELECT
    m.matter_id,
    m.matter_name,
    m.client_id,
    c.client_name,
    c.industry,
    m.practice_group,
    m.fee_arrangement,
    m.status,
    m.open_date,
    m.close_date,
    p.timekeeper_name                                   AS responsible_partner,
    m.budget_hours,
    m.budget_amount,
    t.hours,
    t.worked_value,
    t.billed_value,
    t.write_down_value,
    t.cost_value,
    t.unbilled_wip,
    COALESCE(i.collected_amount, 0)                     AS collected_amount,
    COALESCE(i.accounts_receivable, 0)                  AS accounts_receivable,
    t.billed_value / NULLIF(t.worked_value, 0)          AS billing_realization,
    i.collected_amount / NULLIF(i.paid_invoice_billed, 0) AS collection_realization,
    i.collected_amount / NULLIF(t.worked_value, 0)      AS overall_realization,
    (i.collected_amount - t.cost_value) / NULLIF(i.collected_amount, 0) AS matter_margin,
    t.hours / NULLIF(m.budget_hours, 0)                 AS budget_consumed,
    t.billed_value / NULLIF(t.hours, 0)                 AS effective_rate
FROM dim_matter m
JOIN dim_client c        ON c.client_id = m.client_id
JOIN dim_timekeeper p    ON p.timekeeper_id = m.responsible_partner_id
LEFT JOIN time_by_matter t     ON t.matter_id = m.matter_id
LEFT JOIN invoices_by_matter i ON i.matter_id = m.matter_id;
