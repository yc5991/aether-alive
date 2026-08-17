#!/usr/bin/env python3
"""Security guard and human intervention interfaces for Aether instances."""

import argparse
import datetime
import fnmatch
import json
import sys
import uuid
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POLICY = SKILL_ROOT / "assets" / "security-policy.json"


def load_policy(policy_path=None):
    """Load the security policy from a JSON file."""
    path = Path(policy_path) if policy_path else DEFAULT_POLICY
    if not path.is_file():
        raise SystemExit(f"policy not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def security_dir(instance_dir, runtime_dir=None):
    """Return the security log directory for an instance."""
    if runtime_dir:
        return Path(runtime_dir) / "security"
    return Path("tmp") / "security"


def normalize_path(target):
    """Return a normalized posix-style relative path."""
    if target is None:
        return ""
    return str(Path(target)).replace("\\", "/").lstrip("./")


def path_matches(target, pattern):
    """Match a relative target against a policy pattern."""
    target = normalize_path(target)
    pattern = normalize_path(pattern)
    if pattern == "*":
        return True
    return fnmatch.fnmatch(target, pattern)


def classify_data(policy, text):
    """Return the data class for text based on policy keywords."""
    text = text or ""
    classes = policy.get("data_classes", {})
    for name in ["protected", "private", "public"]:
        entry = classes.get(name)
        if not entry:
            continue
        keywords = entry.get("keywords", [])
        lowered = text.lower()
        if any(keyword.lower() in lowered for keyword in keywords):
            return name
    return "public"


def check_access(instance_dir, channel, operation, target=None, data_class="public", policy_path=None):
    """Return a decision for one permission check."""
    policy = load_policy(policy_path)
    instance = Path(instance_dir).name
    data_classes = policy.get("data_classes", {})
    class_entry = data_classes.get(data_class, {})
    allowed_operations = class_entry.get("allowed_operations", [])
    if allowed_operations and operation not in allowed_operations:
        return {
            "allowed": False,
            "reason": f"data class {data_class} does not allow {operation}",
            "rule": f"data_classes.{data_class}",
        }

    protected = policy.get("protected_paths", [])
    normalized = normalize_path(target)
    if operation in {"write", "delete"} and any(path_matches(normalized, item) for item in protected):
        return {
            "allowed": False,
            "reason": f"protected path: {target or ''}",
            "rule": "protected_paths",
        }

    permissions = policy.get("permissions", {})
    channel_rules = permissions.get(channel, {})
    rule = channel_rules.get(operation)
    if rule is not None:
        effect = rule.get("effect", policy.get("default_effect", "deny"))
        targets = rule.get("targets")
        if effect == "allow":
            if not targets or any(path_matches(normalized, pattern) for pattern in targets):
                return {
                    "allowed": True,
                    "reason": f"allowed by {channel}.{operation}",
                    "rule": f"permissions.{channel}.{operation}",
                }
            return {
                "allowed": False,
                "reason": f"target not allowed for {channel}.{operation}: {target or ''}",
                "rule": f"permissions.{channel}.{operation}",
            }
        return {
            "allowed": False,
            "reason": f"denied by {channel}.{operation}",
            "rule": f"permissions.{channel}.{operation}",
        }

    return {
        "allowed": policy.get("default_effect", "deny") == "allow",
        "reason": f"default effect for {channel}.{operation} on {instance}",
        "rule": "default_effect",
    }


def request_intervention(instance_dir, severity, reason, policy_path=None, runtime_dir=None):
    """Append a pending human intervention request."""
    policy = load_policy(policy_path)
    valid = policy.get("intervention", {}).get("severity_levels", [])
    if severity not in valid:
        raise SystemExit(f"invalid severity: {severity}, expected one of {valid}")

    target = security_dir(instance_dir, runtime_dir)
    target.mkdir(parents=True, exist_ok=True)
    path = target / "interventions.jsonl"
    entry = {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "instance": Path(instance_dir).name,
        "severity": severity,
        "reason": reason,
        "status": "pending",
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def list_interventions(instance_dir, status=None, runtime_dir=None):
    """Return intervention entries, optionally filtered by status."""
    path = security_dir(instance_dir, runtime_dir) / "interventions.jsonl"
    if not path.is_file():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if status is None or entry.get("status") == status:
            entries.append(entry)
    return entries


def failure_path(instance_dir, runtime_dir=None):
    """Return the consecutive failure state file."""
    return security_dir(instance_dir, runtime_dir) / "failures.json"


def get_failure_state(instance_dir, runtime_dir=None):
    """Return consecutive heartbeat failure state."""
    path = failure_path(instance_dir, runtime_dir)
    if not path.is_file():
        return {"consecutive_failures": 0, "last_failure_at": None}
    return json.loads(path.read_text(encoding="utf-8"))


def record_failure(instance_dir, policy_path=None, runtime_dir=None):
    """Increment consecutive failures and trigger intervention at threshold."""
    state = get_failure_state(instance_dir, runtime_dir)
    count = int(state.get("consecutive_failures", 0)) + 1
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    state = {"consecutive_failures": count, "last_failure_at": now}
    path = failure_path(instance_dir, runtime_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    policy = load_policy(policy_path)
    max_failures = int(policy.get("intervention", {}).get("max_failures", 3))
    intervention = None
    if count >= max_failures:
        intervention = request_intervention(
            instance_dir,
            "warning",
            f"consecutive heartbeat failures reached {count}",
            policy_path,
            runtime_dir,
        )
        state["intervention"] = intervention
    return state


def reset_failures(instance_dir, runtime_dir=None):
    """Reset the consecutive failure counter."""
    path = failure_path(instance_dir, runtime_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"consecutive_failures": 0, "last_failure_at": None}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return get_failure_state(instance_dir, runtime_dir)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether security and intervention interfaces")
    subparsers = parser.add_subparsers(dest="command", required=True)

    policy_parser = subparsers.add_parser("policy", help="show policy")
    policy_parser.add_argument("--policy", default=None)

    check_parser = subparsers.add_parser("check", help="check one permission")
    check_parser.add_argument("--instance", required=True)
    check_parser.add_argument("--channel", required=True)
    check_parser.add_argument("--operation", required=True)
    check_parser.add_argument("--target", default=None)
    check_parser.add_argument("--data-class", default="public")
    check_parser.add_argument("--policy", default=None)

    classify_parser = subparsers.add_parser("classify", help="classify text")
    classify_parser.add_argument("--text", required=True)
    classify_parser.add_argument("--policy", default=None)

    intervene_parser = subparsers.add_parser("intervene", help="request intervention")
    intervene_parser.add_argument("--instance", required=True)
    intervene_parser.add_argument("--severity", required=True)
    intervene_parser.add_argument("--reason", required=True)
    intervene_parser.add_argument("--policy", default=None)
    intervene_parser.add_argument("--runtime-dir", default=None)

    list_parser = subparsers.add_parser("list-interventions", help="list interventions")
    list_parser.add_argument("--instance", required=True)
    list_parser.add_argument("--status", default=None)
    list_parser.add_argument("--runtime-dir", default=None)

    failures_parser = subparsers.add_parser("failures", help="show failure state")
    failures_parser.add_argument("--instance", required=True)
    failures_parser.add_argument("--runtime-dir", default=None)

    record_parser = subparsers.add_parser("record-failure", help="record a failure")
    record_parser.add_argument("--instance", required=True)
    record_parser.add_argument("--policy", default=None)
    record_parser.add_argument("--runtime-dir", default=None)

    reset_parser = subparsers.add_parser("reset-failures", help="reset failures")
    reset_parser.add_argument("--instance", required=True)
    reset_parser.add_argument("--runtime-dir", default=None)

    args = parser.parse_args()

    if args.command == "policy":
        print(json.dumps(load_policy(args.policy), ensure_ascii=False, indent=2))
    elif args.command == "check":
        print(json.dumps(check_access(args.instance, args.channel, args.operation, args.target, args.data_class, args.policy), ensure_ascii=False, indent=2))
    elif args.command == "classify":
        print(json.dumps({"data_class": classify_data(load_policy(args.policy), args.text)}, ensure_ascii=False, indent=2))
    elif args.command == "intervene":
        print(json.dumps(request_intervention(args.instance, args.severity, args.reason, args.policy, args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "list-interventions":
        print(json.dumps(list_interventions(args.instance, args.status, args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "failures":
        print(json.dumps(get_failure_state(args.instance, args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "record-failure":
        print(json.dumps(record_failure(args.instance, args.policy, args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "reset-failures":
        print(json.dumps(reset_failures(args.instance, args.runtime_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
