-- 01_load_tables.sql
-- Loads the raw CSVs into a star schema (DuckDB dialect; standard SQL otherwise).
-- {data_dir} is replaced by src/run_analysis.py with the path to data/raw.

CREATE OR REPLACE TABLE dim_timekeeper AS
SELECT * FROM read_csv_auto('{data_dir}/dim_timekeeper.csv');

CREATE OR REPLACE TABLE dim_client AS
SELECT * FROM read_csv_auto('{data_dir}/dim_client.csv');

CREATE OR REPLACE TABLE dim_matter AS
SELECT * FROM read_csv_auto('{data_dir}/dim_matter.csv');

CREATE OR REPLACE TABLE fact_time_entry AS
SELECT * FROM read_csv_auto('{data_dir}/fact_time_entry.csv');

CREATE OR REPLACE TABLE fact_invoice AS
SELECT * FROM read_csv_auto('{data_dir}/fact_invoice.csv');

-- Calendar dimension covering the full data range (used for time intelligence in Power BI).
CREATE OR REPLACE TABLE dim_date AS
SELECT
    d::DATE                         AS date,
    year(d)                         AS year,
    quarter(d)                      AS quarter,
    'Q' || quarter(d) || ' ' || year(d) AS year_quarter,
    month(d)                        AS month_number,
    strftime(d, '%b %Y')            AS month_label,
    date_trunc('month', d)::DATE    AS month_start
FROM range(DATE '2023-01-01', DATE '2027-12-31', INTERVAL 1 DAY) t(d);
