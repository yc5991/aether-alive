#!/usr/bin/env python3
"""Validate Aether social interaction layer files."""

import argparse
import json
import re
import sys
from pathlib import Path

SOCIAL_DIR = "06_social"
REQUIRED_SECTIONS = ["关系分类", "当前关系", "特殊关系", "邓巴数"]
DUNBAR_KEYS = ["核心层", "亲密层", "好友层", "社交层", "认识层"]


def validate(instance_dir):
    """Return a list of issue strings, empty when valid."""
    issues = []
    social = Path(instance_dir) / SOCIAL_DIR
    if not social.is_dir():
        return [f"missing social directory: {social}"]

    relations = social / "relations.md"
    favorability = social / "favorability.json"
    profiles = social / "profiles"
    if not relations.is_file():
        issues.append("missing relations.md")
    if not favorability.is_file():
        issues.append("missing favorability.json")
    if not profiles.is_dir():
        issues.append("missing profiles directory")

    if relations.is_file():
        text = relations.read_text(encoding="utf-8")
        headings = re.findall(r"^## (.+)$", text, re.M)
        for section in REQUIRED_SECTIONS:
            if section not in headings:
                issues.append(f"relations.md missing section: {section}")
        for key in DUNBAR_KEYS:
            if f"- {key}：" not in text:
                issues.append(f"relations.md missing Dunbar key: {key}")

    if favorability.is_file():
        try:
            data = json.loads(favorability.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            issues.append(f"favorability.json invalid: {exc}")
            return issues
        favorability_values = data.get("favorability", {})
        if not isinstance(favorability_values, dict):
            issues.append("favorability must be an object")
        else:
            for contact, value in favorability_values.items():
                if not isinstance(value, (int, float)):
                    issues.append(f"favorability for {contact} must be numeric")

    return issues


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Validate Aether social layer files")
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
