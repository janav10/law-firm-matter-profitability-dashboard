"""
Generate a realistic, fully synthetic law firm dataset.

Tables produced (CSV, in data/raw/):
    dim_timekeeper   ~120 lawyers and paralegals with standard and cost rates
    dim_client       ~300 fictional clients
    dim_matter       ~5,200 matters with budgets and fee arrangements
    fact_time_entry  ~200,000+ time entries (hours, worked / billed value)
    fact_invoice     monthly invoices per matter with collections

All names are fictional. The data is synthetic and safe to publish.

Usage:
    python src/generate_data.py            # writes to data/raw
    python src/generate_data.py --seed 7   # different random draw
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

AS_OF_DATE = pd.Timestamp("2026-10-31")
START_DATE = pd.Timestamp("2023-01-01")      # first day of time data in the dataset
FIRST_OPEN_DATE = pd.Timestamp("2022-01-01")  # matters opened in 2022 carry over into the data

PRACTICE_GROUPS = {
    # name: (share of matters, median budget hours, rate premium)
    "Litigation": (0.22, 60, 1.00),
    "Mergers & Acquisitions": (0.12, 80, 1.10),
    "Private Equity": (0.09, 70, 1.12),
    "Intellectual Property": (0.11, 45, 1.02),
    "Real Estate": (0.08, 35, 0.92),
    "Tax": (0.06, 30, 1.05),
    "Labor & Employment": (0.09, 30, 0.90),
    "Finance": (0.09, 55, 1.05),
    "Life Sciences": (0.07, 50, 1.08),
    "Bankruptcy & Restructuring": (0.07, 65, 1.00),
}

OFFICES = ["Boston", "New York", "San Francisco", "Chicago", "Washington, DC"]

# title: (count, base standard rate, cost rate as % of standard rate, share of hours)
TITLES = {
    "Partner": (30, 1250, 0.38),
    "Counsel": (10, 1050, 0.45),
    "Senior Associate": (25, 900, 0.48),
    "Associate": (35, 700, 0.52),
    "Paralegal": (20, 380, 0.55),
}

FEE_ARRANGEMENTS = {
    "Hourly": 0.45,
    "Discounted Hourly": 0.25,
    "Fixed Fee": 0.12,
    "Capped Fee": 0.10,
    "Blended Rate": 0.08,
}

# How often billing partners write down entries, by practice. Commoditized
# practices (real estate, employment) face more client pushback on bills.
WRITE_DOWN_PROBABILITY = {
    "Litigation": 0.08, "Mergers & Acquisitions": 0.04, "Private Equity": 0.03,
    "Intellectual Property": 0.06, "Real Estate": 0.11, "Tax": 0.05,
    "Labor & Employment": 0.12, "Finance": 0.06, "Life Sciences": 0.05,
    "Bankruptcy & Restructuring": 0.07,
}

# Practices where clients push for alternative fee arrangements (AFAs) more often.
AFA_HEAVY = {"Real Estate", "Labor & Employment", "Intellectual Property"}

INDUSTRIES = [
    "Technology", "Healthcare", "Financial Services", "Life Sciences", "Real Estate",
    "Manufacturing", "Energy", "Retail & Consumer", "Media", "Private Equity Fund",
]

NAME_INDUSTRY = {
    "Holdings": "Financial Services", "Therapeutics": "Life Sciences", "Capital": "Financial Services",
    "Systems": "Technology", "Partners": "Private Equity Fund", "Industries": "Manufacturing",
    "Labs": "Technology", "Group": "Retail & Consumer", "Energy": "Energy", "Realty": "Real Estate",
    "Biosciences": "Life Sciences", "Media": "Media", "Logistics": "Manufacturing",
    "Foods": "Retail & Consumer", "Analytics": "Technology",
}

TASKS = {
    "Litigation": ["Discovery", "Motion Drafting", "Deposition", "Court Appearance", "Legal Research", "Client Communication"],
    "default": ["Due Diligence", "Drafting", "Negotiation", "Document Review", "Legal Research", "Client Communication"],
}

FIRST = ["Avery", "Jordan", "Morgan", "Riley", "Casey", "Taylor", "Quinn", "Reese", "Parker", "Rowan",
         "Elliot", "Harper", "Sasha", "Devon", "Blake", "Cameron", "Drew", "Emerson", "Finley", "Hayden"]
LAST = ["Whitaker", "Lindqvist", "Okafor", "Brennan", "Castellano", "Nakamura", "Delacroix", "Hargrove",
        "Pemberton", "Valdez", "Ashworth", "Kowalski", "Ramanathan", "Sorensen", "Takahashi", "Mbeki",
        "Fairbanks", "Gallagher", "Iverson", "Montague"]
CLIENT_A = ["Apex", "Bluewater", "Cedar", "Northwind", "Summit", "Ironclad", "Harborview", "Granite",
            "Silverline", "Evergreen", "Lumen", "Keystone", "Meridian", "Pinnacle", "Redwood"]
CLIENT_B = ["Holdings", "Therapeutics", "Capital", "Systems", "Partners", "Industries", "Labs",
            "Group", "Energy", "Realty", "Biosciences", "Media", "Logistics", "Foods", "Analytics"]


def make_timekeepers(rng: np.random.Generator) -> pd.DataFrame:
    rows, tk_id = [], 1001
    groups = list(PRACTICE_GROUPS)
    for title, (count, base_rate, cost_pct) in TITLES.items():
        for i in range(count):
            pg = groups[i % len(groups)]
            premium = PRACTICE_GROUPS[pg][2]
            rate = round(base_rate * premium * rng.uniform(0.9, 1.12) / 5) * 5
            rows.append({
                "timekeeper_id": tk_id,
                "timekeeper_name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                "title": title,
                "practice_group": pg,
                "office": rng.choice(OFFICES, p=[0.35, 0.25, 0.15, 0.13, 0.12]),
                "standard_rate": rate,
                "cost_rate": round(rate * cost_pct * rng.uniform(0.93, 1.07), 2),
                "annual_target_hours": {"Partner": 1800, "Counsel": 1800, "Paralegal": 1700}.get(title, 1950),
            })
            tk_id += 1
    return pd.DataFrame(rows)


def make_clients(rng: np.random.Generator, timekeepers: pd.DataFrame, n: int = 300) -> pd.DataFrame:
    partners = timekeepers.loc[timekeepers.title == "Partner", "timekeeper_id"].to_numpy()
    names = set()
    while len(names) < n:
        suffix = rng.choice(["", " Inc.", " LLC", " Corp."])
        names.add(f"{rng.choice(CLIENT_A)} {rng.choice(CLIENT_B)}{suffix}".strip())
    names = sorted(names)
    # A minority of clients negotiate hard or pay slowly.
    df = pd.DataFrame({
        "client_id": [f"C{1000 + i}" for i in range(n)],
        "client_name": names,
        "industry": rng.choice(INDUSTRIES, n),
        "relationship_partner_id": rng.choice(partners, n),
        "client_tier": rng.choice(["Strategic", "Core", "Emerging"], n, p=[0.15, 0.50, 0.35]),
        "collection_rate": np.clip(rng.normal(0.95, 0.035, n), 0.80, 1.0).round(3),
        "avg_days_to_pay": np.clip(rng.normal(55, 18, n), 20, 140).round().astype(int),
    })
    # Industry follows the company name (e.g. "Therapeutics" -> Life Sciences).
    df["industry"] = df.client_name.str.split().str[1].map(NAME_INDUSTRY)
    return df


def make_matters(rng, clients, timekeepers, n=5950) -> pd.DataFrame:
    groups = list(PRACTICE_GROUPS)
    shares = np.array([PRACTICE_GROUPS[g][0] for g in groups])
    pg = rng.choice(groups, n, p=shares / shares.sum())
    base = np.array(list(FEE_ARRANGEMENTS.values()))
    afa_heavy = np.array([0.25, 0.20, 0.25, 0.18, 0.12])  # Hourly, Disc., Fixed, Capped, Blended
    fee = np.array([
        rng.choice(list(FEE_ARRANGEMENTS), p=afa_heavy if g in AFA_HEAVY else base) for g in pg
    ])
    median_hours = np.array([PRACTICE_GROUPS[g][1] for g in pg])
    budget_hours = np.round(median_hours * rng.lognormal(0, 0.65, n), 1).clip(5, 1500)

    # Strategic clients get more of the work.
    tier_weight = clients.client_tier.map({"Strategic": 4.0, "Core": 1.5, "Emerging": 0.7}).to_numpy()
    client_idx = rng.choice(len(clients), n, p=tier_weight / tier_weight.sum())

    span_days = (AS_OF_DATE - pd.Timedelta(days=30) - FIRST_OPEN_DATE).days
    open_date = FIRST_OPEN_DATE + pd.to_timedelta(rng.integers(0, span_days, n), unit="D")
    duration = np.round(rng.lognormal(np.log(150), 0.6, n)).astype(int).clip(20, 900)
    planned_close = open_date + pd.to_timedelta(duration, unit="D")
    status = np.where(planned_close <= AS_OF_DATE, "Closed", "Open")
    close_date = pd.Series(planned_close).where(status == "Closed")

    partners_by_pg = timekeepers[timekeepers.title == "Partner"].groupby("practice_group")["timekeeper_id"].apply(list)
    resp_partner = [rng.choice(partners_by_pg[g]) for g in pg]

    matters = pd.DataFrame({
        "matter_id": [f"M{20000 + i}" for i in range(n)],
        "client_id": clients.client_id.to_numpy()[client_idx],
        "practice_group": pg,
        "responsible_partner_id": resp_partner,
        "fee_arrangement": fee,
        "open_date": open_date.normalize(),
        "close_date": close_date,
        "status": status,
        "budget_hours": budget_hours,
    })
    matters["matter_name"] = [
        f"{c.split(' ')[0]} - {p} Matter {i % 1000:03d}"
        for c, p, i in zip(clients.client_name.to_numpy()[client_idx], pg, range(n))
    ]
    # Negotiated discount for discounted-hourly matters.
    matters["discount_pct"] = np.where(fee == "Discounted Hourly", rng.choice([0.05, 0.08, 0.10, 0.12, 0.15], n), 0.0)
    return matters


def make_time_entries(rng, matters, timekeepers) -> pd.DataFrame:
    tk = timekeepers.set_index("timekeeper_id")
    by_pg_title = timekeepers.groupby(["practice_group", "title"])["timekeeper_id"].apply(list)
    all_by_title = timekeepers.groupby("title")["timekeeper_id"].apply(list)

    # Effort overrun factor: most matters land near budget, some blow through it.
    overrun = rng.lognormal(0.0, 0.32, len(matters)).clip(0.5, 2.5)
    frames = []
    for m, ov in zip(matters.itertuples(index=False), overrun):
        end = m.close_date if m.status == "Closed" else AS_OF_DATE
        days = max((end - m.open_date).days, 1)
        # Open matters are only partly through their work.
        progress = 1.0 if m.status == "Closed" else rng.uniform(0.25, 0.95)
        total_hours = m.budget_hours * ov * progress
        if rng.random() < 0.08:  # problem matters
            total_hours *= rng.uniform(1.4, 2.0)

        team = [m.responsible_partner_id]
        for title, k in [("Senior Associate", 1), ("Associate", rng.integers(1, 3)), ("Paralegal", 1), ("Counsel", int(rng.random() < 0.3))]:
            pool = by_pg_title.get((m.practice_group, title)) or all_by_title[title]
            team += list(rng.choice(pool, size=min(k, len(pool)), replace=False))
        team = list(dict.fromkeys(team))
        title_weight = {"Partner": 0.20, "Counsel": 0.12, "Senior Associate": 0.25, "Associate": 0.33, "Paralegal": 0.15}
        w = np.array([title_weight[tk.at[t, "title"]] for t in team])
        w = w / w.sum()

        n_entries = max(int(round(total_hours / rng.uniform(1.5, 2.0))), 1)
        hours = rng.gamma(2.0, 1.0, n_entries)
        hours = np.round(hours * total_hours / hours.sum(), 1).clip(0.1, 10.0)  # entries add up to the matter total
        tasks = TASKS.get(m.practice_group, TASKS["default"])
        frames.append(pd.DataFrame({
            "matter_id": m.matter_id,
            "timekeeper_id": rng.choice(team, n_entries, p=w),
            "work_date": m.open_date + pd.to_timedelta(rng.integers(0, days, n_entries), unit="D"),
            "hours": hours,
            "task": rng.choice(tasks, n_entries),
        }))

    te = pd.concat(frames, ignore_index=True)

    # The dataset starts on START_DATE. Matters opened earlier keep only their
    # in-window work, and their budget is pro-rated to the remaining scope.
    kept = te.work_date >= START_DATE
    kept_share = te[kept].groupby("matter_id").hours.sum() / te.groupby("matter_id").hours.sum()
    te = te[kept]
    share = matters.matter_id.map(kept_share).fillna(0)
    matters.drop(matters.index[share == 0], inplace=True)
    matters.reset_index(drop=True, inplace=True)
    matters["budget_hours"] = (matters.budget_hours * share[share > 0].to_numpy()).round(1).clip(lower=0.1)
    te["standard_rate"] = te.timekeeper_id.map(tk["standard_rate"])
    te["cost_rate"] = te.timekeeper_id.map(tk["cost_rate"])
    te["worked_value"] = (te.hours * te.standard_rate).round(2)
    te["cost_value"] = (te.hours * te.cost_rate).round(2)
    te = te.sort_values(["work_date", "matter_id"]).reset_index(drop=True)
    te.insert(0, "entry_id", np.arange(1, len(te) + 1))
    return te


def apply_billing(rng, te: pd.DataFrame, matters: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Turn worked value into billed value according to each matter's fee arrangement."""
    m = matters.set_index("matter_id")
    fee = te.matter_id.map(m["fee_arrangement"])
    disc = te.matter_id.map(m["discount_pct"])

    billed = te.worked_value.copy()
    billed[fee == "Discounted Hourly"] *= 1 - disc[fee == "Discounted Hourly"]

    # Blended rate: one negotiated rate for every timekeeper on the matter.
    blended_rate = (te.groupby("matter_id").worked_value.sum() / te.groupby("matter_id").hours.sum() * 0.85).round(-1)
    m["blended_rate"] = blended_rate.where(m.fee_arrangement == "Blended Rate")
    is_bl = fee == "Blended Rate"
    billed[is_bl] = te.hours[is_bl] * te.matter_id[is_bl].map(blended_rate)

    # Billing-partner write-downs on individual entries (block billing, over-staffing, etc.).
    wd_prob = te.matter_id.map(m["practice_group"]).map(WRITE_DOWN_PROBABILITY).to_numpy()
    # Fixed-fee bills are set by the fee itself, so entry-level write-downs don't apply.
    wd_mask = (rng.random(len(te)) < wd_prob) & (fee != "Fixed Fee").to_numpy()
    billed[wd_mask] *= rng.uniform(0.0, 0.6, wd_mask.sum())

    # Fixed and capped fees are set off the budget at average team rates.
    avg_rate = te.groupby("matter_id").worked_value.sum() / te.groupby("matter_id").hours.sum()
    budget_value = m.budget_hours * avg_rate.reindex(m.index)
    m["fixed_fee_amount"] = (budget_value * 0.92).round(-2).where(m.fee_arrangement == "Fixed Fee")
    m["fee_cap_amount"] = (budget_value * 1.05).round(-2).where(m.fee_arrangement == "Capped Fee")
    m["budget_amount"] = budget_value.round(-2)

    te["billed_value"] = billed.round(2)
    for kind, col in [("Fixed Fee", "fixed_fee_amount"), ("Capped Fee", "fee_cap_amount")]:
        ids = m.index[m.fee_arrangement == kind]
        sel = te.matter_id.isin(ids)
        matter_billed = te[sel].groupby("matter_id").billed_value.sum()
        if kind == "Fixed Fee":
            # Closed matters bill the full fee; open matters bill in step with budget used.
            mm = m.loc[matter_billed.index]
            used = (te[sel].groupby("matter_id").hours.sum() / mm.budget_hours).clip(upper=1.0)
            progress = np.where(mm.status == "Closed", 1.0, used)
            target = mm[col] * progress
        else:
            target = np.minimum(matter_billed, m.loc[matter_billed.index, col])
        scale = (target / matter_billed).replace([np.inf], 0).fillna(1)
        te.loc[sel, "billed_value"] = (te.loc[sel, "billed_value"] * te.loc[sel, "matter_id"].map(scale)).round(2)

    te["write_down_value"] = (te.worked_value - te.billed_value).round(2)

    # Monthly invoicing; work done in the as-of month is still unbilled WIP.
    period = te.work_date.dt.to_period("M")
    te["invoice_id"] = np.where(
        period < AS_OF_DATE.to_period("M"),
        te.matter_id + "-" + period.astype(str).str.replace("-", ""),
        None,
    )
    return te, m.reset_index()


def make_invoices(rng, te: pd.DataFrame, matters: pd.DataFrame, clients: pd.DataFrame) -> pd.DataFrame:
    inv = (te.dropna(subset=["invoice_id"])
             .groupby(["invoice_id", "matter_id"], as_index=False)
             .agg(billed_amount=("billed_value", "sum"), work_month=("work_date", "max")))
    inv["invoice_date"] = inv.work_month.dt.to_period("M").dt.to_timestamp("M") + pd.Timedelta(days=10)
    inv["client_id"] = inv.matter_id.map(matters.set_index("matter_id").client_id)
    c = clients.set_index("client_id")
    rate = inv.client_id.map(c.collection_rate)
    days = inv.client_id.map(c.avg_days_to_pay)

    pay_days = rng.normal(days, days * 0.25)
    disputed = rng.random(len(inv)) < 0.04  # disputed or forgotten invoices pay very late
    pay_days[disputed] += rng.uniform(60, 220, disputed.sum())
    pay_days = np.round(pay_days).clip(5, 400).astype(int)
    inv["paid_date"] = inv.invoice_date + pd.to_timedelta(pay_days, unit="D")
    collected = inv.billed_amount * np.clip(rng.normal(rate, 0.02), 0.6, 1.0)
    still_open = inv.paid_date > AS_OF_DATE
    inv["collected_amount"] = collected.where(~still_open, 0).round(2)
    inv.loc[still_open, "paid_date"] = pd.NaT
    inv["billed_amount"] = inv.billed_amount.round(2)
    inv["status"] = np.where(still_open, "Outstanding", "Paid")
    return inv[["invoice_id", "matter_id", "client_id", "invoice_date", "billed_amount",
                "collected_amount", "paid_date", "status"]]


def main(seed: int = 42, out_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    out = out_dir or Path(__file__).resolve().parents[1] / "data" / "raw"
    out.mkdir(parents=True, exist_ok=True)

    timekeepers = make_timekeepers(rng)
    clients = make_clients(rng, timekeepers)
    matters = make_matters(rng, clients, timekeepers)
    te = make_time_entries(rng, matters, timekeepers)
    te, matters = apply_billing(rng, te, matters)
    invoices = make_invoices(rng, te, matters, clients)

    matters = matters[["matter_id", "matter_name", "client_id", "practice_group", "responsible_partner_id",
                       "fee_arrangement", "discount_pct", "blended_rate", "fixed_fee_amount", "fee_cap_amount",
                       "budget_hours", "budget_amount", "open_date", "close_date", "status"]]
    clients = clients.drop(columns=["collection_rate", "avg_days_to_pay"])
    te = te.drop(columns=["cost_rate"])

    tables = {
        "dim_timekeeper": timekeepers,
        "dim_client": clients,
        "dim_matter": matters,
        "fact_time_entry": te,
        "fact_invoice": invoices,
    }
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        print(f"{name:<16} {len(df):>8,} rows")
    return tables


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()
    main(args.seed)
