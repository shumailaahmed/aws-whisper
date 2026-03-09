aws-whisper

Python CLI that translates natural-language cloud questions into actionable AWS queries using an LLM, executes read-only AWS operations, and returns structured results. Works on Windows and Ubuntu.

Quick start

- Install Python 3.9+
- Optional: create a virtualenv
- Install: `pip install -e .`
- Configure: `aws-whisper configure`
- Ask: `aws-whisper ask "Which EC2 instances are stopped in us-east-1?"`
 - Guide: `aws-whisper guide "Give command to add a role in AWS CLI"`

Configuration

- AWS credentials: use an IAM user/role with `ReadOnlyAccess`. The CLI can store credentials locally or rely on the default AWS credential chain (env vars, shared config, AWS SSO).
- LLM provider: OpenAI API key or local Ollama (`http://localhost:11434`). If not configured, a simple rules-based fallback is used.

Cross-platform notes

- Config file path: `~/.aws-whisper/config.json` on all platforms.
- Tested on Windows PowerShell and Ubuntu Bash.

Supported services and actions (read-only)

- EC2: `list_instances`, `list_instances_stopped`
- S3: `list_buckets`, `get_bucket_policy`
- STS: `get_caller_identity`
- IAM: `list_users`
- CloudWatch: `list_alarms`
- Logs: `list_log_groups`
- RDS: `list_db_instances`
- Lambda: `list_functions`
- DynamoDB: `list_tables`
- ECR: `list_repositories`
- Route53: `list_hosted_zones`

Aliases like `describeInstances` → `list_instances` are accepted.

Command guidance

- Use `aws-whisper guide "..."` to get AWS CLI commands for tasks such as creating roles, attaching policies, or assuming roles.
- Output can be JSON via `--json` or text. Commands may include placeholders like `<role-name>`.

