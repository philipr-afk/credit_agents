"""
Economic Signal Agent — Tier-2 Macro Agent
Cadence: weekly (Mondays)
Sources: BLS (unemployment, wages), BEA (PCE), Fed FRED API
Output:  macro scorecard — unemployment direction, real wage growth, savings rate
"""

import json
import os
import sys
import httpx
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a macroeconomic analyst at a consumer lender. You translate
broad economic signals into credit risk implications — specifically: will consumers
be more or less able to repay loans over the next 3-12 months?
Always respond with valid JSON matching the schema specified in each request.
"""

FRED_BASE = "https://api.stlouisfed.org/fred/series/observations"

SERIES = {
    "unemployment_rate":    "UNRATE",
    "real_wage_growth":     "AHETPI",
    "personal_savings_rate":"PSAVERT",
    "pce_yoy":              "PCEPI",
    "credit_card_del_rate": "DRCCLACBS",
}


class EconomicSignalAgent(BaseAgent):
    def __init__(self):
        super().__init__("economic_signal_agent", "macro")
        self.fred_key = os.environ.get("FRED_API_KEY", "")

    def fetch_series(self, series_id: str, limit: int = 13) -> list[dict]:
        if not self.fred_key:
            return [{"error": "FRED_API_KEY not set"}]
        try:
            resp = httpx.get(
                FRED_BASE,
                params={
                    "series_id": series_id,
                    "api_key": self.fred_key,
                    "file_type": "json",
                    "sort_order": "desc",
                    "limit": limit,
                },
                timeout=15,
            )
            obs = resp.json().get("observations", [])
            return [{"date": o["date"], "value": o["value"]} for o in obs if o["value"] != "."]
        except Exception as e:
            return [{"error": str(e)}]

    def run(self) -> dict:
        data = {name: self.fetch_series(sid) for name, sid in SERIES.items()}
        thresholds = self.thresholds["macro"]

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Analyse these macro time series and produce a credit risk scorecard.
Return JSON with this schema:
{{
  "current_values": {{
    "unemployment_rate": float,
    "real_wage_growth_yoy": float,
    "personal_savings_rate": float,
    "pce_inflation_yoy": float
  }},
  "trends": {{
    "unemployment": "improving" | "stable" | "deteriorating",
    "real_wages":   "improving" | "stable" | "deteriorating",
    "savings":      "improving" | "stable" | "deteriorating"
  }},
  "macro_overlay_direction": "easing" | "neutral" | "tightening",
  "macro_overlay_multiplier": float (0.8 to 1.3, applied to base loss forecast),
  "consumer_headwinds": [string],
  "consumer_tailwinds": [string],
  "status": "green" | "amber" | "red",
  "narrative": string (3-4 sentences with credit implications)
}}

Warn thresholds: unemployment>{thresholds['unemployment_rate_warn']}, real_wage_growth<{thresholds['real_wage_growth_floor']}
Data: {json.dumps(data)}"""
        )

        result = json.loads(analysis)
        self.save_output(result)
        return result


if __name__ == "__main__":
    result = EconomicSignalAgent().run()
    print(json.dumps(result, indent=2))
