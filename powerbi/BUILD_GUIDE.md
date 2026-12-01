# Power BI Build Guide

Step-by-step instructions to build the dashboard in **Power BI Desktop** (free, Windows). Plan on about an hour. When you're done, save the file as `powerbi/Law_Firm_Matter_Profitability.pbix` and add screenshots of each page to `docs/images/`.

---

## 1. Load the data

1. Open Power BI Desktop → **Get data → Text/CSV**.
2. Load these five files from `data/raw/`:
   `dim_timekeeper.csv`, `dim_client.csv`, `dim_matter.csv`, `fact_time_entry.csv`, `fact_invoice.csv`
3. In **Transform data** (Power Query), check the column types:
   - `work_date`, `open_date`, `close_date`, `invoice_date`, `paid_date` → **Date**
   - `hours`, `worked_value`, `billed_value`, `write_down_value`, `cost_value`, `billed_amount`, `collected_amount`, `budget_hours`, `budget_amount` → **Decimal number**
   - `timekeeper_id`, `responsible_partner_id` → **Whole number**
4. Create the date table: **Modeling → New table**, then paste:

```DAX
dim_date =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2023, 1, 1 ), DATE ( 2026, 12, 31 ) ),
    "Year", YEAR ( [Date] ),
    "Quarter", "Q" & QUARTER ( [Date] ),
    "Month", FORMAT ( [Date], "MMM yyyy" ),
    "Month Number", YEAR ( [Date] ) * 100 + MONTH ( [Date] )
)
```

   Select `dim_date` → **Table tools → Mark as date table** → choose `Date`. Sort `Month` by `Month Number`.

## 2. Build the star schema (Model view)

Create these relationships (all **many-to-one, single direction**):

| From (many) | To (one) |
|---|---|
| `fact_time_entry[matter_id]` | `dim_matter[matter_id]` |
| `fact_time_entry[timekeeper_id]` | `dim_timekeeper[timekeeper_id]` |
| `fact_time_entry[work_date]` | `dim_date[Date]` |
| `fact_invoice[matter_id]` | `dim_matter[matter_id]` |
| `dim_matter[client_id]` | `dim_client[client_id]` |

Leave `fact_invoice[client_id]` and `dim_matter[responsible_partner_id]` **unrelated** to avoid ambiguous filter paths. To show the responsible partner's name, add a calculated column on `dim_matter`:

```DAX
Responsible Partner =
LOOKUPVALUE ( dim_timekeeper[timekeeper_name], dim_timekeeper[timekeeper_id], dim_matter[responsible_partner_id] )
```

Hide all ID columns and raw value columns from report view (right-click → Hide in report view), so users only see measures and names.

## 3. Add the measures

Create a `_Measures` table and add every measure from [`DAX_measures.md`](DAX_measures.md).

## 4. Build the report pages

Use one consistent theme: **View → Themes → Browse for themes →** `powerbi/theme.json`.

### Page 1: Firm Overview
- **KPI cards (top row):** Billed Value, Collected, Billing Realization %, Overall Realization %, Accounts Receivable, Unbilled WIP
- **Line chart:** `dim_date[Month]` on the axis, Worked Value and Billed Value as values
- **Bar chart:** Billing Realization % by `dim_matter[practice_group]`, sorted ascending
- **Slicers:** Year, Practice Group, Office (`dim_timekeeper[office]`)

### Page 2: Pricing & Fee Arrangements
- **Clustered column chart:** Standard Rate and Effective Rate by `dim_matter[fee_arrangement]`
- **Table:** fee_arrangement | matter count | Billing Realization % | Matter Margin % | Budget Consumed %
- **Card:** Rate Leakage
- Add conditional formatting: Billing Realization % below 85% in red

### Page 3: Matter Budget Tracker (the LPM page)
- **Filter the page** to `dim_matter[status] = Open`
- **Card:** At-Risk Open Matters
- **Table:** matter_name | client_name | Responsible Partner | Budget Hours | Hours | Budget Consumed % | Billing Realization % | Risk Flag
  - Data bars on Budget Consumed %
  - Background color on Risk Flag (red = Over budget, amber = Approaching budget)
- **Scatter chart:** Budget Consumed % (X) vs. Billing Realization % (Y), one dot per matter, sized by Worked Value

### Page 4: Partner & Client Scorecard
- **Matrix:** Responsible Partner (rows) → Collected, Billing Realization %, Write-Downs
- **Bar chart:** top 10 clients by Collected (use a Top N visual filter)
- **Bar chart:** Billing Realization % by `dim_timekeeper[title]`

### Page 5: Collections
- **Column chart:** Accounts Receivable by aging bucket. Add this calculated column to `fact_invoice` first:

```DAX
Aging Bucket =
VAR age = DATE ( 2026, 10, 31 ) - fact_invoice[invoice_date]
RETURN
    IF ( fact_invoice[status] = "Paid", "Paid",
        SWITCH ( TRUE (), age <= 30, "0-30 days", age <= 60, "31-60 days", age <= 90, "61-90 days", "90+ days" ) )
```

- **Table:** top clients by Accounts Receivable

## 5. Finish

1. Check the totals match the table at the bottom of `DAX_measures.md`.
2. Save as `powerbi/Law_Firm_Matter_Profitability.pbix`.
3. Screenshot each page (Windows: `Win + Shift + S`) and save them to `docs/images/` as `page1_overview.png`, `page2_pricing.png`, `page3_budget_tracker.png`, `page4_scorecard.png`, `page5_collections.png`.
4. Upload the `.pbix` and screenshots to the GitHub repo, then add the screenshots to the README under **Dashboard**.
