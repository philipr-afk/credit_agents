# Agentic Credit Intelligence System

A three-tier autonomous agent system for US consumer lending, covering portfolio performance, regulatory compliance, and macro credit intelligence.

## Architecture

```
CCO Synthesis Agent  (daily at 06:00 UTC)
├── Portfolio Performance Agent
│   ├── delinquency_monitor.py        hourly
│   ├── vintage_cohort_analyst.py     daily
│   ├── yield_nim_tracker.py          daily
│   ├── loss_forecasting.py           weekly
│   └── concentration_risk.py         weekly
├── Regulatory & Compliance Agent
│   ├── regulatory_radar.py           daily
│   ├── enforcement_watcher.py        daily
│   ├── policy_gap_analyser.py        weekly
│   ├── fair_lending_monitor.py       monthly
│   └── model_risk_compliance.py      quarterly
└── Macro Credit Intelligence Agent
    ├── bureau_trend_monitor.py       monthly
    ├── economic_signal_agent.py      weekly
    ├── competitive_intelligence.py   weekly
    ├── consumer_stress_indicator.py  weekly
    └── rate_environment_agent.py     daily
```

## Setup

```bash
pip install anthropic httpx pandas python-dotenv
cp .env.example .env   # fill in your credentials
```

## Environment Variables

```
ANTHROPIC_API_KEY=
REDSHIFT_HOST=
REDSHIFT_DB=
REDSHIFT_USER=
REDSHIFT_PASSWORD=
FRED_API_KEY=          # https://fred.stlouisfed.org/docs/api/api_key.html
SLACK_WEBHOOK_URL=     # for escalation alerts
GITHUB_TOKEN=          # for pushing reports
```

## Running Agents

Each agent can run standalone:

```bash
python agents/portfolio/delinquency_monitor.py
python agents/regulatory/regulatory_radar.py
python agents/macro/economic_signal_agent.py
```

Or run the full synthesis:

```bash
python agents/cco_synthesis/agent.py
```

## Output

- **Daily brief**: `reports/YYYY-MM-DD/cco_brief.html`
- **Escalations**: Slack webhook + stdout
- **Data snapshots**: `reports/YYYY-MM-DD/<agent_name>.json`

## Human-in-the-Loop Gates

| Tier | Action |
|---|---|
| Auto-execute | Scorecard cutoff tighten ≤5pts, report generation, data pulls |
| Draft + approve | Reserve adjustments, comment letters, remediation tickets |
| Immediate escalation | 90+ DPD >20% MoM spike, named enforcement action, expired model |
