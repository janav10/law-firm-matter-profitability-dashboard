-- 03_analysis_queries.sql
-- Business questions a law firm pricing / LPM team asks every month.
-- Each query starts with "-- name: <name>"; src/run_analysis.py runs them all
-- and saves each result to outputs/<name>.csv.

-- name: firm_kpis
-- Headline numbers for the dashboard cards.
SELECT
    COUNT(*)                                         AS matters,
    SUM(hours)                                       AS hours,
    SUM(worked_value)                                AS worked_value,
    SUM(billed_value)                                AS billed_value,
    SUM(collected_amount)                            AS collected,
    SUM(write_down_value)                            AS write_downs,
    SUM(accounts_receivable)                         AS accounts_receivable,
    SUM(unbilled_wip)                                AS unbilled_wip,
    SUM(billed_value) / SUM(worked_value)            AS billing_realization,
    SUM(collected_amount) / SUM(worked_value)        AS overall_realization
FROM v_matter_metrics;

-- name: realization_by_practice_group
SELECT
    practice_group,
    COUNT(*)                                              AS matters,
    ROUND(SUM(hours))                                     AS hours,
    ROUND(SUM(worked_value))                              AS worked_value,
    ROUND(SUM(billed_value))                              AS billed_value,
    ROUND(SUM(billed_value) / SUM(worked_value), 3)       AS billing_realization,
    ROUND(SUM(write_down_value))                          AS write_downs
FROM v_matter_metrics
GROUP BY practice_group
ORDER BY billing_realization;

-- name: fee_arrangement_performance
-- Do alternative fee arrangements (AFAs) earn less per hour than hourly work?
SELECT
    fee_arrangement,
    COUNT(*)                                              AS matters,
    ROUND(SUM(billed_value) / SUM(worked_value), 3)       AS billing_realization,
    ROUND(SUM(billed_value) / SUM(hours), 0)              AS effective_rate,
    ROUND(SUM(worked_value) / SUM(hours), 0)              AS standard_rate,
    ROUND(AVG(CASE WHEN status = 'Closed' THEN budget_consumed END), 3) AS avg_budget_consumed_closed,
    ROUND(SUM(CASE WHEN status = 'Closed' THEN collected_amount - cost_value END)
          / NULLIF(SUM(CASE WHEN status = 'Closed' THEN collected_amount END), 0), 3) AS margin_closed
FROM v_matter_metrics
GROUP BY fee_arrangement
ORDER BY billing_realization DESC;

-- name: budget_vs_actual_closed
-- How often do closed matters finish over budget, and what does it cost?
SELECT
    fee_arrangement,
    COUNT(*)                                                       AS closed_matters,
    ROUND(AVG(CASE WHEN budget_consumed > 1.0 THEN 1 ELSE 0 END), 3) AS share_over_budget,
    ROUND(AVG(CASE WHEN budget_consumed > 1.0 THEN billing_realization END), 3) AS realization_over_budget,
    ROUND(AVG(CASE WHEN budget_consumed <= 1.0 THEN billing_realization END), 3) AS realization_within_budget
FROM v_matter_metrics
WHERE status = 'Closed'
GROUP BY fee_arrangement
ORDER BY share_over_budget DESC;

-- name: at_risk_open_matters
-- Open matters that have used 80%+ of their hours budget, or are already
-- realizing below 80%. These are the matters a pricing team flags to partners.
SELECT
    matter_id,
    matter_name,
    client_name,
    practice_group,
    fee_arrangement,
    responsible_partner,
    budget_hours,
    ROUND(hours, 1)                    AS hours_to_date,
    ROUND(budget_consumed, 3)          AS budget_consumed,
    ROUND(billing_realization, 3)      AS billing_realization,
    ROUND(worked_value - billed_value) AS value_at_risk,
    CASE
        WHEN budget_consumed >= 1.0 THEN 'Over budget'
        WHEN budget_consumed >= 0.8 THEN 'Approaching budget'
        ELSE 'Low realization'
    END                                AS risk_flag
FROM v_matter_metrics
WHERE status = 'Open'
  AND (budget_consumed >= 0.8 OR billing_realization < 0.8)
ORDER BY value_at_risk DESC;

-- name: partner_scorecard
-- Responsible-partner view: book of business, realization and write-offs.
SELECT
    responsible_partner,
    practice_group,
    COUNT(*)                                         AS matters,
    ROUND(SUM(billed_value))                         AS billed_value,
    ROUND(SUM(collected_amount))                     AS collected,
    ROUND(SUM(billed_value) / SUM(worked_value), 3)  AS billing_realization,
    ROUND(SUM(write_down_value))                     AS write_downs
FROM v_matter_metrics
GROUP BY responsible_partner, practice_group
ORDER BY collected DESC;

-- name: top_clients
SELECT
    client_name,
    industry,
    COUNT(*)                                         AS matters,
    ROUND(SUM(collected_amount))                     AS collected,
    ROUND(SUM(billed_value) / SUM(worked_value), 3)  AS billing_realization,
    ROUND(SUM(accounts_receivable))                  AS accounts_receivable
FROM v_matter_metrics
GROUP BY client_name, industry
ORDER BY collected DESC
LIMIT 25;

-- name: realization_by_title
-- Which levels of the leverage pyramid get written down the most?
SELECT
    tk.title,
    ROUND(SUM(te.hours))                                   AS hours,
    ROUND(SUM(te.hours) / (SELECT SUM(hours) FROM fact_time_entry), 3) AS share_of_hours,
    ROUND(SUM(te.billed_value) / SUM(te.worked_value), 3)  AS billing_realization,
    ROUND(SUM(te.write_down_value))                        AS write_downs
FROM fact_time_entry te
JOIN dim_timekeeper tk ON tk.timekeeper_id = te.timekeeper_id
GROUP BY tk.title
ORDER BY billing_realization;

-- name: monthly_trend
SELECT
    date_trunc('month', work_date)::DATE           AS month,
    ROUND(SUM(hours))                              AS hours,
    ROUND(SUM(worked_value))                       AS worked_value,
    ROUND(SUM(billed_value))                       AS billed_value,
    ROUND(SUM(billed_value) / SUM(worked_value), 3) AS billing_realization
FROM fact_time_entry
GROUP BY 1
ORDER BY 1;

-- name: ar_aging
-- Outstanding invoices bucketed by age as of the data cut-off (2026-10-31).
SELECT
    CASE
        WHEN DATE '2026-10-31' - invoice_date <= 30  THEN '0-30 days'
        WHEN DATE '2026-10-31' - invoice_date <= 60  THEN '31-60 days'
        WHEN DATE '2026-10-31' - invoice_date <= 90  THEN '61-90 days'
        ELSE '90+ days'
    END                         AS aging_bucket,
    COUNT(*)                    AS invoices,
    ROUND(SUM(billed_amount))   AS outstanding
FROM fact_invoice
WHERE status = 'Outstanding'
GROUP BY 1
ORDER BY 1;
