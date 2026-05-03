"""
Vintage Cohort Analyst — Tier-2 Portfolio Agent
Cadence: daily
Sources: loan origination DB (Redshift)
Output:  vintage loss curves vs forecast, early warning on new cohorts
"""

import json
import sys
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a credit portfolio analytics expert specialising in vintage cohort analysis.
You identify early warning signals in loss curve deviations before they become material.
Always respond with valid JSON matching the schema specified in each request.
"""


class VintageCohortAnalyst(BaseAgent):
    def __init__(self):
        super().__init__("vintage_cohort_analyst", "portfolio")

    def fetch_data(self) -> dict:
        """
        Replace with real Redshift query.
        Returns monthly vintage cohorts with actual vs forecast cumulative loss rates.
        """
        return {
            "as_of": self.run_date,
            "vintages": [
                # {"vintage": "2024-01", "mob": 12, "actual_cum_loss_rate": 0.04, "forecast_cum_loss_rate": 0.038},
            ]
        }

    def run(self) -> dict:
        raw = self.fetch_data()
        deviation_threshold = self.thresholds["portfolio"]["loss"]["vintage_deviation_warn"]

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Analyse these vintage cohorts and return JSON with this schema:
{{
  "cohorts_analysed": int,
  "worst_deviation_vintage": string,
  "worst_deviation_pct": float,
  "early_warning_vintages": [
    {{"vintage": string, "mob": int, "actual": float, "forecast": float, "deviation_pct": float}}
  ],
  "on_track_vintages": [string],
  "status": "green" | "amber" | "red",
  "narrative": string (3-4 sentences, highlight any structural trend across cohorts)
}}

Flag any vintage where actual exceeds forecast by more than {deviation_threshold:.0%}.
Data: {json.dumps(raw)}"""
        )

        result = json.loads(analysis)
        self.save_output(result)
        return result


if __name__ == "__main__":
    result = VintageCohortAnalyst().run()
    print(json.dumps(result, indent=2))
