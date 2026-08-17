#!/usr/bin/env python3
"""Social interaction layer interfaces for Aether instances."""

import argparse
import datetime
import json
import sys
from pathlib import Path

from behavior_api import update_energy

SOCIAL_DIR = "06_social"


def social_path(instance_dir):
    """Return the social directory."""
    return Path(instance_dir) / SOCIAL_DIR


def load_favorability(instance_dir):
    """Load favorability data."""
    path = social_path(instance_dir) / "favorability.json"
    if not path.is_file():
        return {"favorability": {}, "updated_at": None}
    return json.loads(path.read_text(encoding="utf-8"))


def save_favorability(instance_dir, data):
    """Save favorability data."""
    path = social_path(instance_dir) / "favorability.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def get_favorability(instance_dir, contact):
    """Return favorability for one contact."""
    return load_favorability(instance_dir).get("favorability", {}).get(contact, 0)


def update_favorability(instance_dir, contact, delta=0, set_value=None):
    """Update favorability for one contact."""
    data = load_favorability(instance_dir)
    values = data.setdefault("favorability", {})
    current = values.get(contact, 0)
    values[contact] = set_value if set_value is not None else current + delta
    data["updated_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    save_favorability(instance_dir, data)
    return values[contact]


def get_relation(instance_dir, contact):
    """Return relation block for one contact if present."""
    path = social_path(instance_dir) / "relations.md"
    if not path.is_file():
        return {"contact": contact, "relation": "未知"}
    lines = path.read_text(encoding="utf-8").splitlines()
    block = []
    in_block = False
    for line in lines:
        if line.startswith(f"### {contact}"):
            in_block = True
            block = [line]
            continue
        if in_block:
            if line.startswith("### ") or line.startswith("## "):
                break
            block.append(line)
    if not block:
        return {"contact": contact, "relation": "未知"}
    fields = {}
    for line in block:
        stripped = line.strip()
        if "：" in stripped:
            key, value = stripped.lstrip("- ").split("：", 1)
            fields[key.strip()] = value.strip()
    return fields


def update_relation(instance_dir, contact, tier="普通朋友", frequency=0.0, depth=0.0, breadth=0.0, dependency=0.0):
    """Create or update a relation block and compute weighted strength."""
    strength = round(frequency * 0.2 + depth * 0.3 + breadth * 0.2 + dependency * 0.3, 2)
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    block = [
        f"### {contact}",
        f"- 关系梯度：{tier}",
        f"- 互动频率：{frequency}",
        f"- 互动深度：{depth}",
        f"- 互动广度：{breadth}",
        f"- 情感依赖度：{dependency}",
        f"- 关系强度：{strength}",
        f"- 最近互动：{now}",
    ]
    path = social_path(instance_dir) / "relations.md"
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = None
    end = len(lines)
    for index, line in enumerate(lines):
        if line.startswith(f"### {contact}"):
            start = index
        elif start is not None and (line.startswith("### ") or line.startswith("## ")):
            end = index
            break
    if start is not None:
        new_lines = lines[:start] + block + lines[end:]
    else:
        insert_at = len(lines)
        for index, line in enumerate(lines):
            if line.startswith("## 特殊关系"):
                insert_at = index
                break
        prefix = lines[:insert_at]
        if prefix and prefix[-1].strip():
            prefix.append("")
        new_lines = prefix + block + [""] + lines[insert_at:]
    path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")
    return {"contact": contact, "tier": tier, "strength": strength}


def decide_social_priority(instance_dir, contacts):
    """Return contacts sorted by favorability descending."""
    values = load_favorability(instance_dir).get("favorability", {})
    return sorted(contacts, key=lambda contact: values.get(contact, 0), reverse=True)


def request_social_action(instance_dir, contact, content):
    """Return a social action request."""
    return {
        "contact": contact,
        "action": content,
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def apply_social_feedback(instance_dir, contact, favorability_delta=0, energy_delta=0):
    """Update favorability and energy after a social interaction."""
    favorability = update_favorability(instance_dir, contact, delta=favorability_delta)
    current_energy = update_energy(instance_dir).get("energy", 50)
    new_energy = max(0, min(100, int(current_energy) + energy_delta))
    energy = update_energy(instance_dir, energy=new_energy)
    return {"contact": contact, "favorability": favorability, "energy": energy["energy"]}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether social layer interfaces")
    subparsers = parser.add_subparsers(dest="command", required=True)

    status_parser = subparsers.add_parser("status", help="show social status")
    status_parser.add_argument("--instance", required=True)

    relation_parser = subparsers.add_parser("relation", help="show relation for a contact")
    relation_parser.add_argument("--instance", required=True)
    relation_parser.add_argument("--contact", required=True)

    relation_update_parser = subparsers.add_parser("update-relation", help="create or update a relation")
    relation_update_parser.add_argument("--instance", required=True)
    relation_update_parser.add_argument("--contact", required=True)
    relation_update_parser.add_argument("--tier", default="普通朋友")
    relation_update_parser.add_argument("--frequency", type=float, default=0.0)
    relation_update_parser.add_argument("--depth", type=float, default=0.0)
    relation_update_parser.add_argument("--breadth", type=float, default=0.0)
    relation_update_parser.add_argument("--dependency", type=float, default=0.0)

    favorability_parser = subparsers.add_parser("update-favorability", help="update favorability")
    favorability_parser.add_argument("--instance", required=True)
    favorability_parser.add_argument("--contact", required=True)
    favorability_parser.add_argument("--delta", type=float, default=0)
    favorability_parser.add_argument("--set", type=float, default=None)

    priority_parser = subparsers.add_parser("priority", help="sort contacts by favorability")
    priority_parser.add_argument("--instance", required=True)
    priority_parser.add_argument("--contacts", required=True, help="comma separated contacts")

    action_parser = subparsers.add_parser("action", help="request a social action")
    action_parser.add_argument("--instance", required=True)
    action_parser.add_argument("--contact", required=True)
    action_parser.add_argument("--content", required=True)

    feedback_parser = subparsers.add_parser("feedback", help="apply social feedback")
    feedback_parser.add_argument("--instance", required=True)
    feedback_parser.add_argument("--contact", required=True)
    feedback_parser.add_argument("--favorability-delta", type=float, default=0)
    feedback_parser.add_argument("--energy-delta", type=int, default=0)

    args = parser.parse_args()

    if args.command == "status":
        print(json.dumps({"favorability": load_favorability(args.instance), "relations": social_path(args.instance) / "relations.md"}, ensure_ascii=False, indent=2, default=str))
    elif args.command == "relation":
        print(json.dumps(get_relation(args.instance, args.contact), ensure_ascii=False, indent=2))
    elif args.command == "update-relation":
        print(json.dumps(update_relation(args.instance, args.contact, args.tier, args.frequency, args.depth, args.breadth, args.dependency), ensure_ascii=False, indent=2))
    elif args.command == "update-favorability":
        value = update_favorability(args.instance, args.contact, args.delta, args.set)
        print(json.dumps({"contact": args.contact, "favorability": value}, ensure_ascii=False, indent=2))
    elif args.command == "priority":
        contacts = [item.strip() for item in args.contacts.split(",") if item.strip()]
        print(json.dumps(decide_social_priority(args.instance, contacts), ensure_ascii=False, indent=2))
    elif args.command == "action":
        print(json.dumps(request_social_action(args.instance, args.contact, args.content), ensure_ascii=False, indent=2))
    elif args.command == "feedback":
        print(json.dumps(apply_social_feedback(args.instance, args.contact, args.favorability_delta, args.energy_delta), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
