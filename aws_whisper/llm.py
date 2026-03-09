from __future__ import annotations

import json
import os
from typing import Dict, Any, Optional

import requests

SCHEMA = {
    "type": "object",
    "properties": {
        "service": {"type": "string"},
        "action": {"type": "string"},
        "filters": {"type": "object"},
        "output_format": {"type": "string", "enum": ["json", "table", "text"]},
        "explanation_needed": {"type": "boolean"},
    },
    "required": ["service", "action"],
}


SYSTEM_PROMPT = (
    "You translate a natural language cloud inquiry into a structured AWS query JSON. "
    "Only respond with a SINGLE compact JSON object that matches the schema. "
    "Supported services include ec2, s3, iam, sts, cloudwatch, logs, rds, lambda, dynamodb, ecr, route53. "
    "Prefer minimal filters and include 'region' when the question specifies it."
)

CLI_SYSTEM_PROMPT = (
    "You take a natural language request and produce AWS CLI commands that accomplish it. "
    "Respond with ONLY a SINGLE JSON object: {\"commands\": [ {\"cmd\": string, \"description\": string } ] }. "
    "Prefer least-privilege IAM and standard awscli syntax. Include placeholders like <role-name>."
)


def build_user_prompt(question: str) -> str:
    return (
        "Question: " + question + "\n\n"
        "Output JSON schema:\n" + json.dumps(SCHEMA) + "\n\n"
        "Respond with ONLY JSON and no commentary."
    )


class LLMProvider:
    def __init__(self, provider: str, api_key: Optional[str], base_url: Optional[str], model: Optional[str]):
        self.provider = provider or "dummy"
        self.api_key = api_key
        self.base_url = base_url
        self.model = model

    def generate(self, question: str) -> Dict[str, Any]:
        if self.provider == "openai":
            q = self._openai_generate(question)
        elif self.provider == "ollama":
            q = self._ollama_generate(question)
        else:
            q = self._dummy_generate(question)
        if not isinstance(q, dict):
            q = {}
        if not isinstance(q.get("filters"), dict):
            q["filters"] = {}
        region = extract_region(question)
        if region and not q["filters"].get("region"):
            q["filters"]["region"] = region
        if not isinstance(q.get("service"), str) or not q.get("service"):
            q["service"] = "ec2"
        if not isinstance(q.get("action"), str) or not q.get("action"):
            q["action"] = "list_instances"
        return q

    def generate_cli_commands(self, question: str) -> Dict[str, Any]:
        if self.provider == "openai":
            out = self._openai_cli(question)
        elif self.provider == "ollama":
            out = self._ollama_cli(question)
        else:
            out = self._dummy_cli(question)
        if not out or not isinstance(out, dict) or "commands" not in out:
            out = self._dummy_cli(question)
        return out

    def _openai_generate(self, question: str) -> Dict[str, Any]:
        try:
            from openai import OpenAI
        except Exception:
            return self._dummy_generate(question)

    def _openai_cli(self, question: str) -> Dict[str, Any]:
        try:
            from openai import OpenAI
        except Exception:
            return {}
        api_key = self.api_key or os.environ.get("OPENAI_API_KEY")
        if not api_key:
            return {}
        try:
            client = OpenAI(api_key=api_key)
            model = self.model or "gpt-4o-mini"
            messages = [
                {"role": "system", "content": CLI_SYSTEM_PROMPT},
                {"role": "user", "content": question},
            ]
            resp = client.chat.completions.create(model=model, messages=messages, temperature=0)
            text = resp.choices[0].message.content.strip()
            return _parse_json_safe(text) or {}
        except Exception:
            return {}
        api_key = self.api_key or os.environ.get("OPENAI_API_KEY")
        if not api_key:
            return self._dummy_generate(question)
        try:
            client = OpenAI(api_key=api_key)
            model = self.model or "gpt-4o-mini"
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_prompt(question)},
            ]
            resp = client.chat.completions.create(model=model, messages=messages, temperature=0)
            text = resp.choices[0].message.content.strip()
            return _parse_json_safe(text) or self._dummy_generate(question)
        except Exception:
            return self._dummy_generate(question)

    def _ollama_generate(self, question: str) -> Dict[str, Any]:
        base = self.base_url or "http://localhost:11434"
        url = base.rstrip("/") + "/api/generate"
        model = self.model or "llama3:8b"
        prompt = SYSTEM_PROMPT + "\n\n" + build_user_prompt(question)
        try:
            r = requests.post(url, json={"model": model, "prompt": prompt, "stream": False}, timeout=30)
            r.raise_for_status()
            data = r.json()
            text = data.get("response", "").strip()
            return _parse_json_safe(text) or self._dummy_generate(question)
        except Exception:
            return self._dummy_generate(question)

    def _ollama_cli(self, question: str) -> Dict[str, Any]:
        base = self.base_url or "http://localhost:11434"
        url = base.rstrip("/") + "/api/generate"
        model = self.model or "llama3:8b"
        prompt = CLI_SYSTEM_PROMPT + "\n\n" + question
        try:
            r = requests.post(url, json={"model": model, "prompt": prompt, "stream": False}, timeout=30)
            r.raise_for_status()
            data = r.json()
            text = data.get("response", "").strip()
            return _parse_json_safe(text) or {}
        except Exception:
            return {}

    def _dummy_generate(self, question: str) -> Dict[str, Any]:
        q = question.lower()
        region = extract_region(question)
        if "ec2" in q or "instance" in q:
            action = "list_instances"
            if "stopped" in q:
                action = "list_instances_stopped"
            return {
                "service": "ec2",
                "action": action,
                "filters": ({"region": region} if region else {}),
                "output_format": "table",
                "explanation_needed": False,
            }
        if "s3" in q or "bucket" in q:
            return {
                "service": "s3",
                "action": "list_buckets",
                "filters": ({"region": region} if region else {}),
                "output_format": "table",
                "explanation_needed": False,
            }
        if "who am i" in q or "caller" in q or "identity" in q:
            return {
                "service": "sts",
                "action": "get_caller_identity",
                "filters": ({"region": region} if region else {}),
                "output_format": "json",
                "explanation_needed": False,
            }
        if "alarm" in q or "cloudwatch" in q:
            return {
                "service": "cloudwatch",
                "action": "list_alarms",
                "filters": ({"region": region} if region else {}),
                "output_format": "table",
                "explanation_needed": False,
            }
        if "log group" in q or "log groups" in q or "cloudwatch logs" in q or "logs" in q:
            return {
                "service": "logs",
                "action": "list_log_groups",
                "filters": ({"region": region} if region else {}),
                "output_format": "table",
                "explanation_needed": False,
            }
        if "rds" in q or "database" in q:
            return {
                "service": "rds",
                "action": "list_db_instances",
                "filters": ({"region": region} if region else {}),
                "output_format": "table",
                "explanation_needed": False,
            }
        if "lambda" in q or "function" in q:
            return {
                "service": "lambda",
                "action": "list_functions",
                "filters": ({"region": region} if region else {}),
                "output_format": "table",
                "explanation_needed": False,
            }
        if "dynamodb" in q or "table" in q:
            return {
                "service": "dynamodb",
                "action": "list_tables",
                "filters": ({"region": region} if region else {}),
                "output_format": "table",
                "explanation_needed": False,
            }
        if "ecr" in q or "repository" in q:
            return {
                "service": "ecr",
                "action": "list_repositories",
                "filters": ({"region": region} if region else {}),
                "output_format": "table",
                "explanation_needed": False,
            }
        if "route53" in q or "hosted zone" in q or "dns" in q:
            return {
                "service": "route53",
                "action": "list_hosted_zones",
                "filters": {},
                "output_format": "table",
                "explanation_needed": False,
            }
        return {
            "service": "ec2",
            "action": "list_instances",
            "filters": ({"region": region} if region else {}),
            "output_format": "table",
            "explanation_needed": False,
        }

    def _dummy_cli(self, question: str) -> Dict[str, Any]:
        q = question.lower()
        cmds = []
        if "role" in q and ("add" in q or "create" in q):
            cmds.append({
                "cmd": "aws iam create-role --role-name <role-name> --assume-role-policy-document file://trust.json",
                "description": "Create an IAM role with a trust policy document"
            })
            cmds.append({
                "cmd": "aws iam attach-role-policy --role-name <role-name> --policy-arn arn:aws:iam::aws:policy/<policy-name>",
                "description": "Attach a managed policy to the role"
            })
        if "assume role" in q or "assume-role" in q:
            cmds.append({
                "cmd": "aws sts assume-role --role-arn arn:aws:iam::<account-id>:role/<role-name> --role-session-name <session-name>",
                "description": "Assume a role via STS"
            })
        if "user" in q and "create" in q:
            cmds.append({
                "cmd": "aws iam create-user --user-name <user-name>",
                "description": "Create an IAM user"
            })
        if not cmds:
            cmds.append({
                "cmd": "aws help",
                "description": "Open AWS CLI help"
            })
        return {"commands": cmds}


def _parse_json_safe(text: str) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(text)
    except Exception:
        return None


REGIONS = {
    "us-east-1","us-east-2","us-west-1","us-west-2",
    "eu-west-1","eu-west-2","eu-west-3","eu-central-1","eu-north-1",
    "ap-south-1","ap-southeast-1","ap-southeast-2","ap-northeast-1","ap-northeast-2","ap-northeast-3","ap-east-1",
    "me-south-1","af-south-1","ca-central-1","sa-east-1"
}


def extract_region(text: str) -> Optional[str]:
    import re
    matches = re.findall(r"\b[a-z]{2}-[a-z-]+-\d\b", text.lower())
    for m in matches:
        if m in REGIONS:
            return m
    return None

