"""Base class shared by all credit intelligence agents."""

import json
import os
import datetime
from pathlib import Path
from typing import Any

import anthropic
import boto3
import httpx
import redshift_connector


class BaseAgent:
    def __init__(self, name: str, tier: str):
        self.name = name
        self.tier = tier
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        self.model = "claude-sonnet-4-6"
        self.thresholds = self._load_config("thresholds.json")
        self.escalation_rules = self._load_config("escalation_rules.json")
        self.run_date = datetime.date.today().isoformat()
        self.output_dir = Path(f"reports/{self.run_date}")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _load_config(self, filename: str) -> dict:
        config_path = Path(__file__).parent.parent / "config" / filename
        with open(config_path) as f:
            return json.load(f)

    def call_claude(self, system: str, user: str, max_tokens: int = 4096) -> str:
        message = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return message.content[0].text

    def save_output(self, data: Any, suffix: str = "output") -> Path:
        path = self.output_dir / f"{self.name}_{suffix}.json"
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)
        return path

    def escalate(self, rule_id: str, details: str):
        """Fire escalation alert via Slack webhook."""
        webhook = os.environ.get("SLACK_WEBHOOK_URL")
        if not webhook:
            print(f"[ESCALATION] {rule_id}: {details}")
            return
        rule = next((r for r in self.escalation_rules["rules"] if r["id"] == rule_id), None)
        severity = rule["severity"] if rule else "unknown"
        payload = {
            "text": f":rotating_light: *Credit Intelligence Escalation*",
            "attachments": [{
                "color": "danger" if severity == "critical" else "warning",
                "fields": [
                    {"title": "Agent",    "value": self.name,  "short": True},
                    {"title": "Rule",     "value": rule_id,    "short": True},
                    {"title": "Severity", "value": severity,   "short": True},
                    {"title": "Details",  "value": details,    "short": False},
                ]
            }]
        }
        httpx.post(webhook, json=payload)

    def redshift_query(self, sql: str) -> list[dict]:
        """
        Run a SQL query against Cleo's Redshift using IAM role assumption.
        Requires an active AWS SSO session:
            aws sso login --profile DataScientist-878877078763
        """
        session = boto3.Session(profile_name="DataScientist-878877078763")
        sts = session.client("sts")
        assumed = sts.assume_role(
            RoleArn="arn:aws:iam::878877078763:role/admins/exploration/DataScientist",
            RoleSessionName=f"credit-agent-{self.name}",
        )
        creds = assumed["Credentials"]
        conn = redshift_connector.connect(
            iam=True,
            host="cleo-production-redshift.cdeo52gmemam.us-east-1.redshift.amazonaws.com",
            port=5439,
            database="cleo",
            db_user="data_scientists",
            access_key_id=creds["AccessKeyId"],
            secret_access_key=creds["SecretAccessKey"],
            session_token=creds["SessionToken"],
            region="us-east-1",
        )
        cursor = conn.cursor()
        cursor.execute(sql)
        cols = [d[0] for d in cursor.description]
        rows = [dict(zip(cols, row)) for row in cursor.fetchall()]
        conn.close()
        return rows

    def run(self) -> dict:
        raise NotImplementedError
