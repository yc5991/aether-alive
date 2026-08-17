#!/usr/bin/env python3
"""Validate Aether behavior and state files."""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

STATE_DIR = "05_behavior_state"
REQUIRED_BEHAVIOR_FIELDS = [
    "功能分类",
    "活动目录",
    "时代标签",
    "心理学归类",
    "精力消耗",
    "恢复精力",
    "挑战难度",
    "多巴胺饱和度",
    "习惯权重",
    "完成标准",
    "并行允许",
    "示例触发",
]

EXPECTED_CATEGORY_COUNTS = {
    "生活": 48,
    "学习": 24,
    "社交": 12,
    "创作": 18,
    "娱乐": 18,
}

HISTORICAL_MARKERS = ["古代", "历史", "民国", "清朝", "明朝", "唐朝", "宋朝", "秦", "汉", "三国", "春秋", "战国"]


def parse_sections(text):
    """Split markdown into behavior sections."""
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


def validate(instance_dir):
    """Return a list of issue strings, empty when valid."""
    issues = []
    state = Path(instance_dir) / STATE_DIR
    if not state.is_dir():
        return [f"missing state directory: {state}"]

    era = "现代"
    persona_path = Path(instance_dir) / "02_soul" / "persona.md"
    if persona_path.is_file():
        persona_text = persona_path.read_text(encoding="utf-8")
        values = []
        for line in persona_text.splitlines():
            stripped = line.strip()
            if stripped.startswith("- 时代背景：") or stripped.startswith("时代背景："):
                value = stripped.split("：", 1)[1].strip()
                values.append(value)
        if any(marker in value for value in values for marker in HISTORICAL_MARKERS):
            era = "历史"
        elif any(value and value != "待确认" for value in values):
            era = "现代"

    behavior_path = state / "behaviors.md"
    emotion_path = state / "emotion.md"
    energy_path = state / "energy.json"

    if not behavior_path.is_file():
        issues.append("missing behaviors.md")
    if not emotion_path.is_file():
        issues.append("missing emotion.md")
    if not energy_path.is_file():
        issues.append("missing energy.json")

    if behavior_path.is_file():
        behavior_text = behavior_path.read_text(encoding="utf-8")
        sections = parse_sections(behavior_text)
        headings = re.findall(r"^## (.+)$", behavior_text, re.M)
        if len(headings) != len(set(headings)):
            issues.append("behaviors.md contains duplicate behavior names")
        if not sections:
            issues.append("behaviors.md has no behavior sections")
        elif era == "现代" and len(sections) < 120:
            issues.append(f"behaviors.md has {len(sections)} behaviors, expected at least 120")
        if era == "现代":
            category_counts = Counter()
            for line in behavior_text.splitlines():
                if line.startswith("- 功能分类："):
                    category_counts[line.split("：", 1)[1].strip()] += 1
            for category, expected in EXPECTED_CATEGORY_COUNTS.items():
                if category_counts.get(category, 0) != expected:
                    issues.append(f"category {category} count is {category_counts.get(category, 0)}, expected {expected}")
        for name, lines in sections.items():
            text = "\n".join(lines)
            for field in REQUIRED_BEHAVIOR_FIELDS:
                if f"- {field}：" not in text and f"- {field}:" not in text:
                    issues.append(f"behavior {name} missing field: {field}")

    persona_path = state / "persona_behaviors.md"
    if persona_path.is_file():
        persona_text = persona_path.read_text(encoding="utf-8")
        persona_sections = parse_sections(persona_text)
        baseline_names = set(re.findall(r"^## (.+)$", behavior_text, re.M)) if behavior_path.is_file() else set()
        for name, lines in persona_sections.items():
            if name in baseline_names:
                issues.append(f"persona behavior duplicates baseline: {name}")
            text = "\n".join(lines)
            for field in REQUIRED_BEHAVIOR_FIELDS:
                if f"- {field}：" not in text and f"- {field}:" not in text:
                    issues.append(f"persona behavior {name} missing field: {field}")

    if emotion_path.is_file():
        text = emotion_path.read_text(encoding="utf-8")
        for field in ["P", "A", "D"]:
            if f"- {field}：" not in text and f"- {field}:" not in text:
                issues.append(f"emotion missing field: {field}")

    if energy_path.is_file():
        try:
            energy = json.loads(energy_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            issues.append(f"energy.json invalid: {exc}")
            return issues
        for field in ["energy", "current_action", "action_start_time", "action_end_time", "last_recovery_at"]:
            if field not in energy:
                issues.append(f"energy.json missing field: {field}")
        if not 0 <= int(energy.get("energy", -1)) <= 100:
            issues.append("energy value must be between 0 and 100")

    return issues


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Validate Aether behavior and state files")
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
