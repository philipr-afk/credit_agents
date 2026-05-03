"""
Yield & NIM Tracker — Tier-2 Portfolio Agent
Cadence: daily
Sources: GL / treasury system
Output:  net interest margin, prepayment speeds, fee income
"""

import json
import sys
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a treasury and asset-liability management specialist at a consumer lender.
You monitor net interest margin, yield, and funding cost dynamics.
Always respond with valid JSON matching the schema specified in each request.
"""


class YieldNIMTracker(BaseAgent):
    def __init__(self):
        super().__init__("yield_nim_tracker", "portfolio")

    def fetch_data(self) -> dict:
        """Replace with real GL query."""
        return {
            "as_of": self.run_date,
            "portfolio_yield":       0.0,
            "cost_of_funds":         0.0,
            "net_interest_margin":   0.0,
            "prior_month_nim":       0.0,
            "prepayment_speed_cpr":  0.0,
            "fee_income_ytd":        0.0,
            "origination_yield":     0.0,
        }

    def run(self) -> dict:
        raw = self.fetch_data()

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Analyse this NIM snapshot and return JSON with this schema:
{{
  "nim_bps": float,
  "nim_mom_change_bps": float,
  "yield_compression_flag": bool,
  "prepayment_trend": "accelerating" | "stable" | "decelerating",
  "status": "green" | "amber" | "red",
  "key_drivers": [string],
  "narrative": string (2-3 sentences)
}}
Data: {json.dumps(raw)}"""
        )

        result = json.loads(analysis)
        self.save_output(result)
        return result


if __name__ == "__main__":
    result = YieldNIMTracker().run()
    print(json.dumps(result, indent=2))
