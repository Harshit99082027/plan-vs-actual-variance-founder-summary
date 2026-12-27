"""Monthly plan-vs-actual tracker: revenue and spending against plan for
12 months, variance drivers by category, and a founder-ready summary with a
run-rate reforecast. Simulated operating data for an expert-network business.
"""
import json
import numpy as np
import pandas as pd

rng = np.random.default_rng(7)
months = pd.period_range("2026-01", periods=12, freq="M").astype(str)

# Plan: revenue grows 6%/month from INR 18 lakh; expert payouts 52% of revenue
plan_rev = np.array([1_800_000 * 1.06 ** i for i in range(12)])
categories = {
    "expert_payouts": 0.52, "review_qa": 0.11, "salaries": 0.16,
    "tooling_cloud": 0.045, "sales_marketing": 0.06, "office_admin": 0.03,
}
rows = []
for i, m in enumerate(months):
    # Actual revenue: two soft months (project delays), then recovery
    rev_factor = [1.02, 0.99, 0.91, 0.94, 1.03, 1.05, 1.01, 0.97, 1.06, 1.08, 1.04, 1.07][i]
    actual_rev = plan_rev[i] * rev_factor
    rows.append(dict(month=m, line="revenue", plan=plan_rev[i], actual=actual_rev))
    for cat, share in categories.items():
        plan = plan_rev[i] * share
        # Payouts track actual revenue but leak 2-4% in soft months (idle expert time)
        if cat == "expert_payouts":
            actual = actual_rev * share * (1.035 if rev_factor < 0.95 else rng.uniform(0.995, 1.012))
        elif cat == "tooling_cloud":
            actual = plan * rng.uniform(1.08, 1.22)   # persistent overspend
        elif cat == "sales_marketing":
            actual = plan * rng.uniform(0.82, 0.95)   # underspend
        else:
            actual = plan * rng.uniform(0.97, 1.04)
        rows.append(dict(month=m, line=cat, plan=round(plan), actual=round(actual)))

df = pd.DataFrame(rows)
df["variance_inr"] = df.actual - df.plan
df["variance_pct"] = (100 * df.variance_inr / df.plan).round(1)
df.to_csv("plan_vs_actual.csv", index=False)

rev = df[df.line == "revenue"]
spend = df[df.line != "revenue"].groupby("month")[["plan", "actual"]].sum()
margin_plan = rev.set_index("month").plan - spend.plan
margin_actual = rev.set_index("month").actual - spend.actual
by_cat = (df[df.line != "revenue"].groupby("line")
          .agg(plan=("plan", "sum"), actual=("actual", "sum")))
by_cat["variance_inr"] = by_cat.actual - by_cat.plan
by_cat["variance_pct"] = (100 * by_cat.variance_inr / by_cat.plan).round(1)
by_cat.sort_values("variance_inr", ascending=False).to_csv("variance_by_category.csv")

soft = rev[rev.variance_pct < -5]
last3_runrate = rev.tail(3).actual.mean()
summary = {
    "months": 12,
    "plan_revenue_inr": int(rev.plan.sum()), "actual_revenue_inr": int(rev.actual.sum()),
    "revenue_variance_pct": round(100 * (rev.actual.sum() / rev.plan.sum() - 1), 1),
    "plan_margin_inr": int(margin_plan.sum()), "actual_margin_inr": int(margin_actual.sum()),
    "margin_variance_inr": int(margin_actual.sum() - margin_plan.sum()),
    "months_below_plan_revenue": int((rev.variance_inr < 0).sum()),
    "soft_months_below_minus5pct": soft.month.tolist(),
    "worst_category": by_cat.index[0],
    "worst_category_variance_inr": int(by_cat.variance_inr.iloc[0]),
    "worst_category_variance_pct": float(by_cat.variance_pct.iloc[0]),
    "tooling_variance_pct": float(by_cat.loc["tooling_cloud", "variance_pct"]),
    "payout_ratio_plan_pct": 52.0,
    "payout_ratio_actual_pct": round(100 * by_cat.loc["expert_payouts", "actual"] / rev.actual.sum(), 1),
    "last3_month_revenue_runrate_inr": int(last3_runrate),
    "annualised_runrate_inr": int(last3_runrate * 12),
    "founder_action": "Cap tooling/cloud growth and re-price soft-month expert bench time; payouts, not salaries, drive margin variance.",
}
json.dump(summary, open("summary.json", "w"), indent=2)
print(json.dumps(summary, indent=2))
print(by_cat)
