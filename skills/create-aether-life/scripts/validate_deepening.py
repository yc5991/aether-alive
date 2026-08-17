#!/usr/bin/env python3
"""Validate layer-deepening files, runtime state and mode use-case instances."""

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import validate_behavior
import validate_memory
import validate_perception
import validate_persona
import validate_social

HEARTBEAT_PARAM_KEYS = [
    "base_minutes",
    "active_minutes",
    "sleep_minutes",
    "event_minutes",
    "low_energy_minutes",
    "high_arousal_minutes",
    "min_minutes",
    "max_minutes",
    "pending_event_threshold",
    "low_energy_threshold",
    "high_arousal_threshold",
    "active_start_hour",
    "active_end_hour",
]

BEHAVIOR_PARAM_SECTIONS = ["energy", "dopamine", "habit", "switching", "refusal", "emotion_behavior"]
SOCIAL_PARAM_SECTIONS = ["favorability", "special_relations", "conflict", "urgency", "social_memory"]


def check_parameter_file(instance, rel_path, required_keys, label, issues):
    """Validate one optional parameter JSON file."""
    path = instance / rel_path
    if not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        issues.append(f"{label} invalid JSON: {exc}")
        return
    if not isinstance(data, dict):
        issues.append(f"{label} must be an object")
        return
    for key in required_keys:
        if key not in data:
            issues.append(f"{label} missing key: {key}")


def validate_parameters(instance, issues):
    """Validate deepening parameter files inside an instance."""
    check_parameter_file(
        instance,
        "01_heartbeat/parameters.json",
        HEARTBEAT_PARAM_KEYS,
        "heartbeat parameters",
        issues,
    )
    check_parameter_file(
        instance,
        "05_behavior_state/parameters.json",
        BEHAVIOR_PARAM_SECTIONS,
        "behavior parameters",
        issues,
    )
    check_parameter_file(
        instance,
        "06_social/parameters.json",
        SOCIAL_PARAM_SECTIONS,
        "social parameters",
        issues,
    )


def validate_instance(instance_dir):
    """Validate one instance with existing layer validators and deepening checks."""
    issues = []
    instance = Path(instance_dir)
    if not instance.is_dir():
        return [f"instance not found: {instance}"]

    persona = instance / "02_soul" / "persona.md"
    if persona.is_file():
        issues.extend(validate_persona.validate(str(persona)))
    else:
        issues.append("missing persona.md")

    issues.extend(validate_memory.validate(str(instance)))
    issues.extend(validate_perception.validate(str(instance)))
    issues.extend(validate_behavior.validate(str(instance)))
    issues.extend(validate_social.validate(str(instance)))

    goals = instance / "01_heartbeat" / "goals.md"
    if goals.is_file():
        text = goals.read_text(encoding="utf-8")
        for section in ["## Phase", "## Weekly", "## Proposals"]:
            if section not in text:
                issues.append(f"goals.md missing section: {section}")
    else:
        issues.append("missing goals.md")

    evolution = instance / "02_soul" / "evolution.md"
    if evolution.is_file() and not evolution.read_text(encoding="utf-8").strip():
        issues.append("evolution.md is empty")

    validate_parameters(instance, issues)
    return issues


def validate_runtime(runtime_dir):
    """Validate deepening runtime state files."""
    issues = []
    root = Path(runtime_dir)
    if not root.is_dir():
        return ["runtime directory not found: " + str(root)]
    heartbeat = root / "heartbeat" / "heartbeat-log.jsonl"
    if heartbeat.is_file():
        for index, line in enumerate(heartbeat.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                issues.append(f"heartbeat-log.jsonl line {index} invalid: {exc}")
            else:
                if "timestamp" not in record or "status" not in record:
                    issues.append(f"heartbeat-log.jsonl line {index} missing fields")
    alerts = root / "heartbeat" / "alerts.json"
    if alerts.is_file():
        try:
            json.loads(alerts.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            issues.append(f"alerts.json invalid: {exc}")
    goals = root / "goals" / "goal-decisions.jsonl"
    if goals.is_file():
        for index, line in enumerate(goals.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                json.loads(line)
            except json.JSONDecodeError as exc:
                issues.append(f"goal-decisions.jsonl line {index} invalid: {exc}")
    return issues


def validate_cases(cases_dir):
    """Validate the three mode use-case instances and their intermediate artifacts."""
    issues = []
    root = Path(cases_dir)
    for mode in ["mode-a", "mode-b", "mode-c"]:
        instance = root / mode
        if not instance.is_dir():
            issues.append(f"missing mode case instance: {instance}")
            continue
        issues.extend(validate_instance(instance))
    if not (root / "mode-a-research").is_dir():
        issues.append("missing mode-a-research directory")
    if not (root / "mode-b-export" / "anonymized.json").is_file():
        issues.append("missing mode-b anonymized export")
    return issues


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Validate Aether layer-deepening artifacts")
    parser.add_argument("--instance", default=None, help="validate one instance")
    parser.add_argument("--runtime-dir", default=None, help="validate deepening runtime state")
    parser.add_argument("--cases-dir", default=None, help="validate mode use-case instances")
    args = parser.parse_args()

    issues = []
    if args.instance:
        issues.extend(validate_instance(args.instance))
    if args.runtime_dir:
        issues.extend(validate_runtime(args.runtime_dir))
    if args.cases_dir:
        issues.extend(validate_cases(args.cases_dir))
    if not args.instance and not args.runtime_dir and not args.cases_dir:
        raise SystemExit("provide --instance, --runtime-dir or --cases-dir")

    if issues:
        print("FAIL")
        for issue in issues:
            print(f"- {issue}")
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()
