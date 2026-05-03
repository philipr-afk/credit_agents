"""
Competitive Intelligence Agent — Tier-2 Macro Agent
Cadence: weekly (Tuesdays)
Sources: earnings call transcripts, peer lender investor presentations, press releases
Output:  credit tightening/loosening moves at competitors, pricing trends
"""

import json
import sys
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a competitive intelligence analyst at a consumer lender.
You extract credit strategy signals from public disclosures of peer firms.
Focus on: underwriting changes, pricing moves, volume guidance, loss commentary, and macro outlook.
Always respond with valid JSON matching the schema specified in each request.
"""

PEER_FIRMS = [
    "LendingClub", "SoFi", "Upstart", "OneMain Financial",
    "Avant", "Prosper", "Best Egg", "Marlin Business Services",
]


class CompetitiveIntelligence(BaseAgent):
    def __init__(self):
        super().__init__("competitive_intelligence", "macro")

    def fetch_recent_disclosures(self) -> list[dict]:
        """
        In production: connect to an earnings call transcript API
        (e.g. Seeking Alpha, The Motley Fool, Refinitiv Eikon, Bloomberg).
        Free option: scrape SEC EDGAR for 8-K filings.
        """
        return [
            {"source": "placeholder", "note": "Connect to earnings transcript API or SEC EDGAR 8-K feed"}
        ]

    def run(self) -> dict:
        disclosures = self.fetch_recent_disclosures()

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Analyse these peer disclosures and return JSON with this schema:
{{
  "peer_signals": [
    {{
      "firm": string,
      "disclosure_type": "earnings" | "8k" | "press_release" | "investor_day",
      "date": string,
      "credit_stance": "tightening" | "neutral" | "loosening",
      "key_quotes": [string],
      "pricing_moves": string | null,
      "volume_guidance": string | null,
      "loss_commentary": string | null
    }}
  ],
  "industry_credit_direction": "tightening" | "neutral" | "loosening",
  "pricing_trend": "rising" | "stable" | "falling",
  "competitive_opportunities": [string],
  "competitive_threats": [string],
  "status": "green" | "amber" | "red",
  "narrative": string (3-4 sentences — what should we do in response?)
}}

Peer firms to watch: {PEER_FIRMS}
Disclosures: {json.dumps(disclosures)}"""
        )

        result = json.loads(analysis)
        self.save_output(result)
        return result


if __name__ == "__main__":
    result = CompetitiveIntelligence().run()
    print(json.dumps(result, indent=2))
