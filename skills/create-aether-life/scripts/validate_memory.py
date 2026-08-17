#!/usr/bin/env python3
"""Validate Aether memory layer file structure and entry fields."""

import argparse
from pathlib import Path

MEMORY_DIR = "03_memory"
REQUIRED_FILES = ["semantic.md", "procedural.md", "consolidation.md", "dreams.md"]
EPISODES_DIR = "episodes"

EPISODE_FIELDS = ["时间戳", "参与者", "事件描述", "我的感受", "重要性评分"]
SEMANTIC_FIELDS = ["内容", "重要性"]
PROCEDURAL_FIELDS = ["触发条件", "行为模式", "权重"]
CONSOLIDATION_FIELDS = ["最近整理时间"]
DREAM_FIELDS = ["最近梦境时间", "梦境内容"]


def parse_blocks(text):
    """Split dash-list markdown into entry blocks."""
    blocks = []
    current = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            current.append(stripped)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    return blocks


def block_to_dict(block):
    """Convert a dash-list entry block into a dictionary."""
    result = {}
    for line in block:
        stripped = line.strip()
        if "：" in stripped:
            key, value = stripped.lstrip("- ").split("：", 1)
        elif ":" in stripped:
            key, value = stripped.lstrip("- ").split(":", 1)
        else:
            continue
        result[key.strip()] = value.strip()
    return result


def check_entries(text, required_fields, label):
    """Return missing required fields across key-value entries."""
    issues = []
    for block in parse_blocks(text):
        record = block_to_dict(block)
        if not record:
            continue
        for field in required_fields:
            if field not in record:
                issues.append(f"{label} entry missing field: {field}")
    return issues


def check_numeric_ranges(text, ranges, label):
    """Return numeric range issues for numeric fields."""
    issues = []
    for block in parse_blocks(text):
        record = block_to_dict(block)
        if not record:
            continue
        for field, minimum, maximum in ranges:
            value = record.get(field)
            if value is None:
                continue
            try:
                number = float(value)
            except ValueError:
                issues.append(f"{label} {field} is not numeric: {value}")
                continue
            if not minimum <= number <= maximum:
                issues.append(f"{label} {field} out of range: {value}")
    return issues


def check_flag_values(text, field, allowed, label):
    """Return issues when an optional flag field has an unexpected value."""
    issues = []
    for block in parse_blocks(text):
        record = block_to_dict(block)
        if not record:
            continue
        value = record.get(field)
        if value is not None and value not in allowed:
            issues.append(f"{label} {field} has unexpected value: {value}")
    return issues


def read_records(path):
    """Return all dash-list records from a file."""
    if not path.is_file():
        return []
    return [
        block_to_dict(block)
        for block in parse_blocks(path.read_text(encoding="utf-8"))
        if block_to_dict(block)
    ]


def validate(instance_dir):
    """Return a list of issue strings, empty when valid."""
    issues = []
    memory = Path(instance_dir) / MEMORY_DIR
    if not memory.is_dir():
        return [f"missing memory directory: {memory}"]

    semantic_entries = []
    for name in REQUIRED_FILES:
        path = memory / name
        if not path.is_file():
            issues.append(f"missing memory file: {name}")
            continue
        text = path.read_text(encoding="utf-8")
        if name == "semantic.md":
            issues.extend(check_entries(text, SEMANTIC_FIELDS, "semantic"))
            issues.extend(
                check_numeric_ranges(text, [("重要性", 0, 100)], "semantic")
            )
            semantic_entries = read_records(path)
        elif name == "procedural.md":
            issues.extend(check_entries(text, PROCEDURAL_FIELDS, "procedural"))
            issues.extend(
                check_numeric_ranges(text, [("权重", 0, 100)], "procedural")
            )
        elif name == "consolidation.md":
            issues.extend(check_entries(text, CONSOLIDATION_FIELDS, "consolidation"))
        elif name == "dreams.md":
            issues.extend(check_entries(text, DREAM_FIELDS, "dreams"))

    episodes = memory / EPISODES_DIR
    episode_records = []
    if not episodes.is_dir():
        issues.append(f"missing episodes directory: {episodes}")
    else:
        for path in episodes.glob("*.md"):
            text = path.read_text(encoding="utf-8")
            issues.extend(check_entries(text, EPISODE_FIELDS, "episode"))
            issues.extend(
                check_numeric_ranges(
                    text,
                    [("重要性评分", 0, 100), ("保留强度", 0, 100)],
                    "episode",
                )
            )
            issues.extend(
                check_flag_values(
                    text,
                    "上下文压缩",
                    {"是", "否"},
                    "episode",
                )
            )
            issues.extend(
                check_flag_values(
                    text,
                    "锚定保护",
                    {"是", "否"},
                    "episode",
                )
            )
            episode_records.extend(read_records(path))

    anchors = set()
    for entry in semantic_entries:
        value = entry.get("锚定情景")
        if not value:
            continue
        for part in value.replace("，", " ").replace("、", " ").replace(",", " ").split():
            if part and part not in {"暂无", "无"}:
                anchors.add(part)
    for anchor in sorted(anchors):
        if not any(
            record.get("记忆编号") == anchor or record.get("时间戳") == anchor
            for record in episode_records
        ):
            issues.append(f"semantic anchor not found in episodes: {anchor}")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Validate an Aether memory layer")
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
