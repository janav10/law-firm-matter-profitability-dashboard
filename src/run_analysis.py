"""
Build the DuckDB star schema, run every analysis query and render preview charts.

    python src/run_analysis.py

Outputs:
    outputs/law_firm.duckdb   the modeled database
    outputs/<query>.csv       one file per query in sql/03_analysis_queries.sql
    docs/images/*.png         chart previews used in the README
"""
from __future__ import annotations

import re
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mtick  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"
DATA_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "outputs"
IMG_DIR = ROOT / "docs" / "images"

NAVY, TEAL, GREY, RED = "#1F3A5F", "#2A9D8F", "#8D99AE", "#C8553D"


def build_database(con: duckdb.DuckDBPyConnection) -> None:
    load_sql = (SQL_DIR / "01_load_tables.sql").read_text().replace("{data_dir}", DATA_DIR.as_posix())
    con.execute(load_sql)
    con.execute((SQL_DIR / "02_matter_metrics.sql").read_text())


def parse_named_queries(text: str) -> dict[str, str]:
    parts = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip().rstrip(";") for i in range(1, len(parts), 2)}


def run_queries(con) -> dict:
    queries = parse_named_queries((SQL_DIR / "03_analysis_queries.sql").read_text())
    results = {}
    for name, sql in queries.items():
        df = con.execute(sql).df()
        df.to_csv(OUT_DIR / f"{name}.csv", index=False)
        results[name] = df
    return results


def _style(ax, title):
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color="#222")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors="#444")


def render_charts(r: dict) -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)

    df = r["realization_by_practice_group"].sort_values("billing_realization")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.barh(df.practice_group, df.billing_realization, color=NAVY)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_xlim(0.75, 1.0)
    for y, v in enumerate(df.billing_realization):
        ax.text(v + 0.002, y, f"{v:.1%}", va="center", fontsize=9)
    _style(ax, "Billing realization by practice group")
    fig.tight_layout(); fig.savefig(IMG_DIR / "realization_by_practice_group.png", dpi=150); plt.close(fig)

    df = r["fee_arrangement_performance"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = range(len(df))
    ax.bar([i - 0.2 for i in x], df.standard_rate, 0.4, label="Standard rate", color=GREY)
    ax.bar([i + 0.2 for i in x], df.effective_rate, 0.4, label="Effective billed rate", color=TEAL)
    ax.set_xticks(list(x), df.fee_arrangement)
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.set_ylim(0, 1000)
    ax.legend(frameon=False, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.0))
    _style(ax, "Standard vs. effective hourly rate by fee arrangement")
    fig.tight_layout(); fig.savefig(IMG_DIR / "fee_arrangement_rates.png", dpi=150); plt.close(fig)

    df = r["monthly_trend"]
    df = df[df.month < df.month.max()]  # drop the partial as-of month
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(df.month, df.worked_value / 1e6, color=GREY, label="Worked value")
    ax.plot(df.month, df.billed_value / 1e6, color=NAVY, label="Billed value")
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.1f}M"))
    ax.legend(frameon=False)
    _style(ax, "Monthly worked vs. billed value")
    fig.tight_layout(); fig.savefig(IMG_DIR / "monthly_trend.png", dpi=150); plt.close(fig)

    df = r["ar_aging"]
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.bar(df.aging_bucket, df.outstanding / 1e6, color=[TEAL, NAVY, GREY, RED][: len(df)])
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.1f}M"))
    _style(ax, "Accounts receivable aging")
    fig.tight_layout(); fig.savefig(IMG_DIR / "ar_aging.png", dpi=150); plt.close(fig)


def main() -> dict:
    OUT_DIR.mkdir(exist_ok=True)
    con = duckdb.connect(str(OUT_DIR / "law_firm.duckdb"))
    build_database(con)
    results = run_queries(con)
    render_charts(results)
    con.close()

    k = results["firm_kpis"].iloc[0]
    print(f"Matters: {k.matters:,.0f} | Hours: {k.hours:,.0f}")
    print(f"Worked ${k.worked_value/1e6:,.1f}M | Billed ${k.billed_value/1e6:,.1f}M | Collected ${k.collected/1e6:,.1f}M")
    print(f"Billing realization {k.billing_realization:.1%} | Overall realization {k.overall_realization:.1%}")
    print(f"At-risk open matters: {len(results['at_risk_open_matters'])}")
    return results


if __name__ == "__main__":
    main()
