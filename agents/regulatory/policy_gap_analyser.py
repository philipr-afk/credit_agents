"""
Policy Gap Analyser — Tier-2 Regulatory Agent
Cadence: weekly (Tuesdays)
Sources: internal policy documents (ingested) + outputs from regulatory_radar
Output:  diff between current internal policy and incoming regulations, gap severity
"""

import json
import sys
from pathlib import Path
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are a compliance policy analyst. You compare internal lending policies
against new regulatory requirements and identify specific gaps that require remediation.
Be specific: vague gaps are useless. Name the exact policy section and the exact requirement.
Always respond with valid JSON matching the schema specified in each request.
"""


class PolicyGapAnalyser(BaseAgent):
    def __init__(self):
        super().__init__("policy_gap_analyser", "regulatory")

    def load_policy_docs(self) -> list[dict]:
        """
        Load internal policy documents from a designated folder.
        In production: pull from a document store (S3, Confluence, SharePoint).
        """
        policy_dir = Path("policy_docs")
        if not policy_dir.exists():
            return [{"note": "No policy_docs/ directory found. Add policy PDFs/MDs here."}]
        docs = []
        for f in policy_dir.glob("*.md"):
            docs.append({"filename": f.name, "content": f.read_text()[:4000]})
        return docs

    def load_recent_regulatory_items(self) -> list[dict]:
        """Load outputs from regulatory_radar for the current week."""
        reports_dir = Path("reports")
        items = []
        for report_file in sorted(reports_dir.glob("*/regulatory_radar_output.json"))[-7:]:
            try:
                with open(report_file) as f:
                    data = json.load(f)
                    items.extend(data.get("high_impact_items", []))
            except Exception:
                pass
        return items

    def run(self) -> dict:
        policy_docs = self.load_policy_docs()
        regulatory_items = self.load_recent_regulatory_items()

        analysis = self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Compare our internal policies against new regulatory requirements.
Return JSON with this schema:
{{
  "gaps": [
    {{
      "gap_id": string,
      "policy_section": string,
      "regulatory_requirement": string,
      "regulatory_source": string,
      "gap_description": string,
      "severity": "critical" | "high" | "medium" | "low",
      "remediation": string,
      "deadline": string | null
    }}
  ],
  "compliant_areas": [string],
  "total_gaps": int,
  "critical_gaps": int,
  "status": "green" | "amber" | "red",
  "narrative": string (3-4 sentences)
}}

Internal policies: {json.dumps(policy_docs)}
New regulatory items this week: {json.dumps(regulatory_items[:5])}""",
            max_tokens=8192
        )

        result = json.loads(analysis)

        critical_gaps = [g for g in result.get("gaps", []) if g.get("severity") == "critical"]
        if critical_gaps:
            self.escalate(
                "named_enforcement_action",
                f"{len(critical_gaps)} critical policy gaps identified: {', '.join(g['gap_id'] for g in critical_gaps)}"
            )

        self.save_output(result)
        return result


if __name__ == "__main__":
    result = PolicyGapAnalyser().run()
    print(json.dumps(result, indent=2))
