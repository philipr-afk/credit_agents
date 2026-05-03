"""
Loss Forecasting Agent — Tier-2 Portfolio Agent
Cadence: weekly (Mondays)
Sources: historical loss data + macro overlay from macro agents
Output:  3/6/12-month expected loss, CECL reserve adequacy assessment
"""

import json
import sys
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a credit risk modelling expert responsible for CECL and expected loss forecasting
at a US consumer lender. You blend statistical loss trends with macroeconomic overlays.
Always respond with valid JSON matching the schema specified in each request.
Be conservative when macro signals are deteriorating.
"""


class LossForecasting(BaseAgent):
    def __init__(self):
        super().__init__("loss_forecasting", "portfolio")

    def fetch_data(self) -> dict:
        """Replace with real query. Macro overlay loaded from macro agent outputs."""
        return {
            "as_of": self.run_date,
            "current_reserve_balance":   0.0,
            "outstanding_portfolio":     0.0,
            "trailing_12m_ncl_rate":     0.0,
            "macro_overlay": {
                "unemployment_rate":     0.0,
                "consumer_stress_score": 0,
                "real_wage_growth":      0.0,
            },
            "historical_loss_rates": []
        }

    def run(self) -> dict:
        raw = self.fetch_data()
        reserve_min = self.thresholds["portfolio"]["loss"]["reserve_coverage_min"]

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Produce a loss forecast and CECL assessment. Return JSON with this schema:
{{
  "forecast_3m_ncl_rate": float,
  "forecast_6m_ncl_rate": float,
  "forecast_12m_ncl_rate": float,
  "required_reserve_rate": float,
  "current_reserve_rate":  float,
  "reserve_coverage_ratio": float,
  "reserve_adequacy": "adequate" | "borderline" | "deficient",
  "macro_adjustment_direction": "tightening" | "neutral" | "easing",
  "status": "green" | "amber" | "red",
  "recommended_action": string,
  "narrative": string (3-4 sentences)
}}

Minimum reserve coverage ratio: {reserve_min}
Flag "deficient" if coverage ratio falls below this threshold.
Data: {json.dumps(raw)}"""
        )

        result = json.loads(analysis)

        if result.get("reserve_adequacy") in ("deficient", "borderline"):
            self.escalate(
                "reserve_inadequacy",
                f"CECL reserve coverage: {result.get('reserve_coverage_ratio', 0):.2f}x — minimum {reserve_min}x. Action: {result.get('recommended_action', '')}"
            )

        self.save_output(result)
        return result


if __name__ == "__main__":
    result = LossForecasting().run()
    print(json.dumps(result, indent=2))
