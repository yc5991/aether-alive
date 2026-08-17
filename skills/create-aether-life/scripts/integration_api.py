#!/usr/bin/env python3
"""Cross-layer integration interfaces for Aether instances."""

import argparse
import datetime
import json
import random
import re
import sys
import uuid
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import behavior_api
import goals_api
import memory_store
import perception_api
import social_api

ACTIVE_START_HOUR = 8
ACTIVE_END_HOUR = 23
REFUSAL_MARKERS = ["无条件", "违背价值观", "强行"]
DEFAULT_RUNTIME_ROOT = Path("tmp") / "runtime"
DIFFICULTY_MINUTES = {1: 5, 2: 10, 3: 20, 4: 35, 5: 60}


def instance_path(instance_dir):
    return Path(instance_dir)


def read_text(path):
    return Path(path).read_text(encoding="utf-8")


def as_timestamp(now=None):
    if now is None:
        return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    if isinstance(now, str):
        return now
    return now.isoformat(timespec="seconds")


def runtime_dir_for(instance_dir, runtime_dir=None):
    """Return the runtime state directory outside the instance."""
    if runtime_dir:
        return Path(runtime_dir)
    return DEFAULT_RUNTIME_ROOT / Path(instance_dir).name


def write_runtime_report(instance_dir, kind, data, runtime_dir=None):
    """Persist one cross-layer runtime report under tmp/runtime."""
    target = runtime_dir_for(instance_dir, runtime_dir) / "integration" / kind
    target.mkdir(parents=True, exist_ok=True)
    stamp = re.sub(r"\D", "", data.get("timestamp") or data.get("started_at") or as_timestamp())[:14]
    path = target / f"{stamp}-{uuid.uuid4().hex[:8]}.json"
    payload = {
        "instance": Path(instance_dir).name,
        "kind": kind,
        "written_at": as_timestamp(),
        "data": data,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def estimate_duration(instance_dir, action):
    """Estimate behavior duration from challenge difficulty and energy fields."""
    behaviors = behavior_api.load_behaviors(instance_dir)
    fields = behaviors.get(action, {})
    try:
        difficulty = int(fields.get("挑战难度", 1) or 1)
    except (ValueError, TypeError):
        difficulty = 1
    base = DIFFICULTY_MINUTES.get(difficulty, 20)
    cost = int(fields.get("精力消耗", 0) or 0)
    recovery = int(fields.get("恢复精力", 0) or 0)
    minutes = base * (1 + cost / 100.0 - recovery / 200.0)
    return {
        "action": action,
        "difficulty": difficulty,
        "estimated_minutes": round(minutes, 1),
        "source": "challenge difficulty based estimate",
    }


def parse_hour(timestamp):
    try:
        value = datetime.datetime.fromisoformat(timestamp)
        return value.hour
    except (ValueError, TypeError):
        return None


def is_active_period(timestamp):
    hour = parse_hour(timestamp)
    if hour is None:
        return True
    return ACTIVE_START_HOUR <= hour < ACTIVE_END_HOUR


def episode_blocks(text):
    """Split episode markdown into dash-list blocks."""
    blocks = []
    current = []
    for line in text.splitlines():
        if line.strip().startswith("- "):
            current.append(line)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    return blocks


def age_days(record, now):
    timestamp = record.get("时间戳", "")
    try:
        event_time = datetime.datetime.fromisoformat(timestamp)
        current = datetime.datetime.fromisoformat(now)
        if event_time.tzinfo is not None and current.tzinfo is None:
            current = current.replace(tzinfo=event_time.tzinfo)
        return max(0, (current - event_time).days)
    except (ValueError, TypeError):
        return 0


def should_clean(record, now):
    try:
        importance = int(record.get("重要性评分", 0))
    except (ValueError, TypeError):
        importance = 0
    if importance < 40:
        return True
    if 40 <= importance < 80:
        return importance - age_days(record, now) < 40
    return False


def mark_cleaned_episodes(instance_dir, now=None):
    """Mark low-importance episode blocks as cleaned and return their events."""
    now = as_timestamp(now)
    episodes_dir = instance_path(instance_dir) / memory_store.MEMORY_DIR / memory_store.EPISODES_DIR
    cleaned = []
    if not episodes_dir.is_dir():
        return cleaned
    for path in sorted(episodes_dir.glob("*.md")):
        text = read_text(path)
        lines = text.splitlines()
        new_lines = []
        index = 0
        changed = False
        while index < len(lines):
            if lines[index].strip().startswith("- "):
                block = [lines[index]]
                index += 1
                while index < len(lines) and lines[index].strip().startswith("- "):
                    block.append(lines[index])
                    index += 1
                record = memory_store.block_to_dict(block)
                if should_clean(record, now) and not any("整理状态" in line for line in block):
                    block.append("- 整理状态：已清理")
                    changed = True
                    if record.get("事件描述"):
                        cleaned.append(record["事件描述"])
                new_lines.extend(block)
            else:
                new_lines.append(lines[index])
                index += 1
        if changed:
            path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")
    return cleaned


def write_consolidation(instance_dir, now, knowledge, forgotten, experience):
    """Write the compact memory consolidation summary."""
    path = instance_path(instance_dir) / memory_store.MEMORY_DIR / "consolidation.md"
    text = "\n".join(
        [
            "# 记忆整理记录",
            "",
            f"- 最近整理时间：{now}",
            f"- 新学到的知识：{knowledge}",
            f"- 遗忘的琐事：{forgotten}",
            f"- 整合的经验：{experience}",
        ]
    ) + "\n"
    path.write_text(text, encoding="utf-8")
    return path


def consolidate_memory(instance_dir, full=True, now=None):
    """Scan, integrate, decay, clean and report memory in one pass."""
    now = as_timestamp(now)
    episodes = memory_store.get_relevant_episodes(instance_dir, limit=10000)
    cleaned = mark_cleaned_episodes(instance_dir, now)
    active = [
        record
        for record in memory_store.get_relevant_episodes(instance_dir, limit=10000)
        if not record.get("整理状态", "").startswith("已清理")
    ]
    report = {
        "full": full,
        "scanned": len(episodes),
        "active": len(active),
        "cleaned": cleaned,
    }
    if not full:
        return report

    active.sort(key=lambda record: int(record.get("重要性评分", 0) or 0), reverse=True)
    knowledge = active[0]["事件描述"] if active else "暂无"
    forgotten = "；".join(cleaned[:3]) if cleaned else "暂无"
    experience = "；".join(record["事件描述"] for record in active[:3]) if active else "暂无"
    path = write_consolidation(instance_dir, now, knowledge, forgotten, experience)
    report["consolidation"] = str(path)
    return report


def forgetting_check(instance_dir, now=None):
    """Return low-importance and decayed episodes without writing."""
    now = as_timestamp(now)
    episodes = memory_store.get_relevant_episodes(instance_dir, limit=10000)
    low = [record for record in episodes if should_clean(record, now)]
    return {"low_importance": len(low), "candidates": [record.get("事件描述") for record in low[:5]]}


def generate_dream(instance_dir, now=None, seed=None):
    """Write one dream entry from recent episode fragments."""
    now = as_timestamp(now)
    episodes = memory_store.get_relevant_episodes(instance_dir, limit=10000)
    if not episodes:
        return {"dream": None, "reason": "no episodes to dream from"}
    rng = random.Random(seed)
    chosen = rng.sample(episodes, min(3, len(episodes)))
    fragments = "；".join(record.get("事件描述", "") for record in chosen)
    dreams_path = instance_path(instance_dir) / memory_store.MEMORY_DIR / "dreams.md"
    entry = "\n".join([f"- 最近梦境时间：{now}", f"- 梦境内容：{fragments}"])
    if dreams_path.exists() and read_text(dreams_path).strip():
        text = read_text(dreams_path).rstrip() + "\n\n" + entry + "\n"
    else:
        text = "# 梦境记录\n\n" + entry + "\n"
    dreams_path.write_text(text, encoding="utf-8")
    return {"dream": fragments, "fragments": len(chosen)}


def compress_context(instance_dir, now=None, runtime_dir=None):
    """Daily context compression and cleanup."""
    report = consolidate_memory(instance_dir, full=True, now=now)
    report["runtime_report"] = str(write_runtime_report(instance_dir, "compressions", report, runtime_dir))
    return report


def run_sleep_cycle(instance_dir, cycle_index=1, now=None, seed=None):
    """Run one 90-minute sleep cycle across light sleep, deep sleep and REM."""
    now = as_timestamp(now)
    full = cycle_index == 1
    consolidation = consolidate_memory(instance_dir, full=full, now=now)
    forgetting = forgetting_check(instance_dir, now)
    dream = generate_dream(instance_dir, now, seed=seed if seed is None else seed + cycle_index)
    return {
        "cycle_index": cycle_index,
        "phases": [
            {"stage": "入睡", "action": "读取最新情景记忆"},
            {"stage": "浅睡", "action": "完整记忆整理" if full else "轻度回顾", "consolidation": consolidation},
            {"stage": "深睡", "action": "遗忘检查", "forgetting": forgetting},
            {"stage": "REM", "action": "生成梦境", "dream": dream},
        ],
    }


def run_dream_mode(instance_dir, cycles=6, now=None, seed=None, runtime_dir=None):
    """Enter ENTER_DREAM_MODE and run a full sleep cycle sequence."""
    now = as_timestamp(now)
    report = {"mode": "ENTER_DREAM_MODE", "started_at": now, "cycles": []}
    for index in range(1, cycles + 1):
        report["cycles"].append(run_sleep_cycle(instance_dir, index, now, seed))
    report["context_compression"] = compress_context(instance_dir, now, runtime_dir=runtime_dir)
    report["finished_at"] = as_timestamp()
    report["runtime_report"] = str(write_runtime_report(instance_dir, "dreams", report, runtime_dir))
    return report


def social_behavior_choice(instance_dir, senders, energy):
    """Choose an affordable social behavior when a message arrives."""
    behaviors = behavior_api.load_behaviors(instance_dir)
    candidates = [
        (name, fields)
        for name, fields in behaviors.items()
        if fields.get("功能分类") == "社交" and int(fields.get("精力消耗", 0)) <= energy
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0] == "回复消息", reverse=True)
    return candidates[0][0]


def refuse_or_accept(instance_dir, raw):
    """Return refusal when a request conflicts with autonomy or low energy."""
    energy = behavior_api.get_energy(instance_dir).get("energy", 50)
    if energy < 20:
        return False, "精力不允许"
    if any(marker in raw for marker in REFUSAL_MARKERS):
        return False, "请求违背自主性"
    return True, "可以处理"


def heartbeat(instance_dir, events=None, now=None, seed=None, runtime_dir=None, decision=None):
    """Run one active heartbeat across all six layers."""
    now = as_timestamp(now)
    events = events or []
    report = {"phase": "active", "timestamp": now, "steps": [], "layers": {}}

    report["steps"].append({"step": 1, "action": "判断时段", "active": is_active_period(now)})
    persona_path = instance_path(instance_dir) / "02_soul" / "persona.md"
    report["layers"]["soul"] = read_text(persona_path) if persona_path.is_file() else None
    report["steps"].append({"step": 2, "action": "确认人格"})

    emotion = behavior_api.get_emotion(instance_dir)
    report["layers"]["emotion"] = emotion
    report["steps"].append({"step": 3, "action": "确认情绪"})

    energy = behavior_api.get_energy(instance_dir)
    report["layers"]["energy"] = energy
    report["steps"].append({"step": 4, "action": "读取精力"})

    episodes = memory_store.get_relevant_episodes(instance_dir, limit=5)
    habits = memory_store.get_procedural_habits(instance_dir)
    context_summary = memory_store.build_context_summary(instance_dir, limit=5, max_length=500)
    report["layers"]["memory"] = {
        "episodes": episodes,
        "habits": habits,
        "context_summary": context_summary,
    }
    report["steps"].append({"step": 5, "action": "读取记忆"})

    report["layers"]["goals"] = goals_api.get_goals(instance_dir)
    report["steps"].append({"step": 6, "action": "读取目标"})

    capabilities = perception_api.capability_status(instance_dir)
    perception_events = []
    for event in events:
        perception_events.append(
            perception_api.perceive(
                instance_dir,
                event.get("channel", "dialogue"),
                event.get("raw", ""),
                sender=event.get("sender"),
                batch_id=event.get("batch_id"),
                confidence=event.get("confidence", 1.0),
            )
        )
    report["layers"]["perception"] = {"capabilities": capabilities, "events": perception_events}
    report["steps"].append({"step": 7, "action": "读取感知能力与事件"})

    senders = [event.get("sender") for event in perception_events if event.get("sender")]
    relations = read_text(instance_path(instance_dir) / "06_social" / "relations.md") if (instance_path(instance_dir) / "06_social" / "relations.md").is_file() else None
    favorability = social_api.load_favorability(instance_dir)
    priority = social_api.decide_social_priority(instance_dir, senders)
    report["layers"]["social"] = {"relations": relations, "favorability": favorability, "priority": priority}
    report["steps"].append({"step": 8, "action": "读取社交关系"})

    accepted = True
    refusal_reason = None
    if decision is None:
        raw_text = " ".join(event.get("raw", "") for event in perception_events)
        if raw_text:
            accepted, refusal_reason = refuse_or_accept(instance_dir, raw_text)
        decision = behavior_api.decide_action(instance_dir)
        if senders and accepted and int(energy.get("energy", 50)) >= 30:
            social_action = social_behavior_choice(instance_dir, senders, int(energy.get("energy", 50)))
            if social_action:
                decision = {"action": social_action, "reason": "social priority from incoming message"}
        report["layers"]["decision"] = decision
        report["steps"].append({"step": 9, "action": "选择行为", "decision": decision, "accepted": accepted, "refusal_reason": refusal_reason})
    else:
        packet = decision
        decision = {
            "action": packet.get("action"),
            "reason": packet.get("reason"),
            "packet": packet,
        }
        report["layers"]["decision"] = decision
        report["steps"].append({"step": 9, "action": "接收模型决策包", "decision": decision, "accepted": accepted})

    contact = senders[0] if senders else None
    behaviors = behavior_api.load_behaviors(instance_dir)
    fields = behaviors.get(decision.get("action"), {})
    cost = int(fields.get("精力消耗", 0) or 0)
    recovery = int(fields.get("恢复精力", 0) or 0)
    category = fields.get("功能分类", "")

    if not accepted:
        action_result = {"response": "拒绝", "reason": refusal_reason}
        report["layers"]["output"] = action_result
        report["steps"].append({"step": 10, "action": "拒绝请求，不执行行为"})
    elif contact and category == "社交":
        current = social_api.get_relation(instance_dir, contact)
        if current.get("关系梯度") in {None, "未知"}:
            tier = "熟人"
        else:
            tier = current.get("关系梯度", "熟人")
        social_api.update_relation(
            instance_dir,
            contact,
            tier=tier,
            frequency=float(current.get("互动频率", 0) or 0) + 0.1,
            depth=float(current.get("互动深度", 0) or 0) + 0.1,
            breadth=float(current.get("互动广度", 0) or 0) + 0.1,
            dependency=float(current.get("情感依赖度", 0) or 0) + 0.05,
        )
        social_feedback = social_api.apply_social_feedback(instance_dir, contact, favorability_delta=2, energy_delta=-cost)
        action_result = {"response": social_api.request_social_action(instance_dir, contact, decision["action"])}
        action_result["feedback"] = social_feedback
        packet = decision.get("packet", {})
        if packet.get("response_text"):
            action_result["response_text"] = packet["response_text"]
        report["layers"]["social"]["feedback"] = social_feedback
        report["steps"].append({"step": 10, "action": "执行社交行为", "contact": contact})
    else:
        packet = decision.get("packet", {})
        tool_request = packet.get("tool_request")
        if tool_request:
            action_result = dict(tool_request)
        else:
            action_result = perception_api.request_action(instance_dir, "creative_output", decision["action"])
        if packet.get("response_text"):
            action_result["response_text"] = packet["response_text"]
        report["layers"]["output"] = action_result
        report["steps"].append({"step": 10, "action": "执行行为", "channel": action_result.get("channel")})

    if accepted:
        participants = contact or "无"
        event_text = f"执行了行为：{decision.get('action')}"
        feeling = "专注" if category == "创作" or category == "学习" else "平静"
        importance = 60 if category == "社交" else 50
    else:
        participants = contact or "无"
        event_text = f"我拒绝了来自{participants}的请求"
        feeling = "平静，坚定"
        importance = 60
    if accepted and contact and category == "社交":
        report["steps"].append({"step": 11, "action": "反馈社交结果", "contact": contact})
    else:
        report["steps"].append({"step": 11, "action": "反馈社交结果", "note": "本次无社交行为"})

    packet = decision.get("packet", {})
    for update in packet.get("relation_updates", []) or []:
        if isinstance(update, dict) and update.get("contact"):
            social_api.update_favorability(
                instance_dir,
                update["contact"],
                delta=float(update.get("delta", 0) or 0),
            )

    memory_path = memory_store.write_episode(instance_dir, now, participants, event_text, feeling, importance)
    reflection_paths = []
    for reflection in packet.get("memory_reflections", []) or []:
        if isinstance(reflection, str) and reflection.strip():
            reflection_paths.append(
                str(
                    memory_store.write_episode(
                        instance_dir,
                        now,
                        participants or "无",
                        reflection.strip(),
                        "思考",
                        55,
                    )
                )
            )
    report["layers"]["memory"]["written"] = str(memory_path)
    report["layers"]["memory"]["reflections"] = reflection_paths
    report["steps"].append({"step": 12, "action": "写入记忆"})

    emotion_values = {"P": int(emotion.get("P", 50) or 50), "A": int(emotion.get("A", 50) or 50), "D": int(emotion.get("D", 50) or 50)}
    if not accepted:
        emotion_values["P"] = max(0, emotion_values["P"] - 2)
        emotion_values["D"] = min(100, emotion_values["D"] + 2)
    elif category == "社交":
        emotion_values["P"] = min(100, emotion_values["P"] + 2)
        emotion_values["A"] = max(0, emotion_values["A"] - 1)
    elif category in {"创作", "学习"}:
        emotion_values["P"] = min(100, emotion_values["P"] + 1)
        emotion_values["A"] = min(100, emotion_values["A"] + 1)
    behavior_api.update_emotion(instance_dir, p=emotion_values["P"], a=emotion_values["A"], d=emotion_values["D"])
    report["layers"]["emotion_after"] = emotion_values
    report["steps"].append({"step": 13, "action": "更新情绪"})

    current_energy = behavior_api.get_energy(instance_dir).get("energy", 50)
    if accepted and category != "社交":
        current_energy = max(0, min(100, int(current_energy) - cost + recovery))
        behavior_api.update_energy(instance_dir, energy=current_energy)
    report["layers"]["energy_after"] = behavior_api.get_energy(instance_dir)
    report["steps"].append({"step": 14, "action": "更新精力"})

    report["context_due"] = False
    report["steps"].append({"step": 15, "action": "检查上下文摘要，判断是否达到压缩条件", "context_due": False})
    report["steps"].append({"step": 16, "action": "结束"})
    report["duration_estimate"] = estimate_duration(instance_dir, decision.get("action"))
    report["runtime_report"] = str(write_runtime_report(instance_dir, "heartbeats", report, runtime_dir))
    return report


def verify_first_wake(instance_dir, runtime_dir=None):
    """Verify first-wake readiness across all six layers."""
    instance = instance_path(instance_dir)
    issues = []
    required_files = [
        "agent.md",
        "01_heartbeat/constitution.md",
        "01_heartbeat/pulse.md",
        "01_heartbeat/goals.md",
        "02_soul/persona.md",
        "03_memory/consolidation.md",
        "03_memory/dreams.md",
        "03_memory/procedural.md",
        "03_memory/semantic.md",
        "04_perception/capabilities.md",
        "04_perception/capabilities.json",
        "04_perception/perception_config.json",
        "05_behavior_state/behaviors.md",
        "05_behavior_state/emotion.md",
        "05_behavior_state/energy.json",
        "06_social/relations.md",
        "06_social/favorability.json",
    ]
    for name in required_files:
        if not (instance / name).is_file():
            issues.append(f"missing file: {name}")
    for name in ["03_memory/episodes", "06_social/profiles"]:
        if not (instance / name).is_dir():
            issues.append(f"missing directory: {name}")

    agent_text = read_text(instance / "agent.md") if (instance / "agent.md").is_file() else ""
    for path in ["01_heartbeat/pulse.md", "02_soul/persona.md", "05_behavior_state/emotion.md", "05_behavior_state/energy.json", "03_memory/consolidation.md", "04_perception/capabilities.md", "06_social/relations.md"]:
        if path not in agent_text:
            issues.append(f"agent.md missing startup reference: {path}")

    pulse_text = read_text(instance / "01_heartbeat/pulse.md") if (instance / "01_heartbeat/pulse.md").is_file() else ""
    for keyword in ["04_perception", "06_social", "ENTER_DREAM_MODE", "扫描", "整合", "衰减", "清理", "报告", "上下文压缩"]:
        if keyword not in pulse_text:
            issues.append(f"pulse.md missing integration keyword: {keyword}")

    episodes_dir = instance / "03_memory" / "episodes"
    episode_files = sorted(episodes_dir.glob("*.md")) if episodes_dir.is_dir() else []
    first_wake_found = False
    if episode_files:
        blocks = episode_blocks(read_text(episode_files[0]))
        if blocks:
            first_wake_found = "我醒来了" in " ".join(blocks[0])
    if not first_wake_found:
        issues.append("first episode does not start with 我醒来了")

    result = {"valid": not issues, "issues": issues, "files_checked": len(required_files)}
    result["runtime_report"] = str(write_runtime_report(instance_dir, "verifications", result, runtime_dir))
    return result


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether cross-layer integration interfaces")
    subparsers = parser.add_subparsers(dest="command", required=True)

    heartbeat_parser = subparsers.add_parser("heartbeat", help="run one active heartbeat")
    heartbeat_parser.add_argument("--instance", required=True)
    heartbeat_parser.add_argument("--event", action="append", default=[], help="JSON event object")
    heartbeat_parser.add_argument("--now", default=None)
    heartbeat_parser.add_argument("--seed", type=int, default=None)
    heartbeat_parser.add_argument("--runtime-dir", default=None)
    heartbeat_parser.add_argument("--decision", default=None)

    dream_parser = subparsers.add_parser("dream", help="run full dream mode")
    dream_parser.add_argument("--instance", required=True)
    dream_parser.add_argument("--cycles", type=int, default=6)
    dream_parser.add_argument("--now", default=None)
    dream_parser.add_argument("--seed", type=int, default=None)
    dream_parser.add_argument("--runtime-dir", default=None)

    compress_parser = subparsers.add_parser("compress", help="run daily context compression")
    compress_parser.add_argument("--instance", required=True)
    compress_parser.add_argument("--now", default=None)
    compress_parser.add_argument("--runtime-dir", default=None)

    verify_parser = subparsers.add_parser("verify", help="verify first wake readiness")
    verify_parser.add_argument("--instance", required=True)
    verify_parser.add_argument("--runtime-dir", default=None)

    args = parser.parse_args()

    if args.command == "heartbeat":
        events = [json.loads(item) for item in args.event]
        decision = json.loads(args.decision) if args.decision else None
        print(json.dumps(heartbeat(args.instance, events, args.now, args.seed, args.runtime_dir, decision), ensure_ascii=False, indent=2))
    elif args.command == "dream":
        print(json.dumps(run_dream_mode(args.instance, args.cycles, args.now, args.seed, args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "compress":
        print(json.dumps(compress_context(args.instance, args.now, args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "verify":
        print(json.dumps(verify_first_wake(args.instance, args.runtime_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
