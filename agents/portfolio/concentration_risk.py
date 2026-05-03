"""
Concentration Risk Monitor — Tier-2 Portfolio Agent
Cadence: weekly (Wednesdays)
Sources: portfolio DB
Output:  geographic, product, channel, employer concentration flags
"""

import json
import sys
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a credit risk officer focused on portfolio concentration and tail risk.
You identify dangerous over-exposure to single geographies, employers, channels, or products.
Always respond with valid JSON matching the schema specified in each request.
"""


class ConcentrationRisk(BaseAgent):
    def __init__(self):
        super().__init__("concentration_risk", "portfolio")

    def fetch_data(self) -> dict:
        """Replace with real portfolio query."""
        return {
            "as_of": self.run_date,
            "by_state":    [],   # [{"state": "CA", "share": 0.18}, ...]
            "by_channel":  [],   # [{"channel": "direct_mail", "share": 0.35}, ...]
            "by_employer": [],   # [{"employer": "ACME Corp", "share": 0.03}, ...]
            "by_product":  [],   # [{"product": "personal_loan_24m", "share": 0.45}, ...]
        }

    def run(self) -> dict:
        raw = self.fetch_data()
        t = self.thresholds["portfolio"]["concentration"]

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Analyse portfolio concentration and return JSON with this schema:
{{
  "breaches": [
    {{"dimension": string, "segment": string, "share": float, "threshold": float, "severity": "warn" | "critical"}}
  ],
  "top_geographic_exposure": [{{"state": string, "share": float}}],
  "top_employer_exposure": [{{"employer": string, "share": float}}],
  "hhi_by_state": float,
  "status": "green" | "amber" | "red",
  "narrative": string (2-3 sentences)
}}

Thresholds: single_state_max={t['single_state_max']}, single_employer_max={t['single_employer_max']}, single_channel_max={t['single_channel_max']}
Data: {json.dumps(raw)}"""
        )

        result = json.loads(analysis)
        self.save_output(result)
        return result


if __name__ == "__main__":
    result = ConcentrationRisk().run()
    print(json.dumps(result, indent=2))
