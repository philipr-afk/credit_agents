"""
CCO Synthesis Agent — Tier-1 Orchestrator
Cadence: daily at 06:00 UTC
Inputs:  outputs from all Tier-2 agents (loaded from reports/ directory)
Output:  daily CCO brief (HTML report), escalations, weekly credit committee pack (Mondays)
"""

import json
import os
import sys
import datetime
from pathlib import Path
sys.path.append(str(__import__("pathlib").Path(__file__).parent.parent.parent))

from agents.base_agent import BaseAgent


SYSTEM_PROMPT = """You are the Chief Credit Officer of a US consumer lending business.
You synthesise intelligence from three domains — portfolio performance, regulatory compliance,
and macroeconomic trends — into a concise, actionable daily brief.

Your brief must be direct and opinionated. Do not hedge. If something is a problem, say so.
The CCO has 5 minutes to read this before their first meeting. Make every sentence count.

Always respond with valid JSON matching the schema specified in each request.
"""

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CCO Daily Brief — {date}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
          background: #0f1117; color: #e2e8f0; margin: 0; padding: 24px; }}
  h1 {{ color: #f7fafc; font-size: 1.4rem; margin-bottom: 4px; }}
  .subtitle {{ color: #718096; font-size: 0.85rem; margin-bottom: 32px; }}
  .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 32px; }}
  .card {{ background: #1a202c; border-radius: 8px; padding: 20px; border-left: 4px solid #4a5568; }}
  .card.green {{ border-left-color: #48bb78; }}
  .card.amber {{ border-left-color: #ed8936; }}
  .card.red   {{ border-left-color: #fc8181; }}
  .card h2 {{ font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.1em;
              color: #a0aec0; margin: 0 0 8px; }}
  .card .status {{ font-size: 1.5rem; font-weight: 700; margin-bottom: 8px; }}
  .card .narrative {{ font-size: 0.85rem; color: #cbd5e0; line-height: 1.5; }}
  .section {{ background: #1a202c; border-radius: 8px; padding: 24px; margin-bottom: 16px; }}
  .section h2 {{ font-size: 1rem; color: #f7fafc; margin: 0 0 16px; }}
  .metric-row {{ display: flex; justify-content: space-between; padding: 8px 0;
                 border-bottom: 1px solid #2d3748; font-size: 0.85rem; }}
  .metric-row:last-child {{ border-bottom: none; }}
  .metric-label {{ color: #a0aec0; }}
  .metric-value {{ color: #f7fafc; font-weight: 600; }}
  .flag {{ background: #2d3748; border-radius: 4px; padding: 8px 12px; margin: 4px 0;
           font-size: 0.8rem; color: #fc8181; }}
  .action {{ background: #2d3748; border-radius: 4px; padding: 8px 12px; margin: 4px 0;
             font-size: 0.8rem; color: #68d391; }}
  .footer {{ color: #4a5568; font-size: 0.75rem; text-align: center; margin-top: 32px; }}
</style>
</head>
<body>
<h1>CCO Daily Credit Brief</h1>
<p class="subtitle">{date} &nbsp;·&nbsp; Generated {generated_at}</p>

<div class="grid">
  <div class="card {portfolio_status}">
    <h2>Portfolio Performance</h2>
    <div class="status">{portfolio_emoji} {portfolio_status_label}</div>
    <div class="narrative">{portfolio_narrative}</div>
  </div>
  <div class="card {regulatory_status}">
    <h2>Regulatory & Compliance</h2>
    <div class="status">{regulatory_emoji} {regulatory_status_label}</div>
    <div class="narrative">{regulatory_narrative}</div>
  </div>
  <div class="card {macro_status}">
    <h2>Macro Credit Environment</h2>
    <div class="status">{macro_emoji} {macro_status_label}</div>
    <div class="narrative">{macro_narrative}</div>
  </div>
</div>

<div class="section">
  <h2>Key Metrics</h2>
  {metrics_html}
</div>

<div class="section">
  <h2>Active Flags</h2>
  {flags_html}
</div>

<div class="section">
  <h2>Actions Required</h2>
  {actions_html}
</div>

<div class="section">
  <h2>CCO Assessment</h2>
  <p style="line-height:1.7; color:#cbd5e0;">{cco_assessment}</p>
</div>

<p class="footer">Credit Intelligence System &nbsp;·&nbsp; claude-sonnet-4-6</p>
</body>
</html>"""

STATUS_META = {
    "green": ("green", "All Clear", "✅"),
    "amber": ("amber", "Monitor",   "⚠️"),
    "red":   ("red",   "Action",    "🚨"),
}


class CCOSynthesisAgent(BaseAgent):
    def __init__(self):
        super().__init__("cco_synthesis", "synthesis")

    def load_agent_outputs(self) -> dict:
        """Load most recent output from each Tier-2 agent."""
        reports_base = Path("reports")
        outputs = {}
        agent_names = [
            "delinquency_monitor", "vintage_cohort_analyst", "yield_nim_tracker",
            "loss_forecasting", "concentration_risk",
            "regulatory_radar", "enforcement_watcher", "policy_gap_analyser",
            "fair_lending_monitor", "model_risk_compliance",
            "economic_signal_agent", "rate_environment_agent",
            "consumer_stress_indicator", "competitive_intelligence", "bureau_trend_monitor",
        ]
        for name in agent_names:
            found = sorted(reports_base.glob(f"*/{name}_output.json"))
            if found:
                try:
                    with open(found[-1]) as f:
                        outputs[name] = json.load(f)
                except Exception:
                    pass
        return outputs

    def synthesise(self, outputs: dict) -> dict:
        return json.loads(self.call_claude(
            system=SYSTEM_PROMPT,
            user=f"""Synthesise these agent outputs into a CCO brief. Return JSON:
{{
  "portfolio_status": "green"|"amber"|"red",
  "portfolio_narrative": string (2 sentences),
  "regulatory_status": "green"|"amber"|"red",
  "regulatory_narrative": string (2 sentences),
  "macro_status": "green"|"amber"|"red",
  "macro_narrative": string (2 sentences),
  "overall_status": "green"|"amber"|"red",
  "key_metrics": [{{"label": string, "value": string}}],
  "active_flags": [string],
  "actions_required": [string],
  "cco_assessment": string (4-6 sentences, direct and opinionated),
  "autonomous_actions_taken": [string]
}}
Agent outputs: {json.dumps(outputs)}""",
            max_tokens=4096
        ))

    def render_html(self, brief: dict, date: str) -> str:
        def status_html(flags):
            return "".join(f'<div class="flag">{f}</div>' for f in flags) or '<div class="flag" style="color:#68d391">No active flags</div>'

        def actions_html(actions):
            return "".join(f'<div class="action">{a}</div>' for a in actions) or '<div class="action">No immediate actions required</div>'

        def metrics_html(metrics):
            return "".join(f'<div class="metric-row"><span class="metric-label">{m["label"]}</span><span class="metric-value">{m["value"]}</span></div>' for m in metrics)

        ps = STATUS_META.get(brief.get("portfolio_status", "green"), STATUS_META["green"])
        rs = STATUS_META.get(brief.get("regulatory_status", "green"), STATUS_META["green"])
        ms = STATUS_META.get(brief.get("macro_status", "green"), STATUS_META["green"])

        return HTML_TEMPLATE.format(
            date=date,
            generated_at=datetime.datetime.utcnow().strftime("%H:%M UTC"),
            portfolio_status=ps[0], portfolio_status_label=ps[1], portfolio_emoji=ps[2],
            portfolio_narrative=brief.get("portfolio_narrative", ""),
            regulatory_status=rs[0], regulatory_status_label=rs[1], regulatory_emoji=rs[2],
            regulatory_narrative=brief.get("regulatory_narrative", ""),
            macro_status=ms[0], macro_status_label=ms[1], macro_emoji=ms[2],
            macro_narrative=brief.get("macro_narrative", ""),
            metrics_html=metrics_html(brief.get("key_metrics", [])),
            flags_html=status_html(brief.get("active_flags", [])),
            actions_html=actions_html(brief.get("actions_required", [])),
            cco_assessment=brief.get("cco_assessment", ""),
        )

    def run(self) -> dict:
        outputs = self.load_agent_outputs()
        brief = self.synthesise(outputs)

        # Save JSON
        self.save_output(brief)

        # Render and save HTML
        date = self.run_date
        html = self.render_html(brief, date)
        html_path = self.output_dir / "cco_brief.html"
        html_path.write_text(html)
        print(f"Brief written to {html_path}")

        # Slack notification
        webhook = os.environ.get("SLACK_WEBHOOK_URL")
        if webhook:
            import httpx
            overall = brief.get("overall_status", "green")
            emoji = {"green": ":white_check_mark:", "amber": ":warning:", "red": ":rotating_light:"}[overall]
            httpx.post(webhook, json={
                "text": f"{emoji} *CCO Daily Brief — {date}*\n{brief.get('cco_assessment', '')[:300]}...\n_Full brief: reports/{date}/cco_brief.html_"
            })

        return brief


if __name__ == "__main__":
    result = CCOSynthesisAgent().run()
    print(json.dumps({k: v for k, v in result.items() if k != "cco_assessment"}, indent=2))
    print(f"\nAssessment:\n{result.get('cco_assessment', '')}")
