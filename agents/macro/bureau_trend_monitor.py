"""
Bureau Trend Monitor — Tier-2 Macro Agent
Cadence: monthly (5th of month, after bureau reports release)
Sources: Fed G.19, NY Fed Consumer Credit Panel, TransUnion/Equifax industry reports
Output:  revolving/installment credit growth, delinquency trends by segment
"""

import json
import os
import sys
import httpx
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a consumer credit market analyst. You interpret industry-level credit
bureau data to identify market-wide delinquency trends, credit supply changes, and segment dynamics.
Position our portfolio relative to industry benchmarks.
Always respond with valid JSON matching the schema specified in each request.
"""


class BureauTrendMonitor(BaseAgent):
    def __init__(self):
        super().__init__("bureau_trend_monitor", "macro")
        self.fred_key = os.environ.get("FRED_API_KEY", "")

    def fetch_consumer_credit(self) -> dict:
        """Fed G.19 — total consumer credit outstanding."""
        if not self.fred_key:
            return {"error": "FRED_API_KEY not set"}
        try:
            resp = httpx.get(
                "https://api.stlouisfed.org/fred/series/observations",
                params={"series_id": "TOTALSL", "api_key": self.fred_key,
                        "file_type": "json", "sort_order": "desc", "limit": 13},
                timeout=15,
            )
            obs = resp.json().get("observations", [])
            return {"total_consumer_credit": [{"date": o["date"], "value": o["value"]}
                                               for o in obs if o["value"] != "."]}
        except Exception as e:
            return {"error": str(e)}

    def fetch_revolving_credit(self) -> dict:
        if not self.fred_key:
            return {"error": "FRED_API_KEY not set"}
        try:
            resp = httpx.get(
                "https://api.stlouisfed.org/fred/series/observations",
                params={"series_id": "REVOLSL", "api_key": self.fred_key,
                        "file_type": "json", "sort_order": "desc", "limit": 13},
                timeout=15,
            )
            obs = resp.json().get("observations", [])
            return {"revolving_credit": [{"date": o["date"], "value": o["value"]}
                                          for o in obs if o["value"] != "."]}
        except Exception as e:
            return {"error": str(e)}

    def run(self) -> dict:
        consumer_credit = self.fetch_consumer_credit()
        revolving = self.fetch_revolving_credit()

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Analyse these consumer credit market trends. Return JSON with this schema:
{{
  "total_consumer_credit_yoy_growth": float,
  "revolving_credit_yoy_growth": float,
  "installment_credit_yoy_growth": float,
  "industry_delinquency_trend": "improving" | "stable" | "deteriorating",
  "credit_supply": "expanding" | "stable" | "contracting",
  "key_segment_trends": [
    {{"segment": string, "trend": string, "implication": string}}
  ],
  "benchmark_vs_industry": string,
  "market_cycle_position": "early_expansion" | "mid_cycle" | "late_cycle" | "contraction",
  "status": "green" | "amber" | "red",
  "narrative": string (3-4 sentences with strategic implications)
}}

Data:
Consumer credit: {json.dumps(consumer_credit)}
Revolving credit: {json.dumps(revolving)}"""
        )

        result = json.loads(analysis)
        self.save_output(result)
        return result


if __name__ == "__main__":
    result = BureauTrendMonitor().run()
    print(json.dumps(result, indent=2))
