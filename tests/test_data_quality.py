"""Data quality and KPI sanity tests. Run with: pytest -q"""
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import generate_data  # noqa: E402
import run_analysis  # noqa: E402


@pytest.fixture(scope="session")
def tables(tmp_path_factory):
    out = tmp_path_factory.mktemp("raw")
    return generate_data.main(seed=42, out_dir=out), out


def test_row_counts(tables):
    t, _ = tables
    assert len(t["dim_timekeeper"]) == 120
    assert len(t["dim_client"]) == 300
    assert len(t["dim_matter"]) >= 5000
    assert len(t["fact_time_entry"]) >= 200_000


def test_primary_keys_unique(tables):
    t, _ = tables
    assert t["dim_matter"].matter_id.is_unique
    assert t["dim_client"].client_id.is_unique
    assert t["dim_timekeeper"].timekeeper_id.is_unique
    assert t["fact_time_entry"].entry_id.is_unique
    assert t["fact_invoice"].invoice_id.is_unique


def test_foreign_keys_resolve(tables):
    t, _ = tables
    te, m = t["fact_time_entry"], t["dim_matter"]
    assert te.matter_id.isin(m.matter_id).all()
    assert te.timekeeper_id.isin(t["dim_timekeeper"].timekeeper_id).all()
    assert m.client_id.isin(t["dim_client"].client_id).all()
    assert t["fact_invoice"].matter_id.isin(m.matter_id).all()


def test_values_are_consistent(tables):
    t, _ = tables
    te = t["fact_time_entry"]
    assert (te.hours > 0).all()
    assert (te.billed_value >= 0).all()
    # Fixed fees finished under budget and blended rates on junior staff can bill
    # above standard rates, but never by an unrealistic multiple.
    assert (te.billed_value <= te.worked_value * 3.0).all()
    assert ((te.worked_value - te.billed_value - te.write_down_value).abs() < 0.05).all()


def test_invoices_match_billed_time(tables):
    t, _ = tables
    te, inv = t["fact_time_entry"], t["fact_invoice"]
    invoiced_time = te.dropna(subset=["invoice_id"]).billed_value.sum()
    assert abs(invoiced_time - inv.billed_amount.sum()) / invoiced_time < 1e-4
    assert (inv.collected_amount <= inv.billed_amount + 0.01).all()


def test_work_dates_within_matter_life(tables):
    t, _ = tables
    df = t["fact_time_entry"].merge(t["dim_matter"], on="matter_id")
    assert (pd.to_datetime(df.work_date) >= pd.to_datetime(df.open_date)).all()


def test_sql_kpis_in_realistic_range(tables, monkeypatch, tmp_path):
    _, raw_dir = tables
    monkeypatch.setattr(run_analysis, "DATA_DIR", raw_dir)
    con = duckdb.connect()
    run_analysis.build_database(con)
    queries = run_analysis.parse_named_queries((run_analysis.SQL_DIR / "03_analysis_queries.sql").read_text())
    k = con.execute(queries["firm_kpis"]).df().iloc[0]
    assert 0.80 < k.billing_realization < 0.95      # typical big-law billing realization
    assert 0.70 < k.overall_realization < k.billing_realization
    for name, sql in queries.items():
        assert len(con.execute(sql).df()) > 0, f"query {name} returned no rows"
