from __future__ import annotations

from typing import Dict, Any
from .utils import format_error

import boto3


def execute(query: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        if not isinstance(query, dict):
            query = {}
        service = (query.get("service") or "").lower()
        action = _normalize_action(service, query.get("action", "") or "")
        filters = query.get("filters") or {}

        if service == "ec2":
            return _ec2(action, filters, aws_opts)
        if service == "s3":
            return _s3(action, filters, aws_opts)
        if service == "sts":
            return _sts(action, filters, aws_opts)
        if service == "iam":
            return _iam(action, filters, aws_opts)
        if service == "cloudwatch":
            return _cloudwatch(action, filters, aws_opts)
        if service == "logs":
            return _logs(action, filters, aws_opts)
        if service == "rds":
            return _rds(action, filters, aws_opts)
        if service == "lambda":
            return _lambda(action, filters, aws_opts)
        if service == "dynamodb":
            return _dynamodb(action, filters, aws_opts)
        if service == "ecr":
            return _ecr(action, filters, aws_opts)
        if service == "route53":
            return _route53(action, filters, aws_opts)
        return {"summary": f"Unsupported service: {service}", "details": [], "raw": {"query": query}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {"query": query}}


def _normalize_action(service: str, action: str) -> str:
    a = (action or "").replace(" ", "").replace("-", "_").lower()
    if service == "ec2":
        if a in {"describeinstances", "describe_instances", "listinstances", "list_instances"}:
            return "list_instances"
        if a in {"listinstancesstopped", "list_instances_stopped"}:
            return "list_instances_stopped"
        return a
    if service == "s3":
        if a in {"listbuckets", "list_buckets"}:
            return "list_buckets"
        if a in {"getbucketpolicy", "get_bucket_policy"}:
            return "get_bucket_policy"
        return a
    if service == "sts":
        if a in {"getcalleridentity", "get_caller_identity"}:
            return "get_caller_identity"
        return a
    if service == "iam":
        if a in {"listusers", "list_users"}:
            return "list_users"
        return a
    if service == "cloudwatch":
        if a in {"describealarms", "listalarms", "list_alarms"}:
            return "list_alarms"
        return a
    if service == "logs":
        if a in {"describeloggroups", "listloggroups", "list_log_groups"}:
            return "list_log_groups"
        return a
    if service == "rds":
        if a in {"describedbinstances", "describe_db_instances", "listdbinstances", "list_db_instances"}:
            return "list_db_instances"
        return a
    if service == "lambda":
        if a in {"listfunctions", "list_functions"}:
            return "list_functions"
        return a
    if service == "dynamodb":
        if a in {"listtables", "list_tables"}:
            return "list_tables"
        return a
    if service == "ecr":
        if a in {"describerepositories", "listrepositories", "list_repositories"}:
            return "list_repositories"
        return a
    if service == "route53":
        if a in {"listhostedzones", "list_hosted_zones"}:
            return "list_hosted_zones"
        return a
    return a


def _session(aws_opts: Dict[str, Any]):
    kwargs = {}
    if aws_opts.get("profile"):
        kwargs["profile_name"] = aws_opts["profile"]
    if aws_opts.get("access_key_id") and aws_opts.get("secret_access_key"):
        kwargs["aws_access_key_id"] = aws_opts.get("access_key_id")
        kwargs["aws_secret_access_key"] = aws_opts.get("secret_access_key")
        if aws_opts.get("session_token"):
            kwargs["aws_session_token"] = aws_opts.get("session_token")
    session = boto3.Session(**kwargs)
    return session


def _ec2(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        region = filters.get("region") or aws_opts.get("region") or session.region_name or "us-east-1"
        client = session.client("ec2", region_name=region)
        if action in ("list_instances", "list_instances_stopped"):
            ec2_filters = []
            if action == "list_instances_stopped":
                ec2_filters.append({"Name": "instance-state-name", "Values": ["stopped"]})
            resp = client.describe_instances(Filters=ec2_filters)
            items = []
            for r in resp.get("Reservations", []):
                for i in r.get("Instances", []):
                    tags = i.get("Tags") or []
                    name = next((t.get("Value", "") for t in tags if isinstance(t, dict) and t.get("Key") == "Name"), "")
                    items.append({
                        "InstanceId": i.get("InstanceId"),
                        "Name": name,
                        "State": i.get("State", {}).get("Name"),
                        "Type": i.get("InstanceType"),
                        "AZ": i.get("Placement", {}).get("AvailabilityZone"),
                    })
            return {"summary": f"Found {len(items)} instances in {region}", "details": items, "raw": resp}
        return {"summary": f"Unsupported EC2 action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _s3(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        client = session.client("s3")
        if action == "list_buckets":
            resp = client.list_buckets()
            items = [{"Name": b.get("Name"), "CreationDate": b.get("CreationDate")} for b in resp.get("Buckets", [])]
            return {"summary": f"Found {len(items)} buckets", "details": items, "raw": resp}
        if action == "get_bucket_policy":
            name = filters.get("name")
            if not name:
                return {"summary": "Bucket name required", "details": [], "raw": {}}
            try:
                resp = client.get_bucket_policy(Bucket=name)
                return {"summary": f"Bucket policy for {name}", "details": [resp.get("Policy")], "raw": resp}
            except Exception as e:
                return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}
        return {"summary": f"Unsupported S3 action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _sts(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        client = session.client("sts")
        if action == "get_caller_identity":
            resp = client.get_caller_identity()
            return {"summary": "Caller identity", "details": [resp], "raw": resp}
        return {"summary": f"Unsupported STS action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _iam(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        client = session.client("iam")
        if action == "list_users":
            paginator = client.get_paginator("list_users")
            items = []
            raw_pages = []
            for page in paginator.paginate():
                raw_pages.append(page)
                for u in page.get("Users", []):
                    items.append({"UserName": u.get("UserName"), "CreateDate": u.get("CreateDate")})
            return {"summary": f"Found {len(items)} IAM users", "details": items, "raw": {"pages": raw_pages}}
        return {"summary": f"Unsupported IAM action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _cloudwatch(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        region = filters.get("region") or aws_opts.get("region") or session.region_name or "us-east-1"
        client = session.client("cloudwatch", region_name=region)
        if action in {"list_alarms"}:
            paginator = client.get_paginator("describe_alarms")
            items = []
            raw_pages = []
            for page in paginator.paginate():
                raw_pages.append(page)
                for a in page.get("MetricAlarms", []) + page.get("CompositeAlarms", []):
                    items.append({
                        "AlarmName": a.get("AlarmName"),
                        "State": a.get("StateValue"),
                        "Type": "Composite" if "AlarmRule" in a else "Metric",
                    })
            return {"summary": f"Found {len(items)} alarms in {region}", "details": items, "raw": {"pages": raw_pages}}
        return {"summary": f"Unsupported CloudWatch action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _logs(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        region = filters.get("region") or aws_opts.get("region") or session.region_name or "us-east-1"
        client = session.client("logs", region_name=region)
        if action in {"list_log_groups"}:
            paginator = client.get_paginator("describe_log_groups")
            items = []
            raw_pages = []
            for page in paginator.paginate():
                raw_pages.append(page)
                for g in page.get("logGroups", []):
                    items.append({"LogGroupName": g.get("logGroupName"), "StoredBytes": g.get("storedBytes")})
            return {"summary": f"Found {len(items)} log groups in {region}", "details": items, "raw": {"pages": raw_pages}}
        return {"summary": f"Unsupported Logs action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _rds(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        region = filters.get("region") or aws_opts.get("region") or session.region_name or "us-east-1"
        client = session.client("rds", region_name=region)
        if action in {"list_db_instances"}:
            paginator = client.get_paginator("describe_db_instances")
            items = []
            raw_pages = []
            for page in paginator.paginate():
                raw_pages.append(page)
                for i in page.get("DBInstances", []):
                    items.append({"DBInstanceIdentifier": i.get("DBInstanceIdentifier"), "Engine": i.get("Engine"), "Status": i.get("DBInstanceStatus")})
            return {"summary": f"Found {len(items)} RDS instances in {region}", "details": items, "raw": {"pages": raw_pages}}
        return {"summary": f"Unsupported RDS action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _lambda(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        region = filters.get("region") or aws_opts.get("region") or session.region_name or "us-east-1"
        client = session.client("lambda", region_name=region)
        if action in {"list_functions"}:
            paginator = client.get_paginator("list_functions")
            items = []
            raw_pages = []
            for page in paginator.paginate():
                raw_pages.append(page)
                for f in page.get("Functions", []):
                    items.append({"FunctionName": f.get("FunctionName"), "Runtime": f.get("Runtime"), "LastModified": f.get("LastModified")})
            return {"summary": f"Found {len(items)} Lambda functions in {region}", "details": items, "raw": {"pages": raw_pages}}
        return {"summary": f"Unsupported Lambda action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _dynamodb(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        region = filters.get("region") or aws_opts.get("region") or session.region_name or "us-east-1"
        client = session.client("dynamodb", region_name=region)
        if action in {"list_tables"}:
            paginator = client.get_paginator("list_tables")
            items = []
            raw_pages = []
            for page in paginator.paginate():
                raw_pages.append(page)
                for t in page.get("TableNames", []):
                    items.append({"TableName": t})
            return {"summary": f"Found {len(items)} DynamoDB tables in {region}", "details": items, "raw": {"pages": raw_pages}}
        return {"summary": f"Unsupported DynamoDB action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _ecr(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        region = filters.get("region") or aws_opts.get("region") or session.region_name or "us-east-1"
        client = session.client("ecr", region_name=region)
        if action in {"list_repositories"}:
            paginator = client.get_paginator("describe_repositories")
            items = []
            raw_pages = []
            for page in paginator.paginate():
                raw_pages.append(page)
                for r in page.get("repositories", []) or page.get("Repositories", []):
                    name = r.get("repositoryName") or r.get("RepositoryName")
                    arn = r.get("repositoryArn") or r.get("RepositoryArn")
                    items.append({"RepositoryName": name, "Arn": arn})
            return {"summary": f"Found {len(items)} ECR repositories in {region}", "details": items, "raw": {"pages": raw_pages}}
        return {"summary": f"Unsupported ECR action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}


def _route53(action: str, filters: Dict[str, Any], aws_opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        session = _session(aws_opts)
        client = session.client("route53")
        if action in {"list_hosted_zones"}:
            resp = client.list_hosted_zones()
            items = []
            for z in resp.get("HostedZones", []):
                items.append({"Name": z.get("Name"), "Id": z.get("Id"), "PrivateZone": z.get("Config", {}).get("PrivateZone")})
            return {"summary": f"Found {len(items)} Route53 hosted zones", "details": items, "raw": resp}
        return {"summary": f"Unsupported Route53 action: {action}", "details": [], "raw": {}}
    except Exception as e:
        return {"summary": f"Error: {format_error(e)}", "details": [], "raw": {}}

