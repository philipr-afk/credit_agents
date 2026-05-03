"""
Enforcement Action Watcher — Tier-2 Regulatory Agent
Cadence: daily
Sources: CFPB enforcement database, news feeds, PACER (court filings)
Output:  peer lender enforcement actions mapped to own book exposures
"""

import json
import sys
import httpx
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a regulatory enforcement analyst at a US consumer lender.
You monitor enforcement actions against peer firms and assess whether our practices are analogous.
Be direct about risk: if a peer was cited for something we also do, say so clearly.
Always respond with valid JSON matching the schema specified in each request.
"""


class EnforcementWatcher(BaseAgent):
    def __init__(self):
        super().__init__("enforcement_watcher", "regulatory")

    def fetch_cfpb_actions(self) -> list[dict]:
        """
        CFPB enforcement actions are publicly listed.
        Replace with a scraper or legal data API (e.g. LexisNexis, Westlaw).
        """
        try:
            resp = httpx.get(
                "https://www.consumerfinance.gov/enforcement/actions/",
                timeout=15,
                headers={"User-Agent": "CreditIntelligenceBot/1.0"},
            )
            # In production: parse HTML or use structured data feed
            return [{"source": "cfpb", "raw_html_length": len(resp.text)}]
        except Exception as e:
            return [{"error": str(e)}]

    def run(self) -> dict:
        actions = self.fetch_cfpb_actions()

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Review these enforcement actions from the last 48 hours. Return JSON with this schema:
{{
  "actions_reviewed": int,
  "material_actions": [
    {{
      "respondent": string,
      "regulator": string,
      "date": string,
      "violation_type": string,
      "penalty_usd": number | null,
      "key_facts": [string],
      "analogous_to_our_practices": bool,
      "our_exposure_assessment": string,
      "recommended_review": string
    }}
  ],
  "patterns_across_actions": string,
  "status": "green" | "amber" | "red",
  "narrative": string (2-3 sentences)
}}

Our business: US consumer installment lending, online origination, automated underwriting.
Actions data: {json.dumps(actions)}"""
        )

        result = json.loads(analysis)
        self.save_output(result)
        return result


if __name__ == "__main__":
    result = EnforcementWatcher().run()
    print(json.dumps(result, indent=2))
