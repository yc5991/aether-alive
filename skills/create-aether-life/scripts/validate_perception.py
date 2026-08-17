#!/usr/bin/env python3
"""Validate Aether perception capability files."""

import argparse
import json
from pathlib import Path

PERCEPTION_DIR = "04_perception"
CONFIG_FILE = "perception_config.json"
REQUIRED_FIELDS = ["输入格式", "输出格式", "方向", "限制", "状态", "感知方式", "工具绑定"]
REQUIRED_CHANNELS = ["文件读写", "视觉识别", "声音识别", "对话输入", "网页浏览", "创作输出"]
REQUIRED_SECTIONS = REQUIRED_CHANNELS + ["感知事件控制"]
EVENT_FIELDS = [
    "event_id",
    "channel",
    "timestamp",
    "sender",
    "raw",
    "parsed",
    "batch_id",
    "confidence",
    "received_at",
    "inbox_id",
    "delivered",
    "attempts",
    "deduplicated",
    "rate_limited",
    "degraded",
]
VALID_STATUS = {"available", "pending", "disabled"}
CONFIG_KEYS = ["inbox", "dedup", "rate_limit", "retry", "degrade", "fusion", "audio_mcp"]
VALID_RATE_STRATEGIES = {"drop", "coalesce"}


def parse_sections(text):
    """Split markdown into heading sections."""
    sections = {}
    current = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(raw_line)
    return sections


def section_has_fields(lines):
    """Return missing fields for a capability section."""
    text = "\n".join(lines)
    return [field for field in REQUIRED_FIELDS if f"- {field}：" not in text and f"- {field}:" not in text]


def check_bool(data, key, issues, prefix):
    """Append an issue when a config field is not boolean."""
    if not isinstance(data.get(key), bool):
        issues.append(f"{prefix}.{key} must be boolean")


def check_number(data, key, issues, prefix, minimum=0):
    """Append an issue when a config field is not a non-negative number."""
    value = data.get(key)
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value < minimum:
        issues.append(f"{prefix}.{key} must be a number >= {minimum}")


def check_int(data, key, issues, prefix, minimum=0):
    """Append an issue when a config field is not an integer."""
    value = data.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        issues.append(f"{prefix}.{key} must be an integer >= {minimum}")


def validate_rate_limit(data, issues):
    """Validate rate_limit settings."""
    rate_limit = data.get("rate_limit", {})
    if not isinstance(rate_limit, dict):
        return
    check_bool(rate_limit, "enabled", issues, "rate_limit")
    if rate_limit.get("strategy") not in VALID_RATE_STRATEGIES:
        issues.append("rate_limit.strategy must be one of: drop, coalesce")
    default = rate_limit.get("default", {})
    if isinstance(default, dict):
        check_number(default, "window_seconds", issues, "rate_limit.default", 1)
        check_int(default, "max_events", issues, "rate_limit.default", 1)
    per_channel = rate_limit.get("per_channel", {})
    if isinstance(per_channel, dict):
        for channel, limit in per_channel.items():
            if not isinstance(limit, dict):
                issues.append(f"rate_limit.per_channel.{channel} must be an object")
                continue
            check_number(limit, "window_seconds", issues, f"rate_limit.per_channel.{channel}", 1)
            check_int(limit, "max_events", issues, f"rate_limit.per_channel.{channel}", 1)
            if limit.get("strategy") is not None and limit.get("strategy") not in VALID_RATE_STRATEGIES:
                issues.append(f"rate_limit.per_channel.{channel}.strategy must be one of: drop, coalesce")


def validate_config(perception):
    """Return issues for perception_config.json, empty when valid."""
    issues = []
    path = perception / CONFIG_FILE
    if not path.is_file():
        return ["missing perception_config.json"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"perception_config.json invalid: {exc}"]
    if not isinstance(data, dict):
        return ["perception_config.json must be an object"]

    for key in CONFIG_KEYS:
        if key not in data:
            issues.append(f"perception_config.json missing key: {key}")

    inbox = data.get("inbox", {})
    if isinstance(inbox, dict):
        check_bool(inbox, "enabled", issues, "inbox")
        check_int(inbox, "max_queue", issues, "inbox")
        check_int(inbox, "history_size", issues, "inbox")

    dedup = data.get("dedup", {})
    if isinstance(dedup, dict):
        check_bool(dedup, "enabled", issues, "dedup")
        check_number(dedup, "window_seconds", issues, "dedup", 1)

    validate_rate_limit(data, issues)

    retry = data.get("retry", {})
    if isinstance(retry, dict):
        check_bool(retry, "enabled", issues, "retry")
        check_int(retry, "max_attempts", issues, "retry", 1)
        check_number(retry, "timeout_seconds", issues, "retry")
        check_number(retry, "backoff_seconds", issues, "retry")

    degrade = data.get("degrade", {})
    if isinstance(degrade, dict):
        check_bool(degrade, "enabled", issues, "degrade")
        check_bool(degrade, "deliver_degraded", issues, "degrade")
        confidence = degrade.get("confidence")
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not 0 <= confidence <= 1:
            issues.append("degrade.confidence must be between 0 and 1")

    fusion = data.get("fusion", {})
    if isinstance(fusion, dict):
        check_bool(fusion, "enabled", issues, "fusion")
        check_number(fusion, "window_seconds", issues, "fusion", 1)

    audio_mcp = data.get("audio_mcp", {})
    if isinstance(audio_mcp, dict):
        check_bool(audio_mcp, "enabled", issues, "audio_mcp")
        for field in ["server", "tool"]:
            if not isinstance(audio_mcp.get(field), str) or not audio_mcp.get(field):
                issues.append(f"audio_mcp.{field} must be a non-empty string")
        if audio_mcp.get("command") is not None and not isinstance(audio_mcp.get("command"), str):
            issues.append("audio_mcp.command must be a string or null")
        if not isinstance(audio_mcp.get("args", []), list):
            issues.append("audio_mcp.args must be a list")
        check_number(audio_mcp, "timeout_seconds", issues, "audio_mcp", 1)
        default_confidence = audio_mcp.get("default_confidence")
        if not isinstance(default_confidence, (int, float)) or isinstance(default_confidence, bool) or not 0 <= default_confidence <= 1:
            issues.append("audio_mcp.default_confidence must be between 0 and 1")

    return issues


def validate(instance_dir):
    """Return a list of issue strings, empty when valid."""
    issues = []
    perception = Path(instance_dir) / PERCEPTION_DIR
    if not perception.is_dir():
        return [f"missing perception directory: {perception}"]

    md_path = perception / "capabilities.md"
    json_path = perception / "capabilities.json"
    if not md_path.is_file():
        issues.append("missing capabilities.md")
    if not json_path.is_file():
        issues.append("missing capabilities.json")

    if md_path.is_file():
        sections = parse_sections(md_path.read_text(encoding="utf-8"))
        for channel in REQUIRED_SECTIONS:
            if channel not in sections:
                issues.append(f"missing capability section: {channel}")
                continue
            if channel in REQUIRED_CHANNELS:
                missing = section_has_fields(sections[channel])
                for field in missing:
                    issues.append(f"{channel} missing field: {field}")

    if json_path.is_file():
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            issues.append(f"capabilities.json invalid: {exc}")
            return issues
        for field in EVENT_FIELDS:
            if field not in data.get("event_schema", []):
                issues.append(f"event_schema missing field: {field}")
        capabilities = data.get("capabilities", {})
        for key in ["file_read_write", "vision", "audio", "dialogue", "web", "creative_output"]:
            if key not in capabilities:
                issues.append(f"capabilities.json missing key: {key}")
                continue
            capability = capabilities[key]
            for field in ["name", "channel", "direction", "input_format", "output_format", "limits", "status", "perception", "tool_binding"]:
                if field not in capability:
                    issues.append(f"{key} missing json field: {field}")
            if capability.get("status") not in VALID_STATUS:
                issues.append(f"{key} invalid status: {capability.get('status')}")

    issues.extend(validate_config(perception))

    return issues


def main():
    parser = argparse.ArgumentParser(description="Validate Aether perception capabilities")
    parser.add_argument("instance_dir", help="path to digital-life instance")
    args = parser.parse_args()

    issues = validate(args.instance_dir)
    if issues:
        print("FAIL")
        for issue in issues:
            print(f"- {issue}")
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()
