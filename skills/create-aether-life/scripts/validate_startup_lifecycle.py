#!/usr/bin/env python3
"""Validate Aether startup lifecycle files and first-wake readiness."""

import argparse
import json
import re
import sys
from pathlib import Path

import behavior_api
import behavior_sim

LAYER_FILES = {
    "01_heartbeat": ["constitution.md", "pulse.md", "goals.md"],
    "02_soul": ["persona.md"],
    "03_memory": ["semantic.md", "procedural.md", "consolidation.md", "dreams.md"],
    "04_perception": ["capabilities.md", "capabilities.json"],
    "05_behavior_state": ["behaviors.md", "emotion.md", "energy.json"],
    "06_social": ["relations.md", "favorability.json"],
}

REQUIRED_DIRS = {
    "03_memory": "episodes",
    "06_social": "profiles",
}

AGENT_REFERENCE_PATHS = [
    "01_heartbeat/constitution.md",
    "01_heartbeat/pulse.md",
    "01_heartbeat/goals.md",
    "02_soul/persona.md",
    "03_memory/consolidation.md",
    "04_perception/capabilities.md",
    "05_behavior_state/emotion.md",
    "05_behavior_state/energy.json",
    "06_social/relations.md",
    "06_social/favorability.json",
]

ACTION_WORDS = ["读取", "写入", "判断", "执行", "反馈", "检查", "确认", "更新", "选择", "输出"]
SOURCE_PATTERNS = [
    re.compile(r"^##\s*来源\s*$"),
    re.compile(r"^\s*\[1\]\s+"),
    re.compile(r"^\s*[-*]\s*来源[:：]"),
]

PHASE_FIELDS = ["当前阶段", "阶段目标", "完成标准", "状态", "开始时间", "更新时间", "完成时间"]
WEEKLY_FIELDS = ["目标", "完成标准", "状态", "进度", "创建时间", "完成时间", "结果"]
PROPOSAL_FIELDS = ["提案", "理由", "状态", "创建时间", "决策时间", "目标"]
VALID_WEEKLY_STATUS = {"draft", "active", "completed", "archived"}
VALID_PROPOSAL_STATUS = {"proposed", "approved", "rejected", "archived"}


def parse_blocks(text, heading_prefix):
    """Return block id to field dict for markdown headings with a prefix."""
    blocks = {}
    current = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith(f"### {heading_prefix}-"):
            current = line[4:].strip()
            blocks[current] = {}
            continue
        if line.startswith("### "):
            current = None
            continue
        if current and line.startswith("- ") and "：" in line:
            key, value = line[2:].split("：", 1)
            blocks[current][key.strip()] = value.strip()
    return blocks


def check_phase_state(instance_dir, runtime_dir, required_phase=None):
    """Return issues for the runtime phase state file."""
    if required_phase is None:
        return []
    name = Path(instance_dir).name
    base = Path(runtime_dir) if runtime_dir else Path("tmp") / "runtime" / name
    phase_path = base / "startup" / "phase.json"
    if not phase_path.is_file():
        return [f"missing runtime phase state: {phase_path}"]
    try:
        data = json.loads(phase_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"invalid phase state: {exc}"]
    if data.get("phase") != required_phase:
        return [f"expected phase {required_phase}, found {data.get('phase')}"]
    return []


def validate(instance_dir, runtime_dir=None, required_phase=None):
    """Return a list of issue strings, empty when valid."""
    issues = []
    root = Path(instance_dir)
    if not root.is_dir():
        return [f"missing instance directory: {root}"]

    agent_path = root / "agent.md"
    if agent_path.is_file():
        agent_text = agent_path.read_text(encoding="utf-8")
    else:
        agent_text = ""
        issues.append("missing agent.md")

    for layer, files in LAYER_FILES.items():
        layer_dir = root / layer
        if not layer_dir.is_dir():
            issues.append(f"missing layer directory: {layer}")
            continue
        for name in files:
            path = layer_dir / name
            if not path.is_file():
                issues.append(f"missing file: {layer}/{name}")

    if agent_text:
        for rel in AGENT_REFERENCE_PATHS:
            if rel not in agent_text:
                issues.append(f"agent.md does not reference {rel}")
        for match in re.findall(r"[0-9]{2}_[A-Za-z0-9_]+/[A-Za-z0-9_./-]+", agent_text):
            rel = match.rstrip("，。、")
            if rel.endswith((".md", ".json")):
                if not (root / rel).is_file():
                    issues.append(f"agent.md references missing file: {rel}")
            elif rel.endswith("/") and not (root / rel).is_dir():
                issues.append(f"agent.md references missing directory: {rel}")

    for layer, dirname in REQUIRED_DIRS.items():
        if not (root / layer / dirname).is_dir():
            issues.append(f"missing directory: {layer}/{dirname}")

    memory = root / "03_memory"
    episodes = memory / "episodes"
    if episodes.is_dir():
        episode_files = sorted(episodes.glob("*.md"))
        if not episode_files:
            issues.append("episodes directory is empty")
        else:
            first = episode_files[0].read_text(encoding="utf-8")
            if "我醒来了" not in first:
                issues.append(f"first episode must contain 我醒来了: {episode_files[0].name}")

    pulse = root / "01_heartbeat" / "pulse.md"
    if pulse.is_file():
        pulse_text = pulse.read_text(encoding="utf-8")
        if "首次唤醒验证" not in pulse_text:
            issues.append("pulse.md missing 首次唤醒验证 section")
        steps = [line.strip() for line in pulse_text.splitlines() if re.match(r"^\d+\.\s+", line.strip())]
        if not steps:
            issues.append("pulse.md has no numbered execution steps")
        for step in steps:
            if re.match(r"^\d+\.\s*结束$", step):
                continue
            if not any(word in step for word in ACTION_WORDS):
                issues.append(f"pulse step has no read/write/judge/execute action: {step}")

    goals = root / "01_heartbeat" / "goals.md"
    if goals.is_file():
        goals_text = goals.read_text(encoding="utf-8")
        for section in ["## Phase", "## Weekly", "## Proposals"]:
            if section not in goals_text:
                issues.append(f"goals.md missing section: {section}")
        phase_lines = {}
        section = None
        for line in goals_text.splitlines():
            stripped = line.strip()
            if stripped.startswith("## "):
                section = stripped[3:].strip()
                continue
            if section == "Phase" and stripped.startswith("- ") and "：" in stripped:
                key, value = stripped[2:].split("：", 1)
                phase_lines[key.strip()] = value.strip()
        for field in PHASE_FIELDS:
            if field not in phase_lines:
                issues.append(f"goals.md phase missing field: {field}")

        weekly = parse_blocks(goals_text, "W")
        for goal_id, fields in weekly.items():
            for field in WEEKLY_FIELDS:
                if field not in fields:
                    issues.append(f"weekly goal {goal_id} missing field: {field}")
            if fields.get("状态") not in VALID_WEEKLY_STATUS:
                issues.append(f"weekly goal {goal_id} invalid status: {fields.get('状态')}")

        proposals = parse_blocks(goals_text, "P")
        for proposal_id, fields in proposals.items():
            for field in PROPOSAL_FIELDS:
                if field not in fields:
                    issues.append(f"proposal {proposal_id} missing field: {field}")
            if fields.get("状态") not in VALID_PROPOSAL_STATUS:
                issues.append(f"proposal {proposal_id} invalid status: {fields.get('状态')}")

    soul = root / "02_soul"
    evolution = soul / "evolution.md"
    if not evolution.is_file():
        issues.append("missing 02_soul/evolution.md")

    versions = soul / "versions"
    if versions.is_dir():
        version_dirs = [path for path in sorted(versions.iterdir()) if path.is_dir()]
        for version_dir in version_dirs:
            if not (version_dir / "persona.md").is_file():
                issues.append(f"persona version missing persona.md: {version_dir.name}")
            metadata_path = version_dir / "metadata.json"
            if metadata_path.is_file():
                try:
                    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError as exc:
                    issues.append(f"persona version metadata invalid: {version_dir.name}: {exc}")
                    continue
                for field in ["version", "created_at", "type", "reason"]:
                    if field not in metadata:
                        issues.append(f"persona version metadata missing field: {version_dir.name}: {field}")

    try:
        behaviors = behavior_api.load_behaviors(instance_dir)
    except Exception as exc:
        issues.append(f"behavior loading failed: {exc}")
        behaviors = {}
    for name, fields in behaviors.items():
        duration, _ = behavior_sim.estimate_duration_seconds(fields, speed=1.0, seed=0)
        if duration < 30:
            issues.append(f"behavior {name} simulated duration below 30 seconds: {duration}")

    for path in root.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        for pattern in SOURCE_PATTERNS:
            if pattern.search(text):
                issues.append(f"instance file contains source marker: {path.relative_to(root)}")
                break

    issues.extend(check_phase_state(instance_dir, runtime_dir, required_phase))
    return issues


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Validate Aether startup lifecycle")
    parser.add_argument("instance_dir", help="path to digital-life instance")
    parser.add_argument("--runtime-dir", default=None, help="path to runtime state directory")
    parser.add_argument("--phase2", action="store_true", help="require phase=2 runtime state")
    args = parser.parse_args()

    required_phase = 2 if args.phase2 else None
    issues = validate(args.instance_dir, args.runtime_dir, required_phase)
    if issues:
        print("FAIL")
        for issue in issues:
            print(f"- {issue}")
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()
