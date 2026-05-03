"""
Fair Lending Monitor — Tier-2 Regulatory Agent
Cadence: monthly (1st of month)
Sources: origination data + demographic proxies (census tract, surname analysis)
Output:  HMDA-style disparate impact analysis, ECOA exposure scoring
"""

import json
import sys
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a fair lending compliance expert with deep knowledge of ECOA, FHA, and HMDA.
You assess disparate impact and disparate treatment risks in lending decisions.
The 80% rule (four-fifths rule) is the primary disparate impact threshold.
Always respond with valid JSON matching the schema specified in each request.
"""


class FairLendingMonitor(BaseAgent):
    def __init__(self):
        super().__init__("fair_lending_monitor", "regulatory")

    def fetch_data(self) -> dict:
        """
        Replace with real origination data query.
        Approval rates, pricing, and loss rates by protected-class proxy.
        """
        return {
            "as_of": self.run_date,
            "period": "last_30_days",
            "approval_rates": {
                "overall": 0.0,
                "by_race_proxy":   {},   # {"white": 0.68, "black": 0.52, ...}
                "by_gender_proxy": {},
                "by_age_band":     {},
            },
            "pricing": {
                "mean_apr_by_race_proxy":   {},
                "mean_apr_by_gender_proxy": {},
            },
            "geographic": {
                "approval_by_majority_minority_tract": {}
            }
        }

    def run(self) -> dict:
        raw = self.fetch_data()
        di_threshold = self.thresholds["regulatory"]["disparate_impact_ratio_warn"]

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Perform a fair lending disparate impact analysis. Return JSON with this schema:
{{
  "approval_rate_disparities": [
    {{
      "protected_class": string,
      "reference_group": string,
      "reference_rate": float,
      "protected_rate": float,
      "disparate_impact_ratio": float,
      "passes_80pct_rule": bool,
      "severity": "ok" | "warn" | "critical"
    }}
  ],
  "pricing_disparities": [
    {{
      "protected_class": string,
      "mean_apr_gap_bps": float,
      "statistical_significance": "significant" | "not_significant" | "unknown"
    }}
  ],
  "redlining_indicators": [string],
  "ecoa_risk_score": int (1-10),
  "status": "green" | "amber" | "red",
  "recommended_actions": [string],
  "narrative": string (3-4 sentences)
}}

80% rule threshold: {di_threshold}. Flag anything below this.
Data: {json.dumps(raw)}"""
        )

        result = json.loads(analysis)

        if result.get("ecoa_risk_score", 0) >= 7:
            self.escalate(
                "disparate_impact",
                f"ECOA risk score {result['ecoa_risk_score']}/10. {result.get('narrative', '')}"
            )

        self.save_output(result)
        return result


if __name__ == "__main__":
    result = FairLendingMonitor().run()
    print(json.dumps(result, indent=2))
