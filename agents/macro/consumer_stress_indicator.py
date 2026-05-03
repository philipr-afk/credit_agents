"""
Consumer Stress Indicator — Tier-2 Macro Agent
Cadence: weekly (Wednesdays)
Sources: CFPB complaint DB, Google Trends (financial distress keywords), PACER bankruptcy filings
Output:  forward-looking composite consumer stress score (0-100)
"""

import json
import sys
import httpx
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a consumer credit strategist. You synthesise forward-looking signals
of consumer financial stress before they appear in traditional delinquency data.
The composite stress score (0-100) should be higher when consumers are more stressed.
Historical baseline: 50 = normal conditions. 65+ = elevated. 80+ = crisis.
Always respond with valid JSON matching the schema specified in each request.
"""


class ConsumerStressIndicator(BaseAgent):
    def __init__(self):
        super().__init__("consumer_stress_indicator", "macro")

    def fetch_cfpb_complaints(self) -> dict:
        """Pull recent complaint volumes from CFPB public API."""
        try:
            resp = httpx.get(
                "https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/",
                params={"size": 0, "date_received_min": "2024-01-01"},
                timeout=15,
            )
            data = resp.json()
            return {"total_complaints": data.get("hits", {}).get("total", 0)}
        except Exception as e:
            return {"error": str(e)}

    def fetch_bankruptcy_trends(self) -> dict:
        """
        PACER requires auth. Replace with ABI (American Bankruptcy Institute) data
        or US Courts bankruptcy statistics: https://www.uscourts.gov/statistics-reports
        """
        return {"note": "Connect to ABI or US Courts bankruptcy statistics API"}

    def run(self) -> dict:
        complaints = self.fetch_cfpb_complaints()
        bankruptcy = self.fetch_bankruptcy_trends()
        thresholds = self.thresholds["macro"]

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Synthesise these consumer stress signals into a composite score.
Return JSON with this schema:
{{
  "composite_stress_score": int (0-100),
  "component_scores": {{
    "complaint_volume":   int (0-100),
    "bankruptcy_trend":   int (0-100),
    "search_trends":      int (0-100),
    "payment_distress":   int (0-100)
  }},
  "score_direction": "rising" | "stable" | "falling",
  "leading_indicators": [string],
  "at_risk_segments": [string],
  "status": "green" | "amber" | "red",
  "narrative": string (3-4 sentences, focus on 30-90 day forward outlook)
}}

Thresholds: warn={thresholds['consumer_stress_score_warn']}, critical={thresholds['consumer_stress_score_critical']}
CFPB complaints: {json.dumps(complaints)}
Bankruptcy data: {json.dumps(bankruptcy)}"""
        )

        result = json.loads(analysis)
        self.save_output(result)
        return result


if __name__ == "__main__":
    result = ConsumerStressIndicator().run()
    print(json.dumps(result, indent=2))
