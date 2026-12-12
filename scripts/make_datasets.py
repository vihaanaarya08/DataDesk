"""Generate DataDesk's sample datasets (deterministic, stdlib only).

Writes web/datasets/{sales,saas,support}.csv. Each file has a planted story so the
demo has a clear, checkable answer:

- sales.csv   Revenue drops ~18% in March 2026 (Feb -> Mar), driven mainly by West +
              Electronics (a stockout: units near zero 10-19 March, shortage around it).
              Online keeps growing every month. April recovers.
- saas.csv    Churn is concentrated in Starter customers with low logins and many tickets.
- support.csv CSAT falls when first_response_minutes > 120; Billing is the slowest category.

Run:  .venv/bin/python scripts/make_datasets.py
"""

from __future__ import annotations

import csv
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "web" / "datasets"

# --------------------------------------------------------------------------- sales

REGIONS = {"North": 1.0, "South": 0.85, "East": 1.1, "West": 1.35}
PRODUCTS = {  # name: (base units per row, base unit price)
    "Electronics": (20, 240.0),
    "Home": (34, 58.0),
    "Apparel": (46, 39.0),
    "Grocery": (120, 9.5),
}
STOCKOUT = (date(2026, 3, 10), date(2026, 3, 19))  # inclusive, West Electronics


def _online_share(d: date) -> float:
    # Online share climbs steadily from ~30% in January to ~52% in June.
    return 0.30 + 0.22 * (d - date(2026, 1, 1)).days / 180


def _sales_rows(rng: random.Random) -> list[list]:
    rows = []
    acc: dict[tuple[str, str], float] = {}
    d = date(2026, 1, 1)
    while d <= date(2026, 6, 30):
        weekend = 1.18 if d.weekday() >= 5 else 1.0
        for region, r_mult in REGIONS.items():
            for product, (base_units, base_price) in PRODUCTS.items():
                share = _online_share(d)
                if region == "West" and product == "Electronics":
                    share *= 0.45  # West Electronics sells mostly in stores
                # Spread Online rows evenly (an accumulator, not a coin flip) so channel trends are smooth.
                acc[(region, product)] = acc.get((region, product), rng.random()) + share
                if acc[(region, product)] >= 1:
                    acc[(region, product)] -= 1
                    channel = "Online"
                else:
                    channel = "Store"
                mult = r_mult * weekend
                if channel == "Online":
                    mult *= 1.0 + 0.06 * (d.month - 1)  # Online grows month on month
                if d.month == 3 and channel == "Store":
                    mult *= 0.76  # store softness in March (weather, fewer promos)
                if region == "West" and product == "Electronics":
                    if STOCKOUT[0] <= d <= STOCKOUT[1]:
                        mult *= 0.03  # stockout: units near zero in every channel
                    elif d.month == 3:
                        mult *= 0.55  # shortage before and after the stockout
                    elif d.month == 4 and d.day <= 7:
                        mult *= 0.8  # restock ramp
                    else:
                        mult *= 1.4  # West Electronics is normally a big seller
                if d.month >= 4:
                    mult *= 1.04  # spring recovery
                units = max(0, round(rng.gauss(base_units * mult, base_units * mult * 0.12)))
                price = round(base_price * rng.uniform(0.95, 1.05), 2)
                revenue = round(units * price, 2)
                ret_rate = 0.06 if product in ("Apparel", "Electronics") else 0.02
                returns = sum(1 for _ in range(units) if rng.random() < ret_rate) if units < 400 else round(units * ret_rate)
                rows.append([d.isoformat(), region, product, channel, units, price, revenue, returns])
        d += timedelta(days=1)
    return rows


# --------------------------------------------------------------------------- saas

PLANS = {"Starter": (49, 1, 5), "Pro": (199, 5, 25), "Enterprise": (990, 25, 120)}  # mrr/seat-ish, seats lo/hi


def _saas_rows(rng: random.Random) -> list[list]:
    rows = []
    n_customers = 236
    for i in range(1, n_customers + 1):
        cid = f"C{i:04d}"
        plan = rng.choices(list(PLANS), weights=[55, 33, 12])[0]
        price, lo, hi = PLANS[plan]
        seats = rng.randint(lo, hi)
        engagement = rng.betavariate(2, 2)  # 0 = disengaged, 1 = power user
        if plan == "Starter":
            engagement *= 0.8
        start_month = 1 if rng.random() < 0.85 else rng.randint(2, 6)
        for m in range(start_month, 13):
            seats = max(1, seats + rng.choice([0, 0, 0, 1, -1 if seats > lo else 0]))
            mrr = round(price * (seats if plan != "Starter" else 1) * (1 if plan != "Enterprise" else 0.18), 2)
            logins = max(0, round(rng.gauss(4 + 90 * engagement, 6) * (seats ** 0.5)))
            tickets = max(0, round(rng.gauss(0.5 + 6 * (1 - engagement) ** 2, 1.0)))
            logins_per_seat = logins / seats
            # Churn hazard: Starter + low logins + many tickets.
            z = -5.2 + 1.9 * (plan == "Starter") - 0.6 * (plan == "Enterprise") \
                - 0.075 * logins_per_seat + 0.45 * tickets
            churn = rng.random() < 1 / (1 + math.exp(-z))
            rows.append([cid, plan, f"2025-{m:02d}", mrr, seats, logins, tickets, int(churn)])
            if churn:
                break
    return rows


# --------------------------------------------------------------------------- support

CATEGORIES = {  # weight, mean resolution hours
    "Billing": (20, 30.0),
    "Technical": (30, 14.0),
    "Account": (18, 8.0),
    "Shipping": (17, 10.0),
    "Product question": (15, 5.0),
}
CHANNELS = {"Email": 40, "Chat": 35, "Phone": 15, "Social": 10}
AGENTS = ["Ava", "Ben", "Chloe", "Diego", "Esha", "Farid", "Grace", "Hugo"]
PRIORITIES = {"Low": 35, "Medium": 40, "High": 20, "Urgent": 5}


def _support_rows(rng: random.Random) -> list[list]:
    rows = []
    start = datetime(2026, 1, 5, 0, 0)
    for i in range(1, 1501):
        created = start + timedelta(minutes=rng.randint(0, 150 * 24 * 60))
        channel = rng.choices(list(CHANNELS), weights=list(CHANNELS.values()))[0]
        category = rng.choices(list(CATEGORIES), weights=[w for w, _ in CATEGORIES.values()])[0]
        priority = rng.choices(list(PRIORITIES), weights=list(PRIORITIES.values()))[0]
        agent = rng.choice(AGENTS)
        base_frt = {"Chat": 12, "Phone": 6, "Email": 95, "Social": 70}[channel]
        if category == "Billing":
            base_frt *= 1.6
        if priority in ("High", "Urgent"):
            base_frt *= 0.6
        if created.weekday() >= 5:
            base_frt *= 1.8
        frt = max(1, round(rng.lognormvariate(math.log(base_frt), 0.7)))
        res = max(0.2, round(rng.lognormvariate(math.log(CATEGORIES[category][1]), 0.55), 1))
        score = 4.55 - (1.7 if frt > 120 else 0.0) - 0.012 * res + rng.gauss(0, 0.55)
        csat = min(5, max(1, round(score)))
        rows.append([f"T{i:05d}", created.isoformat(timespec="minutes"), channel, category, priority,
                     frt, res, csat, agent])
    rows.sort(key=lambda r: r[1])
    for n, r in enumerate(rows, start=1):
        r[0] = f"T{n:05d}"
    return rows


# --------------------------------------------------------------------------- main

def _write(name: str, header: list[str], rows: list[list]) -> None:
    path = OUT / name
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows, {path.stat().st_size / 1024:.0f} KB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    _write("sales.csv",
           ["date", "region", "product_line", "channel", "units", "unit_price", "revenue", "returns"],
           _sales_rows(random.Random(2026)))
    _write("saas.csv",
           ["customer_id", "plan", "month", "mrr", "seats", "logins", "support_tickets", "churned"],
           _saas_rows(random.Random(42)))
    _write("support.csv",
           ["ticket_id", "created_at", "channel", "category", "priority", "first_response_minutes",
            "resolution_hours", "csat", "agent"],
           _support_rows(random.Random(7)))


if __name__ == "__main__":
    main()
