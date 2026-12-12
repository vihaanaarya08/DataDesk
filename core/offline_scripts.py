"""Offline planner: built-in analysis scripts for the sample datasets.

Used ONLY for local previews when no ASI1_API_KEY is set (planner == "offline").
Real jobs always use the ASI:One LLM. These scripts still run in the sandbox
(Luxor, or a local subprocess in local-dev mode) exactly like LLM-written code.

Conventions shared with the LLM prompts (prompts/write_code.md):
- read the CSV from the current directory,
- print findings with real numbers to stdout,
- save 1-3 PNG charts into charts/.

The scripts also print a few tagged lines (HEADLINE:, FINDING:, RECOMMENDATION:,
CAVEAT:) so offline_report() can build a report without an LLM.
"""

from __future__ import annotations

# Shared chart style: dark-friendly neutral theme that reads well on the Console.
_STYLE = '''
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates
import matplotlib.pyplot as plt

os.makedirs("charts", exist_ok=True)
BG, PANEL, FG, GRID = "#0f172a", "#111827", "#e5e7eb", "#334155"
ACCENT, MUTED, ALERT, GOOD = "#60a5fa", "#64748b", "#f87171", "#34d399"
plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": PANEL, "savefig.facecolor": BG,
    "axes.edgecolor": GRID, "axes.labelcolor": FG, "text.color": FG,
    "xtick.color": FG, "ytick.color": FG, "grid.color": GRID, "grid.alpha": 0.6,
    "axes.grid": True, "axes.axisbelow": True, "axes.titleweight": "bold", "axes.titlesize": 13,
    "axes.spines.top": False, "axes.spines.right": False, "font.size": 10,
    "legend.frameon": False,
})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(f"charts/{name}.png", dpi=120, bbox_inches="tight")
    plt.close(fig)
    print(f"[chart] charts/{name}.png")
'''

# --------------------------------------------------------------------------- sales

_SALES_BODY = '''
MONTHS = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun"}
df["month"] = df["date"].dt.month
print(f"Rows: {len(df):,}  |  {df['date'].min():%Y-%m-%d} to {df['date'].max():%Y-%m-%d}")

# 1. Monthly revenue
monthly = df.groupby("month")["revenue"].sum()
print("\\nMonthly revenue:")
for m, v in monthly.items():
    print(f"  {MONTHS[m]}: ${v:,.0f}")
feb, mar, apr = monthly[2], monthly[3], monthly[4]
mar_change = (mar - feb) / feb * 100
apr_change = (apr - mar) / mar * 100
print(f"March vs February: {mar_change:+.1f}% (${mar - feb:+,.0f})")
print(f"April vs March: {apr_change:+.1f}%")

# 2. Which region x product line explains the drop?
seg = df[df["month"].isin([2, 3])].pivot_table(
    index=["region", "product_line"], columns="month", values="revenue", aggfunc="sum")
seg["change"] = seg[3] - seg[2]
seg = seg.sort_values("change")
total_drop = mar - feb
top = seg.index[0]
top_change = seg["change"].iloc[0]
share = top_change / total_drop * 100
print("\\nBiggest Feb->Mar changes by region x product line:")
for (r, p), row in seg.head(5).iterrows():
    print(f"  {r} / {p}: ${row['change']:+,.0f} ({(row[3] - row[2]) / row[2] * 100:+.0f}%)")
print(f"{top[0]} {top[1]} alone explains {share:.0f}% of the drop; everything else combined "
      f"changed by ${total_drop - top_change:+,.0f}.")

# 3. Stockout check for that segment: days with units below 10% of the February average
we = df[(df["region"] == top[0]) & (df["product_line"] == top[1])]
daily = we.groupby("date")["units"].sum()
feb_avg = daily[daily.index.month == 2].mean()
march = daily[daily.index.month == 3]
out = march[march < 0.1 * feb_avg]
if len(out):
    print(f"Stockout: {len(out)} days with near-zero {top[0]} {top[1]} units "
          f"({out.index.min():%d %b} to {out.index.max():%d %b}); "
          f"Feb average was {feb_avg:.0f} units/day, stockout days averaged {out.mean():.1f}.")

# 4. Channels
ch = df.pivot_table(index="month", columns="channel", values="revenue", aggfunc="sum")
online_growth = (ch.loc[3, "Online"] - ch.loc[2, "Online"]) / ch.loc[2, "Online"] * 100
store_change = (ch.loc[3, "Store"] - ch.loc[2, "Store"]) / ch.loc[2, "Store"] * 100
online_h1 = (ch.loc[6, "Online"] - ch.loc[1, "Online"]) / ch.loc[1, "Online"] * 100
print(f"\\nOnline revenue Feb->Mar: {online_growth:+.1f}%; Store: {store_change:+.1f}%")
print(f"Online revenue Jan->Jun: {online_h1:+.1f}% (grew every month: "
      f"{bool((ch['Online'].diff().dropna() > 0).all())})")

print()
print(f"HEADLINE: Revenue fell {abs(mar_change):.1f}% in March (${abs(total_drop):,.0f}), "
      f"mostly because of a {top[0]} {top[1]} stockout.")
print(f"FINDING: {top[0]} {top[1]} revenue fell ${abs(top_change):,.0f} Feb->Mar, "
      f"{share:.0f}% of the total drop.")
if len(out):
    print(f"FINDING: {top[0]} {top[1]} units were near zero for {len(out)} days "
          f"({out.index.min():%d %b}-{out.index.max():%d %b}).")
print(f"FINDING: Online kept growing ({online_growth:+.1f}% in March) while Store revenue fell {abs(store_change):.1f}%.")
print(f"FINDING: April recovered {apr_change:+.1f}% vs March once stock returned.")
print(f"RECOMMENDATION: Add safety stock for {top[0]} {top[1]} "
      f"and alert the {top[0]} buying team when daily units fall below 10% of normal.")

# Charts
fig, ax = plt.subplots(figsize=(8, 4.2))
colors = [ALERT if m == 3 else ACCENT for m in monthly.index]
bars = ax.bar([MONTHS[m] for m in monthly.index], monthly.values / 1e6, color=colors)
ax.bar_label(bars, labels=[f"${v / 1e6:.2f}M" for v in monthly.values], padding=3, color=FG)
ax.set_title(f"Monthly revenue: March {mar_change:+.1f}% vs February")
ax.set_ylabel("Revenue (USD millions)")
ax.set_xlabel("Month (2026)")
ax.set_ylim(0, monthly.max() / 1e6 * 1.18)
save(fig, "revenue_by_month")

fig, ax = plt.subplots(figsize=(8, 4.2))
top8 = seg["change"].head(8)[::-1]
labels = [f"{r} / {p}" for r, p in top8.index]
ax.barh(labels, top8.values / 1e3, color=[ALERT if v < 0 else GOOD for v in top8.values])
ax.axvline(0, color=FG, lw=0.8)
ax.set_title("Change in revenue, Feb -> Mar, by region / product line")
ax.set_xlabel("Change (USD thousands)")
save(fig, "drop_by_segment")

fig, ax = plt.subplots(figsize=(8, 4.2))
win = daily[(daily.index >= "2026-02-01") & (daily.index <= "2026-04-30")]
ax.plot(win.index, win.values, color=ACCENT, lw=2, marker="o", ms=3, label="Units sold")
ax.axhline(feb_avg, color=MUTED, ls="--", lw=1, label=f"Feb average ({feb_avg:.0f}/day)")
if len(out):
    ax.axvspan(out.index.min(), out.index.max(), color=ALERT, alpha=0.18, label="Stockout")
ax.set_title(f"{top[0]} {top[1]}: daily units, Feb-Apr")
ax.set_ylabel("Units per day")
ax.set_xlabel("Date")
ax.legend(loc="lower left")
ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
fig.autofmt_xdate()
save(fig, "stockout_units")
'''

_SALES = _STYLE + '''
df = pd.read_csv("sales.csv")
df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
''' + _SALES_BODY

# Realistic first-attempt bug: the date column is left as a string, so .dt fails.
_SALES_BUGGY = _STYLE + '''
df = pd.read_csv("sales.csv")
''' + _SALES_BODY

# --------------------------------------------------------------------------- saas

_SAAS = _STYLE + '''
df = pd.read_csv("saas.csv")
df["month"] = pd.to_datetime(df["month"], format="%Y-%m")
df["logins_per_seat"] = df["logins"] / df["seats"].clip(lower=1)
print(f"Rows: {len(df):,}  |  customers: {df['customer_id'].nunique()}  |  "
      f"{df['month'].min():%b %Y} to {df['month'].max():%b %Y}")

cust = df.groupby("customer_id").agg(
    plan=("plan", "first"), churned=("churned", "max"),
    logins_per_seat=("logins_per_seat", "mean"), tickets=("support_tickets", "mean"),
    last_mrr=("mrr", "last"))
by_plan = cust.groupby("plan").agg(customers=("churned", "size"), churned=("churned", "sum"))
by_plan["rate"] = by_plan["churned"] / by_plan["customers"] * 100
by_plan = by_plan.reindex(["Starter", "Pro", "Enterprise"])
total_churned = int(cust["churned"].sum())
print(f"\\nOverall: {total_churned} of {len(cust)} customers churned ({total_churned / len(cust) * 100:.1f}%).")
print("Churn by plan:")
for plan, row in by_plan.iterrows():
    print(f"  {plan}: {int(row['churned'])}/{int(row['customers'])} = {row['rate']:.1f}%")
starter_share = by_plan.loc["Starter", "churned"] / total_churned * 100
lost_mrr = cust.loc[cust["churned"] == 1].groupby("plan")["last_mrr"].sum()
print(f"Starter accounts are {starter_share:.0f}% of all churned customers.")
print("MRR lost at churn: " + ", ".join(f"{p} ${v:,.0f}" for p, v in lost_mrr.items()))

grp = cust.groupby("churned")[["logins_per_seat", "tickets"]].mean()
print(f"\\nChurned customers averaged {grp.loc[1, 'logins_per_seat']:.1f} logins/seat/month "
      f"vs {grp.loc[0, 'logins_per_seat']:.1f} for retained; "
      f"{grp.loc[1, 'tickets']:.1f} tickets/month vs {grp.loc[0, 'tickets']:.1f}.")

st = cust[cust["plan"] == "Starter"].copy()
login_cut = st["logins_per_seat"].median()
st["logins_band"] = (st["logins_per_seat"] < login_cut).map({True: "Low logins", False: "High logins"})
st["ticket_band"] = (st["tickets"] >= 3).map({True: "3+ tickets/mo", False: "<3 tickets/mo"})
matrix = st.pivot_table(index="logins_band", columns="ticket_band", values="churned", aggfunc="mean") * 100
counts = st.pivot_table(index="logins_band", columns="ticket_band", values="churned", aggfunc="size")
print(f"\\nStarter churn by engagement (login split at median {login_cut:.1f}/seat):")
for lb in matrix.index:
    for tb in matrix.columns:
        print(f"  {lb}, {tb}: {matrix.loc[lb, tb]:.0f}% of {int(counts.loc[lb, tb])} customers")
risk = matrix.loc["Low logins", "3+ tickets/mo"]
safe = matrix.loc["High logins", "<3 tickets/mo"]
at_risk_now = cust[(cust["plan"] == "Starter") & (cust["churned"] == 0)
                   & (cust["logins_per_seat"] < login_cut) & (cust["tickets"] >= 3)]

print()
print(f"HEADLINE: Churn is concentrated in Starter: {by_plan.loc['Starter', 'rate']:.1f}% of Starter "
      f"customers churned vs {by_plan.loc['Pro', 'rate']:.1f}% Pro and {by_plan.loc['Enterprise', 'rate']:.1f}% Enterprise.")
print(f"FINDING: Starter makes up {starter_share:.0f}% of the {total_churned} churned customers.")
print(f"FINDING: Starter customers with low logins and 3+ tickets/month churned at {risk:.0f}%, "
      f"vs {safe:.0f}% for engaged, low-ticket Starter customers.")
print(f"FINDING: Churned customers logged in {grp.loc[1, 'logins_per_seat']:.1f} times/seat/month "
      f"vs {grp.loc[0, 'logins_per_seat']:.1f} for retained ones.")
print(f"RECOMMENDATION: Flag Starter accounts with low logins and 3+ tickets ({len(at_risk_now)} "
      f"still active) for proactive onboarding and support outreach.")

fig, ax = plt.subplots(figsize=(7, 4))
bars = ax.bar(by_plan.index, by_plan["rate"], color=[ALERT, ACCENT, MUTED])
ax.bar_label(bars, labels=[f"{v:.1f}%" for v in by_plan["rate"]], padding=3, color=FG)
ax.set_title("Share of customers who churned in 2025, by plan")
ax.set_ylabel("Churn rate (%)")
ax.set_xlabel("Plan")
ax.set_ylim(0, by_plan["rate"].max() * 1.25)
save(fig, "churn_by_plan")

fig, ax = plt.subplots(figsize=(6.5, 4))
m = matrix.reindex(index=["High logins", "Low logins"], columns=["<3 tickets/mo", "3+ tickets/mo"])
im = ax.imshow(m.values, cmap="Reds", vmin=0, vmax=max(60, float(m.values.max())))
ax.set_xticks(range(2), m.columns)
ax.set_yticks(range(2), m.index)
ax.grid(False)
for i in range(2):
    for j in range(2):
        ax.text(j, i, f"{m.values[i, j]:.0f}%", ha="center", va="center", fontsize=14,
                color="#ffffff" if m.values[i, j] > 45 else "#111827", fontweight="bold")
ax.set_title("Starter churn rate by logins and support tickets")
ax.set_xlabel("Average support tickets per month")
ax.set_ylabel("Logins per seat (vs median)")
fig.colorbar(im, ax=ax, label="Churn rate (%)")
save(fig, "starter_churn_matrix")
'''

# --------------------------------------------------------------------------- support

_SUPPORT = _STYLE + '''
df = pd.read_csv("support.csv")
df["created_at"] = pd.to_datetime(df["created_at"], format="ISO8601")
print(f"Tickets: {len(df):,}  |  {df['created_at'].min():%Y-%m-%d} to {df['created_at'].max():%Y-%m-%d}")
print(f"Average CSAT: {df['csat'].mean():.2f} / 5  |  median first response: "
      f"{df['first_response_minutes'].median():.0f} min  |  median resolution: {df['resolution_hours'].median():.1f} h")

slow = df["first_response_minutes"] > 120
fast_csat, slow_csat = df.loc[~slow, "csat"].mean(), df.loc[slow, "csat"].mean()
print(f"\\nCSAT when first response <= 120 min: {fast_csat:.2f} ({(~slow).sum()} tickets)")
print(f"CSAT when first response > 120 min: {slow_csat:.2f} ({slow.sum()} tickets, {slow.mean() * 100:.0f}% of all)")
bins = [0, 30, 60, 120, 240, 480, float("inf")]
labels = ["0-30", "30-60", "60-120", "120-240", "240-480", "480+"]
df["frt_band"] = pd.cut(df["first_response_minutes"], bins=bins, labels=labels, include_lowest=True)
band = df.groupby("frt_band", observed=False)["csat"].agg(["mean", "size"])
print("CSAT by first-response band (minutes):")
for b, row in band.iterrows():
    print(f"  {b}: {row['mean']:.2f} ({int(row['size'])} tickets)")

cat = df.groupby("category").agg(
    tickets=("ticket_id", "size"), median_res=("resolution_hours", "median"),
    median_frt=("first_response_minutes", "median"), csat=("csat", "mean"),
    slow_share=("first_response_minutes", lambda s: (s > 120).mean() * 100),
).sort_values("median_res", ascending=False)
print("\\nBy category (sorted by median resolution hours):")
for c, row in cat.iterrows():
    print(f"  {c}: {int(row['tickets'])} tickets, median resolution {row['median_res']:.1f} h, "
          f"median first response {row['median_frt']:.0f} min, CSAT {row['csat']:.2f}")
slowest = cat.index[0]
others = df.loc[df["category"] != slowest, "resolution_hours"].median()

chan = df.groupby("channel").agg(frt=("first_response_minutes", "median"),
                                 slow_share=("first_response_minutes", lambda s: (s > 120).mean() * 100))
worst_chan = chan["slow_share"].idxmax()
print(f"\\nChannel with most >120-min first responses: {worst_chan} "
      f"({chan.loc[worst_chan, 'slow_share']:.0f}% of its tickets, median {chan.loc[worst_chan, 'frt']:.0f} min)")

print()
print(f"HEADLINE: CSAT drops from {fast_csat:.2f} to {slow_csat:.2f} when the first response takes over 2 hours.")
print(f"FINDING: {slow.mean() * 100:.0f}% of tickets ({slow.sum()}) waited more than 120 minutes for a first response.")
print(f"FINDING: {slowest} is the slowest category: median {cat.loc[slowest, 'median_res']:.1f} h to resolve "
      f"vs {others:.1f} h for all other tickets.")
print(f"FINDING: {worst_chan} has the most slow first responses ({chan.loc[worst_chan, 'slow_share']:.0f}% over 120 min).")
print(f"RECOMMENDATION: Set a 2-hour first-response target (auto-acknowledge + triage {worst_chan} queues) "
      f"and give {slowest} tickets a dedicated owner.")

fig, ax = plt.subplots(figsize=(8, 4.2))
colors = [ALERT if b in ("120-240", "240-480", "480+") else ACCENT for b in band.index]
bars = ax.bar(band.index.astype(str), band["mean"], color=colors)
ax.bar_label(bars, labels=[f"{v:.2f}" for v in band["mean"]], padding=3, color=FG)
ax.set_ylim(1, 5.3)
ax.set_title("Average CSAT by first-response time (red = over 2 hours)")
ax.set_xlabel("First response time (minutes)")
ax.set_ylabel("Average CSAT (1-5)")
save(fig, "csat_by_first_response")

fig, ax = plt.subplots(figsize=(8, 4.2))
c2 = cat["median_res"][::-1]
ax.barh(c2.index, c2.values, color=[ALERT if c == slowest else MUTED for c in c2.index])
for i, v in enumerate(c2.values):
    ax.text(v + 0.3, i, f"{v:.1f} h", va="center", color=FG)
ax.set_title("Median resolution time by ticket category")
ax.set_xlabel("Median resolution time (hours)")
ax.set_ylabel("Category")
save(fig, "resolution_by_category")
'''

SCRIPTS: dict[str, str] = {
    "sales": _SALES,
    "saas": _SAAS,
    "support": _SUPPORT,
}

BUGGY_FIRST: dict[str, str] = {
    "sales": _SALES_BUGGY,
}

_TITLES = {
    "sales": "Why revenue dropped in March",
    "saas": "Where churn comes from",
    "support": "What drives customer satisfaction in support",
}


def offline_report(dataset: str, stdout: str) -> str:
    """Turn the tagged stdout of an offline script into a short markdown report.

    Every number in the report comes from stdout; nothing is invented here.
    """
    headline, findings, recs, caveats = "", [], [], []
    for raw in stdout.splitlines():
        line = raw.strip()
        if line.startswith("HEADLINE:"):
            headline = line.removeprefix("HEADLINE:").strip()
        elif line.startswith("FINDING:"):
            findings.append(line.removeprefix("FINDING:").strip())
        elif line.startswith("RECOMMENDATION:"):
            recs.append(line.removeprefix("RECOMMENDATION:").strip())
        elif line.startswith("CAVEAT:"):
            caveats.append(line.removeprefix("CAVEAT:").strip())

    title = _TITLES.get(dataset, "Analysis results")
    if not headline:
        lines = [ln for ln in stdout.splitlines() if ln.strip()]
        body = "\n".join(f"    {ln}" for ln in lines[:20]) or "    (no output)"
        return f"## {title}\n\nThe analysis ran but produced no summary lines. Raw output:\n\n{body}\n"

    parts = [f"## {title}", "", f"**{headline}**", ""]
    parts += [f"- {f}" for f in findings[:5]]
    if recs:
        parts += ["", f"**Recommendation:** {recs[0]}"]
    caveats.append("Generated by the offline planner (built-in script for the sample dataset, no LLM).")
    parts += ["", "_Caveats: " + " ".join(caveats) + "_"]
    return "\n".join(parts) + "\n"
