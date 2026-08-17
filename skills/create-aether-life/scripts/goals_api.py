#!/usr/bin/env python3
"""Goal lifecycle interfaces for Aether instances."""

import argparse
import datetime
import json
import sys
from pathlib import Path

GOALS_FILE = "01_heartbeat/goals.md"

PHASE_FIELDS = ["当前阶段", "阶段目标", "完成标准", "状态", "开始时间", "更新时间", "完成时间"]
WEEKLY_FIELDS = ["目标", "完成标准", "状态", "进度", "创建时间", "完成时间", "结果"]
PROPOSAL_FIELDS = ["提案", "理由", "状态", "创建时间", "决策时间", "目标"]

VALID_WEEKLY_STATUS = {"draft", "active", "completed", "archived"}
VALID_PROPOSAL_STATUS = {"proposed", "approved", "rejected", "archived"}
VALID_PHASE_STATUS = {"active", "completed", "archived"}


def goals_path(instance_dir):
    """Return the goals.md path for an instance."""
    return Path(instance_dir) / GOALS_FILE


def now_iso():
    """Return current local time as an ISO string with seconds."""
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def next_id(prefix, existing):
    """Return the next zero-padded goal id for today."""
    date = datetime.date.today().strftime("%Y%m%d")
    count = 0
    for value in existing:
        if value.startswith(f"{prefix}-{date}-"):
            try:
                count = max(count, int(value.rsplit("-", 1)[1]))
            except ValueError:
                continue
    return f"{prefix}-{date}-{count + 1:03d}"


def parse_goals(text):
    """Parse goals.md into phase, weekly and proposals data."""
    data = {"phase": {}, "weekly": {}, "proposals": {}}
    section = None
    block_id = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            section = line[3:].strip()
            block_id = None
            continue
        if line.startswith("### ") and section in {"Weekly", "Proposals"}:
            block_id = line[4:].strip()
            data[section.lower()][block_id] = {}
            continue
        if section == "Phase" and line.startswith("- ") and "：" in line:
            key, value = line[2:].split("：", 1)
            data["phase"][key.strip()] = value.strip()
            continue
        if section in {"Weekly", "Proposals"} and block_id and line.startswith("- ") and "：" in line:
            key, value = line[2:].split("：", 1)
            data[section.lower()][block_id][key.strip()] = value.strip()
            continue
    return data


def get_goals(instance_dir):
    """Return parsed goals for an instance."""
    path = goals_path(instance_dir)
    if not path.is_file():
        return {"phase": {}, "weekly": {}, "proposals": {}}
    return parse_goals(path.read_text(encoding="utf-8"))


def render_goals(data, created_at=None):
    """Render parsed goals back to goals.md text."""
    created_at = created_at or datetime.date.today().isoformat()
    phase = data.get("phase", {})
    defaults = {
        "当前阶段": "初始苏醒",
        "阶段目标": "完成首次启动与六层读取",
        "完成标准": "六层文件齐全、第一条记忆为我醒来了、进入正常心跳",
        "状态": "active",
        "开始时间": f"{created_at}T00:00:00",
        "更新时间": f"{created_at}T00:00:00",
        "完成时间": "暂无",
    }
    defaults.update(phase)

    lines = ["# 目标文件", "", "## Phase", ""]
    for key in PHASE_FIELDS:
        lines.append(f"- {key}：{defaults.get(key, '待确认')}")

    lines.append("")
    lines.append("## Weekly")
    lines.append("")
    weekly = data.get("weekly", {})
    if weekly:
        for goal_id, fields in weekly.items():
            lines.append(f"### {goal_id}")
            for key in WEEKLY_FIELDS:
                lines.append(f"- {key}：{fields.get(key, '待确认')}")
            lines.append("")
    else:
        lines.append("- 本周目标：暂无")
        lines.append("")

    lines.append("## Proposals")
    lines.append("")
    proposals = data.get("proposals", {})
    if proposals:
        for proposal_id, fields in proposals.items():
            lines.append(f"### {proposal_id}")
            for key in PROPOSAL_FIELDS:
                lines.append(f"- {key}：{fields.get(key, '待确认')}")
            lines.append("")
    else:
        lines.append("- 提案列表：暂无")
        lines.append("- 提案规则：运行中自主提出")
        lines.append("")
    return "\n".join(lines) + "\n"


def write_goals(instance_dir, data, created_at=None):
    """Write parsed goals back to goals.md."""
    path = goals_path(instance_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_goals(data, created_at), encoding="utf-8")
    return path


def init_goals(instance_dir, phase_name="初始苏醒", phase_goal="完成首次启动与六层读取", completion_criteria="六层文件齐全、第一条记忆为我醒来了、进入正常心跳"):
    """Initialize goals.md with structured phase fields if missing."""
    path = goals_path(instance_dir)
    data = get_goals(instance_dir)
    if not data["phase"].get("状态"):
        data["phase"] = {
            "当前阶段": phase_name,
            "阶段目标": phase_goal,
            "完成标准": completion_criteria,
            "状态": "active",
            "开始时间": f"{datetime.date.today().isoformat()}T00:00:00",
            "更新时间": f"{datetime.date.today().isoformat()}T00:00:00",
            "完成时间": "暂无",
        }
    write_goals(instance_dir, data)
    return get_goals(instance_dir)


def propose(instance_dir, title, reason, importance=50):
    """Add one proposal and return its id and fields."""
    data = get_goals(instance_dir)
    existing = set(data["proposals"]) | set(data["weekly"])
    proposal_id = next_id("P", existing)
    now = now_iso()
    data["proposals"][proposal_id] = {
        "提案": title,
        "理由": reason,
        "状态": "proposed",
        "创建时间": now,
        "决策时间": "暂无",
        "目标": "weekly",
    }
    write_goals(instance_dir, data)
    return {"id": proposal_id, **data["proposals"][proposal_id]}


def approve(instance_dir, proposal_id, target="weekly"):
    """Approve a proposal and promote it to weekly or phase."""
    data = get_goals(instance_dir)
    proposals = data["proposals"]
    if proposal_id not in proposals:
        raise SystemExit(f"proposal not found: {proposal_id}")
    proposal = proposals[proposal_id]
    if proposal.get("状态") not in {"proposed", "approved"}:
        raise SystemExit(f"proposal cannot be approved in status: {proposal.get('状态')}")
    now = now_iso()
    if target == "weekly":
        weekly_id = next_id("W", set(data["weekly"]))
        data["weekly"][weekly_id] = {
            "目标": proposal.get("提案", "待确认"),
            "完成标准": "待确认",
            "状态": "active",
            "进度": "0%",
            "创建时间": now,
            "完成时间": "暂无",
            "结果": "暂无",
        }
        proposal["目标"] = "weekly"
        proposal["状态"] = "approved"
        proposal["决策时间"] = now
        write_goals(instance_dir, data)
        return {"id": weekly_id, **data["weekly"][weekly_id]}
    if target == "phase":
        data["phase"]["阶段目标"] = proposal.get("提案", "待确认")
        data["phase"]["完成标准"] = data["phase"].get("完成标准", "待确认")
        data["phase"]["状态"] = "active"
        data["phase"]["更新时间"] = now
        proposal["目标"] = "phase"
        proposal["状态"] = "approved"
        proposal["决策时间"] = now
        write_goals(instance_dir, data)
        return {"id": "phase", **data["phase"]}
    raise SystemExit(f"invalid target: {target}, expected weekly or phase")


def update_goal(instance_dir, goal_id, status=None, progress=None, result=None):
    """Update a weekly goal, proposal, or phase status."""
    data = get_goals(instance_dir)
    now = now_iso()
    if goal_id in data["weekly"]:
        fields = data["weekly"][goal_id]
        if status is not None:
            if status not in VALID_WEEKLY_STATUS:
                raise SystemExit(f"invalid weekly status: {status}")
            fields["状态"] = status
        if progress is not None:
            fields["进度"] = progress
        if result is not None:
            fields["结果"] = result
        if fields.get("状态") == "completed" and fields.get("完成时间") in {None, "暂无"}:
            fields["完成时间"] = now
        write_goals(instance_dir, data)
        return {"id": goal_id, **fields}
    if goal_id in data["proposals"]:
        fields = data["proposals"][goal_id]
        if status is not None:
            if status not in VALID_PROPOSAL_STATUS:
                raise SystemExit(f"invalid proposal status: {status}")
            fields["状态"] = status
            fields["决策时间"] = now
        write_goals(instance_dir, data)
        return {"id": goal_id, **fields}
    if goal_id == "phase":
        if status is not None:
            if status not in VALID_PHASE_STATUS:
                raise SystemExit(f"invalid phase status: {status}")
            data["phase"]["状态"] = status
            data["phase"]["更新时间"] = now
            if status == "completed":
                data["phase"]["完成时间"] = now
        write_goals(instance_dir, data)
        return {"id": "phase", **data["phase"]}
    raise SystemExit(f"goal not found: {goal_id}")


def archive(instance_dir, goal_id):
    """Archive a weekly goal, proposal, or phase."""
    return update_goal(instance_dir, goal_id, status="archived")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether goal lifecycle interfaces")
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="show goals")
    list_parser.add_argument("--instance", required=True)

    init_parser = subparsers.add_parser("init", help="initialize structured goals")
    init_parser.add_argument("--instance", required=True)

    propose_parser = subparsers.add_parser("propose", help="add a proposal")
    propose_parser.add_argument("--instance", required=True)
    propose_parser.add_argument("--title", required=True)
    propose_parser.add_argument("--reason", required=True)
    propose_parser.add_argument("--importance", type=int, default=50)

    approve_parser = subparsers.add_parser("approve", help="approve a proposal")
    approve_parser.add_argument("--instance", required=True)
    approve_parser.add_argument("--id", required=True)
    approve_parser.add_argument("--target", choices=["weekly", "phase"], default="weekly")

    update_parser = subparsers.add_parser("update", help="update a goal")
    update_parser.add_argument("--instance", required=True)
    update_parser.add_argument("--id", required=True)
    update_parser.add_argument("--status", default=None)
    update_parser.add_argument("--progress", default=None)
    update_parser.add_argument("--result", default=None)

    archive_parser = subparsers.add_parser("archive", help="archive a goal")
    archive_parser.add_argument("--instance", required=True)
    archive_parser.add_argument("--id", required=True)

    args = parser.parse_args()

    if args.command == "list":
        print(json.dumps(get_goals(args.instance), ensure_ascii=False, indent=2))
    elif args.command == "init":
        print(json.dumps(init_goals(args.instance), ensure_ascii=False, indent=2))
    elif args.command == "propose":
        print(json.dumps(propose(args.instance, args.title, args.reason, args.importance), ensure_ascii=False, indent=2))
    elif args.command == "approve":
        print(json.dumps(approve(args.instance, args.id, args.target), ensure_ascii=False, indent=2))
    elif args.command == "update":
        print(json.dumps(update_goal(args.instance, args.id, args.status, args.progress, args.result), ensure_ascii=False, indent=2))
    elif args.command == "archive":
        print(json.dumps(archive(args.instance, args.id), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
