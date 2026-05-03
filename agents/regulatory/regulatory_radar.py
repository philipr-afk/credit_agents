"""
Regulatory Radar — Tier-2 Regulatory Agent
Cadence: daily
Sources: CFPB, OCC, FDIC RSS feeds, Federal Register API, state AG offices
Output:  new rules, comment periods, enforcement actions — summarised and impact-scored
"""

import json
import sys
import httpx
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a regulatory affairs specialist at a US consumer lending firm.
You monitor federal and state regulators and assess the business impact of new rules and guidance.
Score regulatory items 1-10 for impact (10 = existential threat, 1 = minor/irrelevant).
Always respond with valid JSON matching the schema specified in each request.
"""

REGULATORY_SOURCES = [
    "https://www.consumerfinance.gov/rules-policy/",
    "https://www.occ.gov/news-issuances/",
    "https://www.fdic.gov/news/press-releases/",
    "https://www.federalregister.gov/api/v1/articles?per_page=20&order=newest&fields[]=title&fields[]=abstract&fields[]=publication_date&fields[]=type&fields[]=agencies",
]


class RegulatoryRadar(BaseAgent):
    def __init__(self):
        super().__init__("regulatory_radar", "regulatory")

    def fetch_federal_register(self) -> list[dict]:
        """Pull latest items from Federal Register API, filtered to financial regulation."""
        try:
            resp = httpx.get(
                "https://www.federalregister.gov/api/v1/articles",
                params={
                    "per_page": 20,
                    "order": "newest",
                    "fields[]": ["title", "abstract", "publication_date", "type", "agencies"],
                    "conditions[agencies][]": ["consumer-financial-protection-bureau",
                                               "office-of-the-comptroller-of-the-currency",
                                               "federal-deposit-insurance-corporation"],
                },
                timeout=15,
            )
            return resp.json().get("results", [])
        except Exception as e:
            return [{"error": str(e)}]

    def fetch_cfpb_enforcement(self) -> list[dict]:
        """Pull recent CFPB enforcement actions via public API."""
        try:
            resp = httpx.get(
                "https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/",
                params={"size": 0},
                timeout=10,
            )
            # Real implementation: scrape enforcement action pages or use a legal data API
            return []
        except Exception:
            return []

    def run(self) -> dict:
        fr_items = self.fetch_federal_register()
        escalation_threshold = self.thresholds["regulatory"]["impact_score_escalate"]

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Review these regulatory items from the last 24 hours. Return JSON with this schema:
{{
  "items_reviewed": int,
  "high_impact_items": [
    {{
      "title": string,
      "source": string,
      "date": string,
      "type": "rule" | "guidance" | "enforcement" | "proposal" | "comment_period",
      "impact_score": int (1-10),
      "affected_areas": [string],
      "summary": string (2 sentences),
      "action_required": string
    }}
  ],
  "open_comment_periods": [{{"title": string, "deadline": string}}],
  "status": "green" | "amber" | "red",
  "narrative": string (2-3 sentences)
}}

Escalate threshold: impact_score >= {escalation_threshold}
Focus areas: consumer lending, FCRA, ECOA, TILA, UDAAP, state usury, data privacy.
Items: {json.dumps(fr_items[:10])}"""
        )

        result = json.loads(analysis)

        for item in result.get("high_impact_items", []):
            if item.get("impact_score", 0) >= escalation_threshold:
                self.escalate(
                    "named_enforcement_action" if item.get("type") == "enforcement" else "regulatory_radar",
                    f"{item['title']} — impact score {item['impact_score']}/10. {item['summary']}"
                )

        self.save_output(result)
        return result


if __name__ == "__main__":
    result = RegulatoryRadar().run()
    print(json.dumps(result, indent=2))
