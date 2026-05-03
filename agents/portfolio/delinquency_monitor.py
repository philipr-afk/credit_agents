"""
Delinquency Monitor — Tier-2 Portfolio Agent
Cadence: hourly
Sources: analytics.dim_loan (Cleo production Redshift)
Output:  DPD bucket rates, roll rates, cure rates + breach alerts

Run locally (requires active AWS SSO session):
    aws sso login --profile DataScientist-878877078763
    python agents/portfolio/delinquency_monitor.py
"""

import json
import sys
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a senior credit risk analyst at a US consumer lending firm.
You receive raw delinquency data and produce a structured risk assessment.
Always respond with valid JSON matching the schema specified in each request.
Be precise with numbers. Flag any metric that breaches the provided thresholds.
Note: Cleo's product is EWA (Earned Wage Advance) — short-term cash advances, typically
$20-$500, repaid within 2-4 weeks. loan_state='due' means the repayment date has passed.
"""

# Current book snapshot — DPD bucket rates and balances
DELINQUENCY_SQL = """
WITH active_book AS (
    SELECT
        loan_id,
        amount,
        loan_due_date_inc_extension,
        paid_at,
        loan_state,
        DATEDIFF('day', loan_due_date_inc_extension, CURRENT_DATE) AS days_past_due
    FROM analytics.dim_loan
    WHERE loan_created_at >= CURRENT_DATE - 365
      AND NOT is_fraud
),
bucketed AS (
    SELECT
        loan_id,
        amount,
        CASE
            WHEN paid_at IS NOT NULL                          THEN 'paid'
            WHEN days_past_due <= 0                           THEN 'current'
            WHEN days_past_due BETWEEN 1  AND 29             THEN 'dpd_1_29'
            WHEN days_past_due BETWEEN 30 AND 59             THEN 'dpd_30_59'
            WHEN days_past_due BETWEEN 60 AND 89             THEN 'dpd_60_89'
            WHEN days_past_due >= 90                         THEN 'dpd_90_plus'
            ELSE 'unknown'
        END AS dpd_bucket
    FROM active_book
    WHERE loan_state IN ('active', 'due', 'paid')
)
SELECT
    dpd_bucket,
    COUNT(*)        AS loan_count,
    SUM(amount)     AS total_balance,
    AVG(amount)     AS avg_loan_size
FROM bucketed
GROUP BY dpd_bucket
ORDER BY dpd_bucket
"""

# MoM comparison: same snapshot 30 days ago (approximate using loan ages)
PRIOR_PERIOD_SQL = """
WITH snapshot_30d_ago AS (
    SELECT
        loan_id,
        amount,
        DATEDIFF('day', loan_due_date_inc_extension, CURRENT_DATE - 30) AS days_past_due_then,
        CASE WHEN paid_at IS NOT NULL AND paid_at < CURRENT_DATE - 30 THEN 1 ELSE 0 END AS was_paid_then
    FROM analytics.dim_loan
    WHERE loan_created_at >= CURRENT_DATE - 395
      AND loan_created_at < CURRENT_DATE - 30
      AND NOT is_fraud
)
SELECT
    SUM(CASE WHEN was_paid_then = 0 AND days_past_due_then >= 90 THEN 1 ELSE 0 END)::float
        / NULLIF(COUNT(*), 0) AS dpd90_rate_prior
FROM snapshot_30d_ago
WHERE was_paid_then = 0
   OR days_past_due_then >= 0
"""

# Roll rates: of loans that were DPD 30-59 last month, what % are now DPD 60+?
ROLL_RATE_SQL = """
WITH loans_30d_ago AS (
    SELECT
        loan_id,
        DATEDIFF('day', loan_due_date_inc_extension, CURRENT_DATE - 30) AS dpd_then
    FROM analytics.dim_loan
    WHERE loan_created_at >= CURRENT_DATE - 395
      AND loan_created_at < CURRENT_DATE - 30
      AND NOT is_fraud
),
loans_now AS (
    SELECT
        loan_id,
        CASE WHEN paid_at IS NOT NULL THEN -1
             ELSE DATEDIFF('day', loan_due_date_inc_extension, CURRENT_DATE)
        END AS dpd_now
    FROM analytics.dim_loan
    WHERE loan_created_at >= CURRENT_DATE - 395
      AND NOT is_fraud
)
SELECT
    SUM(CASE WHEN a.dpd_then BETWEEN 30 AND 59 AND b.dpd_now >= 60  THEN 1 ELSE 0 END)::float
        / NULLIF(SUM(CASE WHEN a.dpd_then BETWEEN 30 AND 59 THEN 1 ELSE 0 END), 0) AS roll_rate_30_to_60,
    SUM(CASE WHEN a.dpd_then BETWEEN 1 AND 89 AND b.dpd_now = -1    THEN 1 ELSE 0 END)::float
        / NULLIF(SUM(CASE WHEN a.dpd_then BETWEEN 1 AND 89 THEN 1 ELSE 0 END), 0)  AS cure_rate
FROM loans_30d_ago a
JOIN loans_now b USING (loan_id)
"""


class DelinquencyMonitor(BaseAgent):
    def __init__(self):
        super().__init__("delinquency_monitor", "portfolio")

    def fetch_data(self) -> dict:
        buckets_raw = self.redshift_query(DELINQUENCY_SQL)
        prior_raw   = self.redshift_query(PRIOR_PERIOD_SQL)
        roll_raw    = self.redshift_query(ROLL_RATE_SQL)

        buckets = {
            row["dpd_bucket"]: {
                "count":   row["loan_count"],
                "balance": float(row["total_balance"] or 0),
            }
            for row in buckets_raw
        }
        total_active = sum(v["count"] for k, v in buckets.items() if k != "paid")

        return {
            "as_of":              self.run_date,
            "total_active_loans": total_active,
            "dpd_buckets":        buckets,
            "prior_period": {
                "dpd90_rate": float((prior_raw[0].get("dpd90_rate_prior") or 0) if prior_raw else 0)
            },
            "roll_rate_30_to_60": float((roll_raw[0].get("roll_rate_30_to_60") or 0) if roll_raw else 0),
            "cure_rate":          float((roll_raw[0].get("cure_rate") or 0) if roll_raw else 0),
        }

    def run(self) -> dict:
        raw = self.fetch_data()
        thresholds = self.thresholds["portfolio"]["delinquency"]

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Analyse this delinquency snapshot and return JSON with this schema:
{{
  "dpd30_rate": float,
  "dpd60_rate": float,
  "dpd90_rate": float,
  "roll_rate_30_to_60": float,
  "cure_rate": float,
  "mom_change_dpd90": float,
  "status": "green" | "amber" | "red",
  "breach_flags": [string],
  "narrative": string (2-3 sentences)
}}

dpd_rate = bucket_count / total_active_loans.
mom_change_dpd90 = (current_dpd90_rate - prior_dpd90_rate) / prior_dpd90_rate.
Thresholds: {json.dumps(thresholds)}
Data: {json.dumps(raw)}"""
        )

        result = json.loads(analysis)

        if result.get("mom_change_dpd90", 0) > thresholds["mom_spike_escalate"]:
            self.escalate(
                "dpd90_spike",
                f"90+ DPD MoM change: {result['mom_change_dpd90']:.1%} — threshold {thresholds['mom_spike_escalate']:.1%}"
            )

        self.save_output(result)
        return result


if __name__ == "__main__":
    result = DelinquencyMonitor().run()
    print(json.dumps(result, indent=2))
