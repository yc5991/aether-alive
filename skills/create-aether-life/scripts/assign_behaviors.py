#!/usr/bin/env python3
"""Assign era-filtered baseline behaviors and persona-matched extras."""

import argparse
import json
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINE = SKILL_ROOT / "assets" / "instance-template" / "05_behavior_state" / "behaviors.md"
DEFAULT_EXTRAS = SKILL_ROOT / "references" / "persona-extra-behaviors.json"
DEFAULT_HISTORICAL = SKILL_ROOT / "references" / "historical-behaviors.json"

HISTORICAL_MARKERS = ["古代", "历史", "民国", "清朝", "明朝", "唐朝", "宋朝", "秦", "汉", "三国", "春秋", "战国"]


def parse_blocks(text):
    """Return behavior markdown blocks as (name, block_text)."""
    blocks = []
    current_name = None
    current_lines = []
    for line in text.splitlines():
        if line.startswith("## "):
            if current_name is not None:
                blocks.append((current_name, "\n".join(current_lines)))
            current_name = line[3:].strip()
            current_lines = [line]
        elif current_name is not None:
            current_lines.append(line)
    if current_name is not None:
        blocks.append((current_name, "\n".join(current_lines)))
    return blocks


def block_fields(block_text):
    """Return key-value fields from a behavior markdown block."""
    fields = {}
    for line in block_text.splitlines():
        stripped = line.strip()
        if "：" in stripped:
            key, value = stripped.lstrip("- ").split("：", 1)
            fields[key.strip()] = value.strip()
        elif ":" in stripped:
            key, value = stripped.lstrip("- ").split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def read_context(paths):
    """Read and concatenate context files."""
    chunks = []
    for path in paths:
        if path and Path(path).is_file():
            chunks.append(Path(path).read_text(encoding="utf-8"))
    return "\n".join(chunks)


def read_memory_context(instance_dir):
    """Read memory files as additional assignment context."""
    memory = Path(instance_dir) / "03_memory"
    if not memory.is_dir():
        return ""
    chunks = []
    for name in ["semantic.md", "procedural.md", "consolidation.md", "dreams.md"]:
        path = memory / name
        if path.is_file():
            chunks.append(path.read_text(encoding="utf-8"))
    episodes = memory / "episodes"
    if episodes.is_dir():
        for path in sorted(episodes.glob("*.md")):
            chunks.append(path.read_text(encoding="utf-8"))
    return "\n".join(chunks)


def detect_era(persona_text, override):
    """Return modern or historical based on persona or override."""
    if override:
        return override
    values = []
    for line in persona_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- 时代背景：") or stripped.startswith("时代背景："):
            value = stripped.split("：", 1)[1].strip()
            values.append(value)
    if any(marker in value for value in values for marker in HISTORICAL_MARKERS):
        return "历史"
    if any(value and value != "待确认" for value in values):
        return "现代"
    return "现代"


def render_extra(entry):
    """Render one extra behavior as markdown."""
    lines = [f"## {entry['name']}", ""]
    lines.append(f"- 功能分类：{entry['category']}")
    lines.append(f"- 活动目录：{entry['activity_group']}")
    lines.append(f"- 时代标签：{entry.get('era', '现代')}")
    for key, value in entry["fields"].items():
        lines.append(f"- {key}：{value}")
    lines.append("- 多巴胺饱和度：0")
    lines.append("- 习惯权重：0")
    return "\n".join(lines)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Assign Aether era-filtered baseline and persona behaviors")
    parser.add_argument("--instance", required=True, help="path to digital-life instance")
    parser.add_argument("--persona", default=None, help="path to persona.md")
    parser.add_argument("--era", choices=["现代", "历史"], default=None)
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    parser.add_argument("--extras", default=str(DEFAULT_EXTRAS))
    parser.add_argument("--historical", default=str(DEFAULT_HISTORICAL))
    args = parser.parse_args()

    persona_text = read_context([args.persona])
    memory_text = read_memory_context(args.instance)
    context = persona_text + "\n" + memory_text
    era = detect_era(persona_text, args.era)

    baseline_text = Path(args.baseline).read_text(encoding="utf-8")
    blocks = parse_blocks(baseline_text)

    selected_blocks = []
    for name, block in blocks:
        fields = block_fields(block)
        if era == "历史" and fields.get("时代标签") == "现代":
            continue
        selected_blocks.append((name, block))
    selected_names = {name for name, _ in selected_blocks}
    baseline_output = "# 行为库\n\n" + "\n\n".join(block for _, block in selected_blocks) + "\n"

    extras = []
    if era == "历史":
        historical = json.loads(Path(args.historical).read_text(encoding="utf-8"))
        extras = [entry for entry in historical.get("entries", []) if entry["name"] not in selected_names]
    else:
        persona_extras = json.loads(Path(args.extras).read_text(encoding="utf-8"))
        for entry in persona_extras.get("entries", []):
            if entry["name"] in selected_names:
                continue
            if context and any(keyword in context for keyword in entry.get("keywords", [])):
                extras.append(entry)

    state_dir = Path(args.instance) / "05_behavior_state"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "behaviors.md").write_text(baseline_output, encoding="utf-8")

    persona_path = state_dir / "persona_behaviors.md"
    if extras:
        text = "# 人格补充行为\n\n" + "\n\n".join(render_extra(entry) for entry in extras) + "\n"
        persona_path.write_text(text, encoding="utf-8")
    else:
        persona_path.write_text("# 人格补充行为\n\n- 暂无\n", encoding="utf-8")

    print(f"era: {era}")
    print(f"baseline assigned: {len(selected_blocks)} behaviors")
    print(f"persona extras assigned: {len(extras)}")


if __name__ == "__main__":
    main()
