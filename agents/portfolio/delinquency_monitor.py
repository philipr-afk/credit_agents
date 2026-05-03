"""
Delinquency Monitor — Tier-2 Portfolio Agent
Cadence: hourly
Sources: core banking system / servicing platform (Redshift)
Output:  DPD bucket rates, roll rates, cure rates + breach alerts
"""

import json
import os
import sys
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a senior credit risk analyst at a US consumer lending firm.
You receive raw delinquency data and produce a structured risk assessment.
Always respond with valid JSON matching the schema specified in each request.
Be precise with numbers. Flag any metric that breaches the provided thresholds.
"""


class DelinquencyMonitor(BaseAgent):
    def __init__(self):
        super().__init__("delinquency_monitor", "portfolio")

    def fetch_data(self) -> dict:
        """
        Replace with real Redshift query via redshift_connector.
        Returns DPD bucket counts and totals.
        """
        # Example schema — replace with actual DB call
        return {
            "as_of": self.run_date,
            "total_active_loans": 0,
            "dpd_buckets": {
                "current":  {"count": 0, "balance": 0},
                "dpd1_29":  {"count": 0, "balance": 0},
                "dpd30_59": {"count": 0, "balance": 0},
                "dpd60_89": {"count": 0, "balance": 0},
                "dpd90_plus": {"count": 0, "balance": 0},
            },
            "prior_period": {
                "dpd90_rate": 0.0
            }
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

Thresholds: {json.dumps(thresholds)}
Data: {json.dumps(raw)}"""
        )

        result = json.loads(analysis)

        # Escalate if 90+ spikes >20% MoM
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
