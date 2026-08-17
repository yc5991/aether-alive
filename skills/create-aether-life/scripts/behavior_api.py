#!/usr/bin/env python3
"""Behavior and state layer interfaces for Aether instances."""

import argparse
import datetime
import json
import sys
from pathlib import Path

STATE_DIR = "05_behavior_state"


def state_path(instance_dir):
    """Return the behavior state directory."""
    return Path(instance_dir) / STATE_DIR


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


def block_to_dict(lines):
    """Convert dash-list lines into a dictionary."""
    result = {}
    for line in lines:
        stripped = line.strip()
        if "：" in stripped:
            key, value = stripped.lstrip("- ").split("：", 1)
            result[key.strip()] = value.strip()
        elif ":" in stripped:
            key, value = stripped.lstrip("- ").split(":", 1)
            result[key.strip()] = value.strip()
    return result


def load_behaviors(instance_dir):
    """Return all behaviors as a name-to-fields dictionary."""
    behaviors = {}
    for filename in ["behaviors.md", "persona_behaviors.md"]:
        path = state_path(instance_dir) / filename
        if not path.is_file():
            continue
        sections = parse_sections(path.read_text(encoding="utf-8"))
        for name, lines in sections.items():
            fields = block_to_dict(lines)
            if fields:
                behaviors[name] = fields
    return behaviors


def save_behaviors(instance_dir, behaviors):
    """Write behaviors back to behaviors.md."""
    path = state_path(instance_dir) / "behaviors.md"
    blocks = []
    for name, fields in behaviors.items():
        lines = [f"## {name}", ""]
        for key, value in fields.items():
            lines.append(f"- {key}：{value}")
        blocks.append("\n".join(lines))
    text = "# 行为库\n\n" + "\n\n".join(blocks) + "\n"
    path.write_text(text, encoding="utf-8")


def get_emotion(instance_dir):
    """Return current emotion fields."""
    path = state_path(instance_dir) / "emotion.md"
    if not path.is_file():
        return {}
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip().startswith("- ")]
    return block_to_dict(lines)


def get_energy(instance_dir):
    """Return current energy state."""
    path = state_path(instance_dir) / "energy.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def update_energy(instance_dir, energy=None, current_action=None, action_start_time=None, action_end_time=None):
    """Update energy and current action fields."""
    data = get_energy(instance_dir)
    if energy is not None:
        data["energy"] = max(0, min(100, int(energy)))
    if current_action is not None:
        data["current_action"] = current_action
    if action_start_time is not None:
        data["action_start_time"] = action_start_time
    if action_end_time is not None:
        data["action_end_time"] = action_end_time
    path = state_path(instance_dir) / "energy.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def update_emotion(instance_dir, p=None, a=None, d=None):
    """Update PAD values in emotion.md."""
    path = state_path(instance_dir) / "emotion.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else "# 情绪状态\n"
    lines = text.splitlines()
    updates = {"P": p, "A": a, "D": d}
    for key, value in updates.items():
        if value is None:
            continue
        found = False
        for index, line in enumerate(lines):
            if line.startswith(f"- {key}："):
                lines[index] = f"- {key}：{value}"
                found = True
                break
        if not found:
            lines.append(f"- {key}：{value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def decide_action(instance_dir):
    """Choose a behavior using a simple energy and habit heuristic."""
    energy = get_energy(instance_dir).get("energy", 50)
    emotion = get_emotion(instance_dir)
    pleasure = int(emotion.get("P", 50) or 50)
    arousal = int(emotion.get("A", 50) or 50)
    behaviors = load_behaviors(instance_dir)
    if not behaviors:
        return {"action": None, "reason": "no behaviors defined"}

    if energy < 30:
        candidates = [
            (name, int(fields.get("精力消耗", 0)), int(fields.get("恢复精力", 0)))
            for name, fields in behaviors.items()
            if int(fields.get("恢复精力", 0)) > 0
        ]
        if not candidates:
            return {"action": None, "reason": "energy low but no recovery behavior"}
        name, cost, recovery = min(candidates, key=lambda item: item[1])
        return {"action": name, "reason": f"low energy, recovery {recovery}"}

    best_name = None
    best_score = -1
    for name, fields in behaviors.items():
        cost = int(fields.get("精力消耗", 0))
        if cost > energy:
            continue
        recovery = int(fields.get("恢复精力", 0))
        category = fields.get("功能分类", "")
        score = int(fields.get("习惯权重", 0)) * 2 + int(fields.get("多巴胺饱和度", 0))
        if pleasure < 40 and recovery > 0:
            score += 10
        if arousal > 70 and category in {"创作", "娱乐"}:
            score += 5
        if pleasure >= 60 and category in {"社交", "创作"}:
            score += 3
        if score > best_score:
            best_score = score
            best_name = name
    if best_name is None:
        return {"action": None, "reason": "no behavior affordable at current energy"}
    return {"action": best_name, "reason": f"score {best_score}, P {pleasure}, A {arousal}"}


def apply_reward(instance_dir, behavior, dopamine_delta=0, habit_delta=0):
    """Adjust dopamine saturation and habit weight for one behavior."""
    behaviors = load_behaviors(instance_dir)
    if behavior not in behaviors:
        raise SystemExit(f"behavior not found: {behavior}")
    fields = behaviors[behavior]
    fields["多巴胺饱和度"] = str(max(0, int(fields.get("多巴胺饱和度", 0)) + dopamine_delta))
    fields["习惯权重"] = str(max(0, int(fields.get("习惯权重", 0)) + habit_delta))
    save_behaviors(instance_dir, behaviors)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether behavior and state interfaces")
    subparsers = parser.add_subparsers(dest="command", required=True)

    status_parser = subparsers.add_parser("status", help="show behavior and state")
    status_parser.add_argument("--instance", required=True)

    decide_parser = subparsers.add_parser("decide", help="choose a behavior")
    decide_parser.add_argument("--instance", required=True)

    energy_parser = subparsers.add_parser("update-energy", help="update energy state")
    energy_parser.add_argument("--instance", required=True)
    energy_parser.add_argument("--energy", type=int, default=None)
    energy_parser.add_argument("--current-action", default=None)
    energy_parser.add_argument("--action-start", default=None)
    energy_parser.add_argument("--action-end", default=None)

    emotion_parser = subparsers.add_parser("update-emotion", help="update PAD values")
    emotion_parser.add_argument("--instance", required=True)
    emotion_parser.add_argument("--p", type=int, default=None)
    emotion_parser.add_argument("--a", type=int, default=None)
    emotion_parser.add_argument("--d", type=int, default=None)

    reward_parser = subparsers.add_parser("reward", help="apply dopamine and habit reward")
    reward_parser.add_argument("--instance", required=True)
    reward_parser.add_argument("--behavior", required=True)
    reward_parser.add_argument("--dopamine-delta", type=int, default=0)
    reward_parser.add_argument("--habit-delta", type=int, default=0)

    args = parser.parse_args()

    if args.command == "status":
        print(json.dumps({"energy": get_energy(args.instance), "emotion": get_emotion(args.instance), "behaviors": load_behaviors(args.instance)}, ensure_ascii=False, indent=2))
    elif args.command == "decide":
        print(json.dumps(decide_action(args.instance), ensure_ascii=False, indent=2))
    elif args.command == "update-energy":
        print(json.dumps(update_energy(args.instance, args.energy, args.current_action, args.action_start, args.action_end), ensure_ascii=False, indent=2))
    elif args.command == "update-emotion":
        update_emotion(args.instance, args.p, args.a, args.d)
        print("emotion updated")
    elif args.command == "reward":
        apply_reward(args.instance, args.behavior, args.dopamine_delta, args.habit_delta)
        print("reward applied")


if __name__ == "__main__":
    main()
