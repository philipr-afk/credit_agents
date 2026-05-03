"""
Model Risk Compliance Agent — Tier-2 Regulatory Agent
Cadence: quarterly
Sources: model inventory, SR 11-7 validation schedule, model documentation
Output:  validation status, champion/challenger schedules, documentation gaps
"""

import json
import sys
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a model risk management officer with deep knowledge of SR 11-7 / OCC 2011-12.
You assess whether each model meets validation, documentation, and governance requirements.
Expired validations are hard failures — flag them immediately regardless of other context.
Always respond with valid JSON matching the schema specified in each request.
"""


class ModelRiskCompliance(BaseAgent):
    def __init__(self):
        super().__init__("model_risk_compliance", "regulatory")

    def load_model_inventory(self) -> list[dict]:
        """
        Replace with real model inventory query (typically a spreadsheet or MRMS database).
        """
        return [
            # {
            #   "model_id": "MDL-001",
            #   "name": "Application Scorecard v3",
            #   "owner": "Credit Risk",
            #   "last_validated": "2024-01-15",
            #   "validation_frequency_months": 12,
            #   "in_production": True,
            #   "has_champion_challenger": False,
            #   "documentation_complete": True,
            #   "materiality": "high"
            # }
        ]

    def run(self) -> dict:
        models = self.load_model_inventory()

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Review the model inventory for SR 11-7 compliance. Return JSON with this schema:
{{
  "models_reviewed": int,
  "expired_validations": [
    {{
      "model_id": string,
      "model_name": string,
      "last_validated": string,
      "days_overdue": int,
      "materiality": string
    }}
  ],
  "upcoming_validations_90d": [
    {{"model_id": string, "name": string, "due_date": string}}
  ],
  "documentation_gaps": [
    {{"model_id": string, "gap": string}}
  ],
  "missing_champion_challenger": [string],
  "overall_compliance_score": int (0-100),
  "status": "green" | "amber" | "red",
  "narrative": string (3-4 sentences)
}}

Today: {self.run_date}
Model inventory: {json.dumps(models)}"""
        )

        result = json.loads(analysis)

        if result.get("expired_validations"):
            expired = result["expired_validations"]
            self.escalate(
                "expired_model_validation",
                f"{len(expired)} models with expired validations: {', '.join(m['model_id'] for m in expired)}"
            )

        self.save_output(result)
        return result


if __name__ == "__main__":
    result = ModelRiskCompliance().run()
    print(json.dumps(result, indent=2))
