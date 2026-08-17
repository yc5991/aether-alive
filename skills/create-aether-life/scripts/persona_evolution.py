#!/usr/bin/env python3
"""Normalized persona evolution rules and runtime proposal management."""

import argparse
import datetime
import json
import sys
from pathlib import Path

import snapshot_persona

LOCKED_LAYERS = [
    "Layer 0 硬规则",
    "Layer 1 身份与特质基线",
    "Layer 2 心智模型与价值观",
    "Layer 7 反模式",
]

EVOLVABLE_LAYERS = [
    "Layer 3 决策启发式",
    "Layer 4 语言指纹",
    "Layer 5 情绪模式",
    "Layer 6 关系风格",
    "Layer 8 诚实边界",
    "兴趣偏好",
]

TRIGGER_RULES = [
    {
        "trigger": "经历积累",
        "condition": "同主题记忆达到 3 条",
        "allowed_sections": ["Layer 3 决策启发式", "Layer 4 语言指纹", "Layer 5 情绪模式", "兴趣偏好"],
    },
    {
        "trigger": "用户纠正",
        "condition": "用户明确指出偏差",
        "allowed_sections": EVOLVABLE_LAYERS,
    },
    {
        "trigger": "价值观冲突",
        "condition": "行为与价值观冲突记录出现",
        "allowed_sections": ["Layer 3 决策启发式"],
    },
    {
        "trigger": "社交反馈",
        "condition": "冲突修复或好感度变化达到阈值",
        "allowed_sections": ["Layer 6 关系风格"],
    },
    {
        "trigger": "自主反思",
        "condition": "每月一次轻量回顾",
        "allowed_sections": ["Layer 4 语言指纹", "Layer 5 情绪模式"],
    },
]


def now_iso(now=None):
    """Return an ISO timestamp with seconds."""
    if now is None:
        return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    if isinstance(now, str):
        return now
    return now.isoformat(timespec="seconds")


def runtime_dir_for(instance_dir, state_dir=None):
    """Return the evolution runtime directory."""
    base = Path(state_dir) if state_dir else Path("tmp") / "runtime" / Path(instance_dir).name / "deepening" / "evolution"
    return base


def evolution_rules():
    """Return normalized persona evolution rules."""
    return {
        "locked": LOCKED_LAYERS,
        "evolvable": EVOLVABLE_LAYERS,
        "triggers": TRIGGER_RULES,
    }


def section_title(title):
    """Return a canonical section title."""
    return title.split(" [")[0].strip()


def check_evolution(instance_dir, draft_path):
    """Check whether a persona draft is allowed to evolve."""
    current_path = Path(instance_dir) / snapshot_persona.SOUL_DIR / snapshot_persona.PERSONA_FILE
    draft = Path(draft_path)
    if not current_path.is_file():
        return {"allowed": False, "issues": ["当前 persona.md 不存在"], "locked_changes": [], "evolvable_changes": []}
    if not draft.is_file():
        return {"allowed": False, "issues": ["草稿 persona.md 不存在"], "locked_changes": [], "evolvable_changes": []}

    current_text = current_path.read_text(encoding="utf-8")
    draft_text = draft.read_text(encoding="utf-8")
    current_sections = snapshot_persona.parse_sections(current_text)
    draft_sections = snapshot_persona.parse_sections(draft_text)
    locked_changes = []
    evolvable_changes = []
    issues = []
    for title in sorted(set(current_sections) | set(draft_sections)):
        canonical = section_title(title)
        old_body = "\n".join(current_sections.get(title, []))
        new_body = "\n".join(draft_sections.get(title, []))
        if old_body == new_body:
            continue
        if canonical in LOCKED_LAYERS:
            locked_changes.append(canonical)
            issues.append(f"locked 层不允许变更：{canonical}")
        elif canonical in EVOLVABLE_LAYERS:
            evolvable_changes.append(canonical)
        else:
            issues.append(f"未注册的演化层：{canonical}")
    allowed = not locked_changes and not any(issue.startswith("未注册") for issue in issues)
    return {
        "allowed": allowed,
        "issues": issues,
        "locked_changes": locked_changes,
        "evolvable_changes": evolvable_changes,
    }


def proposals_path(instance_dir, state_dir=None):
    """Return the evolution proposals JSON path."""
    return runtime_dir_for(instance_dir, state_dir) / "evolution-proposals.json"


def load_proposals(instance_dir, state_dir=None):
    """Load evolution proposals."""
    path = proposals_path(instance_dir, state_dir)
    if not path.is_file():
        return {"proposals": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_proposals(instance_dir, data, state_dir=None):
    """Save evolution proposals."""
    path = proposals_path(instance_dir, state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def propose_evolution(instance_dir, reason, changed_sections, trigger="自主反思", state_dir=None):
    """Record one persona evolution proposal in the runtime state."""
    sections = [item.strip() for item in changed_sections.split(",") if item.strip()]
    rules = evolution_rules()
    invalid = [section for section in sections if section not in rules["evolvable"]]
    if invalid:
        raise SystemExit(f"只允许演化 evolvable 层：{'、'.join(invalid)}")
    trigger_rule = next((item for item in rules["triggers"] if item["trigger"] == trigger), None)
    if trigger_rule:
        invalid_trigger = [section for section in sections if section not in trigger_rule["allowed_sections"]]
        if invalid_trigger:
            raise SystemExit(f"触发条件 {trigger} 不允许变更：{'、'.join(invalid_trigger)}")
    data = load_proposals(instance_dir, state_dir)
    proposal = {
        "id": f"EV-{len(data['proposals']) + 1:03d}",
        "reason": reason,
        "trigger": trigger,
        "changed_sections": sections,
        "status": "proposed",
        "created_at": now_iso(),
        "resolved_at": None,
    }
    data["proposals"].append(proposal)
    save_proposals(instance_dir, data, state_dir)
    return proposal


def list_proposals(instance_dir, state_dir=None):
    """List evolution proposals."""
    return load_proposals(instance_dir, state_dir).get("proposals", [])


def apply_evolution(instance_dir, draft_path, reason, author="Aether", state_dir=None):
    """Run the shared snapshot evolve after a successful rule check."""
    check = check_evolution(instance_dir, draft_path)
    if not check["allowed"]:
        raise SystemExit(f"演化被拒绝：{'；'.join(check['issues'])}")
    result = snapshot_persona.evolve(instance_dir, draft_path, reason, author)
    data = load_proposals(instance_dir, state_dir)
    proposal = next((item for item in data["proposals"] if item["status"] == "proposed" and item["reason"] == reason), None)
    if proposal:
        proposal["status"] = "applied"
        proposal["resolved_at"] = now_iso()
        proposal["version"] = result.name
        save_proposals(instance_dir, data, state_dir)
    return {"version": result.name, "check": check}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether normalized persona evolution")
    subparsers = parser.add_subparsers(dest="command", required=True)

    rules_parser = subparsers.add_parser("rules", help="show normalized evolution rules")

    check_parser = subparsers.add_parser("check", help="check a persona draft against rules")
    check_parser.add_argument("--instance", required=True)
    check_parser.add_argument("--draft", required=True)

    propose_parser = subparsers.add_parser("propose", help="propose a persona evolution")
    propose_parser.add_argument("--instance", required=True)
    propose_parser.add_argument("--reason", required=True)
    propose_parser.add_argument("--sections", required=True, help="comma separated evolvable sections")
    propose_parser.add_argument("--trigger", default="自主反思", choices=[item["trigger"] for item in TRIGGER_RULES])
    propose_parser.add_argument("--state-dir", default=None)

    list_parser = subparsers.add_parser("list", help="list evolution proposals")
    list_parser.add_argument("--instance", required=True)
    list_parser.add_argument("--state-dir", default=None)

    evolve_parser = subparsers.add_parser("evolve", help="apply an allowed evolution")
    evolve_parser.add_argument("--instance", required=True)
    evolve_parser.add_argument("--draft", required=True)
    evolve_parser.add_argument("--reason", required=True)
    evolve_parser.add_argument("--author", default="Aether")
    evolve_parser.add_argument("--state-dir", default=None)

    args = parser.parse_args()

    if args.command == "rules":
        print(json.dumps(evolution_rules(), ensure_ascii=False, indent=2))
    elif args.command == "check":
        print(json.dumps(check_evolution(args.instance, args.draft), ensure_ascii=False, indent=2))
    elif args.command == "propose":
        print(json.dumps(propose_evolution(args.instance, args.reason, args.sections, args.trigger, args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "list":
        print(json.dumps(list_proposals(args.instance, args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "evolve":
        print(json.dumps(apply_evolution(args.instance, args.draft, args.reason, args.author, args.state_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
