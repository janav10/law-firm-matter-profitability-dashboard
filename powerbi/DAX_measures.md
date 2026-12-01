# DAX Measures

Create a blank table called **_Measures** in Power BI (Home → Enter data → name it `_Measures`) and add each measure below to it. Set the format shown next to each one.

## Core values

```DAX
Hours = SUM ( fact_time_entry[hours] )                                    -- #,0

Worked Value = SUM ( fact_time_entry[worked_value] )                      -- $#,0

Billed Value = SUM ( fact_time_entry[billed_value] )                      -- $#,0

Write-Downs = SUM ( fact_time_entry[write_down_value] )                   -- $#,0

Timekeeper Cost = SUM ( fact_time_entry[cost_value] )                     -- $#,0

Collected = SUM ( fact_invoice[collected_amount] )                        -- $#,0

Accounts Receivable =
CALCULATE ( SUM ( fact_invoice[billed_amount] ), fact_invoice[status] = "Outstanding" )   -- $#,0

Unbilled WIP =
CALCULATE ( [Billed Value], ISBLANK ( fact_time_entry[invoice_id] ) )     -- $#,0
```

## Realization and rates

```DAX
Billing Realization % = DIVIDE ( [Billed Value], [Worked Value] )          -- 0.0%

Collection Realization % =
DIVIDE (
    [Collected],
    CALCULATE ( SUM ( fact_invoice[billed_amount] ), fact_invoice[status] = "Paid" )
)                                                                          -- 0.0%

Overall Realization % = DIVIDE ( [Collected], [Worked Value] )             -- 0.0%

Standard Rate = DIVIDE ( [Worked Value], [Hours] )                         -- $#,0

Effective Rate = DIVIDE ( [Billed Value], [Hours] )                        -- $#,0

Rate Leakage = [Standard Rate] - [Effective Rate]                          -- $#,0
```

## Profitability

```DAX
Matter Margin % = DIVIDE ( [Collected] - [Timekeeper Cost], [Collected] )  -- 0.0%

Write-Down % = DIVIDE ( [Write-Downs], [Worked Value] )                    -- 0.0%
```

## Budget vs. actual

```DAX
Budget Hours = SUM ( dim_matter[budget_hours] )                            -- #,0

Budget Consumed % = DIVIDE ( [Hours], [Budget Hours] )                     -- 0.0%

Matters Over Budget =
COUNTROWS (
    FILTER (
        VALUES ( dim_matter[matter_id] ),
        DIVIDE ( [Hours], [Budget Hours] ) > 1
    )
)                                                                          -- #,0

At-Risk Open Matters =
COUNTROWS (
    FILTER (
        CALCULATETABLE ( VALUES ( dim_matter[matter_id] ), dim_matter[status] = "Open" ),
        DIVIDE ( [Hours], [Budget Hours] ) >= 0.8
            || [Billing Realization %] < 0.8
    )
)                                                                          -- #,0

Risk Flag =
VAR consumed = [Budget Consumed %]
RETURN
    SWITCH (
        TRUE (),
        consumed >= 1, "Over budget",
        consumed >= 0.8, "Approaching budget",
        [Billing Realization %] < 0.8, "Low realization",
        "On track"
    )
```

## Time intelligence

These need `dim_date` marked as the date table (Table tools → Mark as date table → `date`).

```DAX
Billed Value YTD = TOTALYTD ( [Billed Value], dim_date[date] )             -- $#,0

Billed Value PY = CALCULATE ( [Billed Value], SAMEPERIODLASTYEAR ( dim_date[date] ) )   -- $#,0

Billed Value YoY % = DIVIDE ( [Billed Value] - [Billed Value PY], [Billed Value PY] )   -- 0.0%

Realization 3M Rolling =
CALCULATE (
    [Billing Realization %],
    DATESINPERIOD ( dim_date[date], MAX ( dim_date[date] ), -3, MONTH )
)                                                                          -- 0.0%
```

## Check your numbers

After building, the KPI cards for the whole firm (no filters) should show:

| Measure | Expected |
|---|---|
| Hours | 370,501 |
| Worked Value | $314.2M |
| Billed Value | $278.4M |
| Collected | $246.6M |
| Billing Realization % | 88.6% |
| Overall Realization % | 78.5% |
| Accounts Receivable | $11.0M |

These match `outputs/firm_kpis.csv` from the SQL pipeline.
