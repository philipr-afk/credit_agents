"""
Rate Environment Agent — Tier-2 Macro Agent
Cadence: daily
Sources: Fed Funds futures, SOFR, Treasury curve (FRED)
Output:  cost of funds outlook, hedging flag, NIM sensitivity
"""

import json
import os
import sys
import httpx
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a treasury analyst at a consumer lender. You monitor the rate environment
and assess implications for net interest margin, cost of funds, and lending economics.
Always respond with valid JSON matching the schema specified in each request.
"""

RATE_SERIES = {
    "fed_funds_rate":    "FEDFUNDS",
    "sofr":              "SOFR",
    "treasury_2y":       "DGS2",
    "treasury_10y":      "DGS10",
    "treasury_2y_10y_spread": None,  # computed
}


class RateEnvironmentAgent(BaseAgent):
    def __init__(self):
        super().__init__("rate_environment_agent", "macro")
        self.fred_key = os.environ.get("FRED_API_KEY", "")

    def fetch_fred(self, series_id: str) -> list[dict]:
        if not self.fred_key:
            return [{"error": "FRED_API_KEY not set"}]
        try:
            resp = httpx.get(
                "https://api.stlouisfed.org/fred/series/observations",
                params={"series_id": series_id, "api_key": self.fred_key,
                        "file_type": "json", "sort_order": "desc", "limit": 30},
                timeout=15,
            )
            obs = resp.json().get("observations", [])
            return [{"date": o["date"], "value": o["value"]} for o in obs if o["value"] != "."]
        except Exception as e:
            return [{"error": str(e)}]

    def run(self) -> dict:
        data = {k: self.fetch_fred(v) for k, v in RATE_SERIES.items() if v}

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Analyse the current rate environment and return JSON with this schema:
{{
  "current_rates": {{
    "fed_funds": float,
    "sofr": float,
    "treasury_2y": float,
    "treasury_10y": float,
    "yield_curve_slope_bps": float
  }},
  "rate_direction_3m": "rising" | "flat" | "falling",
  "rate_direction_12m": "rising" | "flat" | "falling",
  "yield_curve_shape": "normal" | "flat" | "inverted",
  "cost_of_funds_outlook": "increasing" | "stable" | "decreasing",
  "nim_pressure": "expanding" | "stable" | "compressing",
  "hedging_flag": bool,
  "hedging_rationale": string | null,
  "status": "green" | "amber" | "red",
  "narrative": string (2-3 sentences)
}}
Data: {json.dumps(data)}"""
        )

        result = json.loads(analysis)
        self.save_output(result)
        return result


if __name__ == "__main__":
    result = RateEnvironmentAgent().run()
    print(json.dumps(result, indent=2))
