#!/usr/bin/env python3
"""Layer-deepening social rules: nonlinear favorability, decay, conflicts, memory linkage."""

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

import behavior_api
import memory_store
import social_api

DEFAULT_PARAMS = {
    "favorability": {
        "nonlinear_base": 10.0,
        "nonlinear_curve": 0.85,
        "gain_scale": 1.0,
        "loss_scale": 1.15,
        "marginal_threshold": 80,
        "marginal_rate": 0.5,
        "decay_start_days": 30,
        "decay_rate_per_day": 0.4,
    },
    "special_relations": {
        "tags": ["偶像", "崇拜对象", "竞争对手", "导师", "其他"],
        "priority_bonus": {
            "偶像": 5,
            "崇拜对象": 5,
            "导师": 4,
            "竞争对手": 3,
            "其他": 1,
        },
        "strength_bonus": {
            "偶像": 0.1,
            "崇拜对象": 0.1,
            "导师": 0.08,
            "竞争对手": 0.05,
            "其他": 0.02,
        },
    },
    "conflict": {
        "strategies": ["直接表达不满", "冷处理", "主动和解"],
        "repair_weights": {
            "直接表达不满": 0.35,
            "冷处理": 0.25,
            "主动和解": 0.4,
        },
        "success_threshold": 60,
        "difficulty_by_relation": {
            "亲密关系": 0.8,
            "普通朋友": 1.0,
            "熟人": 1.1,
            "不喜欢的对象": 1.3,
            "陌生人": 1.2,
        },
        "escalation_penalty": 5,
        "repair_favorability_bonus": 2,
    },
    "urgency": {
        "weights": {
            "favorability": 0.25,
            "relation_strength": 0.25,
            "urgency": 0.35,
            "emotion": 0.15,
        },
        "base_urgency": 0,
        "max_urgency": 100,
        "emotion_boost_threshold": 70,
        "emotion_boost": 10,
    },
    "social_memory": {
        "write_episode": True,
        "default_importance": 50,
        "profile_fields": ["偏好", "爱好", "边界", "共同经历", "最近话题"],
    },
}


def load_params(params_path=None):
    """Merge default social parameters with an optional JSON override."""
    merged = json.loads(json.dumps(DEFAULT_PARAMS))
    if not params_path:
        return merged
    path = Path(params_path)
    if not path.is_file():
        return merged
    data = json.loads(path.read_text(encoding="utf-8"))
    for section, values in data.items():
        if section in merged and isinstance(merged[section], dict) and isinstance(values, dict):
            merged[section].update(values)
        else:
            merged[section] = values
    return merged


def now_iso(now=None):
    """Return an ISO timestamp with seconds."""
    if now is None:
        return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    if isinstance(now, str):
        return now
    return now.isoformat(timespec="seconds")


def runtime_dir_for(instance_dir, state_dir=None):
    """Return the social deepening runtime directory."""
    base = Path(state_dir) if state_dir else Path("tmp") / "runtime" / Path(instance_dir).name / "deepening" / "social"
    return base


def state_path(instance_dir, name, state_dir=None):
    """Return one social runtime state file."""
    return runtime_dir_for(instance_dir, state_dir) / name


def load_state(instance_dir, name, state_dir=None):
    """Load a JSON state file, returning an empty structure when missing."""
    path = state_path(instance_dir, name, state_dir)
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(instance_dir, name, data, state_dir=None):
    """Save a JSON state file."""
    path = state_path(instance_dir, name, state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def to_float(value, default=0.0):
    """Convert a value to float safely."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def nonlinear_delta(instance_dir, contact, delta, params=None, params_path=None):
    """Apply nonlinear scaling and marginal diminishing to a favorability delta."""
    params = params or load_params(params_path)
    favorability = params["favorability"]
    current = to_float(social_api.get_favorability(instance_dir, contact), 0.0)
    base = to_float(favorability["nonlinear_base"], 10.0)
    curve = to_float(favorability["nonlinear_curve"], 0.85)
    if delta >= 0:
        scale = to_float(favorability["gain_scale"], 1.0) * (curve ** (current / base))
        if current >= to_float(favorability["marginal_threshold"], 80):
            scale *= to_float(favorability["marginal_rate"], 0.5)
    else:
        scale = to_float(favorability["loss_scale"], 1.15) * (curve ** (current / base))
    actual = round(delta * scale, 2)
    return {"contact": contact, "requested_delta": delta, "actual_delta": actual, "current": current}


def apply_favorability(instance_dir, contact, delta, params=None, params_path=None, state_dir=None):
    """Apply a nonlinear favorability change and record interaction time."""
    result = nonlinear_delta(instance_dir, contact, delta, params, params_path)
    new_value = social_api.update_favorability(instance_dir, contact, delta=result["actual_delta"])
    state = load_state(instance_dir, "social-state.json", state_dir)
    contact_state = state.setdefault("favorability_state", {}).setdefault(contact, {})
    contact_state["last_interacted"] = now_iso()
    contact_state["last_delta"] = result["actual_delta"]
    save_state(instance_dir, "social-state.json", state, state_dir)
    result["new_value"] = new_value
    return result


def apply_decay(instance_dir, now=None, params=None, params_path=None, state_dir=None):
    """Apply natural favorability decay for contacts inactive beyond the threshold."""
    params = params or load_params(params_path)
    favorability = params["favorability"]
    current_time = now_iso(now)
    data = social_api.load_favorability(instance_dir)
    values = data.get("favorability", {})
    state = load_state(instance_dir, "social-state.json", state_dir)
    last_map = state.get("favorability_state", {})
    decays = []
    for contact, value in values.items():
        last = last_map.get(contact, {}).get("last_interacted")
        if not last:
            continue
        try:
            last_dt = datetime.datetime.fromisoformat(last)
            current_dt = datetime.datetime.fromisoformat(current_time)
            if last_dt.tzinfo is not None and current_dt.tzinfo is None:
                current_dt = current_dt.replace(tzinfo=last_dt.tzinfo)
            days = max(0, (current_dt - last_dt).days)
        except (TypeError, ValueError):
            days = 0
        if days <= to_float(favorability["decay_start_days"], 30):
            continue
        value_float = to_float(value, 0.0)
        if value_float == 0:
            continue
        rate = to_float(favorability["decay_rate_per_day"], 0.4)
        if value_float > 0:
            delta = -rate * days * (value_float / 100.0)
        else:
            delta = rate * days * (abs(value_float) / 100.0)
        delta = round(delta, 2)
        if delta == 0:
            continue
        new_value = social_api.update_favorability(instance_dir, contact, delta=delta)
        decays.append({"contact": contact, "days": days, "delta": delta, "new_value": new_value})
    return decays


def manage_special_relation(instance_dir, contact, tag, note="", params=None, params_path=None, state_dir=None):
    """Create or update a special relation entry in the runtime social state."""
    params = params or load_params(params_path)
    tags = params["special_relations"].get("tags", [])
    if tag not in tags:
        raise SystemExit(f"invalid special relation tag: {tag}, expected one of {'、'.join(tags)}")
    state = load_state(instance_dir, "social-state.json", state_dir)
    relations = state.setdefault("special_relations", {})
    relations[contact] = {
        "tag": tag,
        "note": note,
        "updated_at": now_iso(),
    }
    save_state(instance_dir, "social-state.json", state, state_dir)
    return {"contact": contact, **relations[contact]}


def get_special_relations(instance_dir, state_dir=None):
    """Return all special relations from the runtime social state."""
    state = load_state(instance_dir, "social-state.json", state_dir)
    return state.get("special_relations", {})


def conflict_repair(instance_dir, contact, conflict_type, strategy=None, params=None, params_path=None, state_dir=None):
    """Open a conflict repair record with a persona- and relation-aware strategy."""
    params = params or load_params(params_path)
    conflict = params["conflict"]
    relation = social_api.get_relation(instance_dir, contact)
    tier = relation.get("关系梯度", "熟人")
    difficulty = to_float(conflict["difficulty_by_relation"].get(tier, 1.0), 1.0)
    if any(marker in str(conflict_type) for marker in ["升级", "反复", "公开"]):
        difficulty += to_float(conflict["escalation_penalty"], 5) / 10.0

    strategies = conflict.get("strategies", [])
    weights = conflict.get("repair_weights", {})
    if strategy:
        if strategy not in strategies:
            raise SystemExit(f"invalid strategy: {strategy}")
        chosen = strategy
    else:
        chosen = max(strategies, key=lambda item: to_float(weights.get(item, 0), 0) / max(difficulty, 0.1))

    success_score = round(
        max(10, 90 - difficulty * 25 + to_float(weights.get(chosen, 0), 0) * 40),
        1,
    )
    timestamp = now_iso()
    stamp = re.sub(r"\D", "", timestamp)
    conflict_id = f"CF-{stamp}-{len(load_state(instance_dir, 'conflicts.json', state_dir).get('conflicts', [])) + 1:03d}"
    state = load_state(instance_dir, "conflicts.json", state_dir)
    conflicts = state.setdefault("conflicts", [])
    record = {
        "id": conflict_id,
        "contact": contact,
        "conflict_type": conflict_type,
        "relation_tier": tier,
        "difficulty": round(difficulty, 2),
        "strategy": chosen,
        "success_score": success_score,
        "status": "open",
        "opened_at": timestamp,
        "resolved_at": None,
    }
    conflicts.append(record)
    save_state(instance_dir, "conflicts.json", state, state_dir)
    return record


def resolve_conflict(instance_dir, conflict_id, outcome, note="", params=None, params_path=None, state_dir=None):
    """Resolve an open conflict and optionally apply a favorability bonus."""
    params = params or load_params(params_path)
    state = load_state(instance_dir, "conflicts.json", state_dir)
    for record in state.get("conflicts", []):
        if record["id"] == conflict_id and record["status"] == "open":
            record["status"] = "resolved"
            record["outcome"] = outcome
            record["note"] = note
            record["resolved_at"] = now_iso()
            save_state(instance_dir, "conflicts.json", state, state_dir)
            if outcome in {"和好", "修复", "成功"}:
                bonus = to_float(params["conflict"]["repair_favorability_bonus"], 2)
                apply_favorability(instance_dir, record["contact"], bonus, params=params, state_dir=state_dir)
            return record
    raise SystemExit(f"open conflict not found: {conflict_id}")


def link_social_memory(
    instance_dir,
    contact,
    event,
    feeling="平静",
    importance=50,
    participants=None,
    params=None,
    params_path=None,
    state_dir=None,
):
    """Write one social event to memory and update the runtime social profile."""
    params = params or load_params(params_path)
    memory_params = params["social_memory"]
    timestamp = now_iso()
    episode_path = None
    if memory_params.get("write_episode", True):
        episode_path = memory_store.write_episode(
            instance_dir,
            timestamp,
            participants or contact,
            event,
            feeling,
            importance or to_int(memory_params.get("default_importance", 50), 50),
        )
    state = load_state(instance_dir, "social-state.json", state_dir)
    profile = state.setdefault("profiles", {}).setdefault(
        contact,
        {
            "偏好": [],
            "爱好": [],
            "边界": [],
            "共同经历": [],
            "最近话题": [],
        },
    )
    profile["共同经历"].append({"timestamp": timestamp, "event": event})
    profile["最近话题"].append({"timestamp": timestamp, "event": event})
    profile["共同经历"] = profile["共同经历"][-20:]
    profile["最近话题"] = profile["最近话题"][-10:]
    save_state(instance_dir, "social-state.json", state, state_dir)
    return {
        "contact": contact,
        "episode": str(episode_path) if episode_path else None,
        "profile": profile,
    }


def get_social_profile(instance_dir, contact, state_dir=None):
    """Return one contact profile from the runtime social state."""
    state = load_state(instance_dir, "social-state.json", state_dir)
    return state.get("profiles", {}).get(contact, {})


def decide_social_priority_deep(
    instance_dir,
    contacts,
    urgency_map=None,
    emotion=None,
    params=None,
    params_path=None,
    state_dir=None,
):
    """Sort contacts by weighted favorability, relation strength, urgency and emotion."""
    params = params or load_params(params_path)
    urgency = params["urgency"]
    weights = urgency["weights"]
    if emotion is None:
        emotion = behavior_api.get_emotion(instance_dir)
    try:
        arousal = int(emotion.get("A", 50) or 50)
    except (TypeError, ValueError):
        arousal = 50
    emotion_score = (
        to_float(urgency["emotion_boost"], 10)
        if arousal >= to_float(urgency["emotion_boost_threshold"], 70)
        else 0
    )
    special = get_special_relations(instance_dir, state_dir)
    bonus_map = params["special_relations"]["priority_bonus"]
    results = []
    for contact in contacts:
        favorability = to_float(social_api.get_favorability(instance_dir, contact), 0.0)
        relation = social_api.get_relation(instance_dir, contact)
        strength = to_float(relation.get("关系强度", 0), 0.0)
        urgency_value = to_float(
            (urgency_map or {}).get(contact, urgency["base_urgency"]),
            to_float(urgency["base_urgency"]),
        )
        urgency_value = max(0, min(to_float(urgency["max_urgency"], 100), urgency_value))
        special_tag = special.get(contact, {}).get("tag")
        special_bonus = to_float(bonus_map.get(special_tag, 0), 0) if special_tag else 0
        score = (
            favorability * to_float(weights["favorability"], 0.25)
            + strength * to_float(weights["relation_strength"], 0.25)
            + urgency_value * to_float(weights["urgency"], 0.35)
            + emotion_score * to_float(weights["emotion"], 0.15)
            + special_bonus
        )
        results.append(
            {
                "contact": contact,
                "score": round(score, 2),
                "favorability": favorability,
                "relation_strength": strength,
                "urgency": urgency_value,
                "emotion_score": emotion_score,
                "special_relation": special_tag,
                "special_bonus": special_bonus,
            }
        )
    results.sort(key=lambda item: item["score"], reverse=True)
    return results


def feedback(instance_dir, contact, delta, energy_delta=0, params=None, params_path=None, state_dir=None):
    """Apply nonlinear favorability feedback and energy change."""
    favorability_result = apply_favorability(instance_dir, contact, delta, params, params_path, state_dir)
    energy_data = behavior_api.get_energy(instance_dir)
    current_energy = to_float(energy_data.get("energy", 50), 50)
    new_energy = max(0, min(100, int(current_energy + to_float(energy_delta, 0))))
    behavior_api.update_energy(instance_dir, energy=new_energy)
    return {
        "contact": contact,
        "favorability": favorability_result,
        "energy": new_energy,
    }


def to_int(value, default=0):
    """Convert a value to int safely."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether layer-deepening social rules")
    subparsers = parser.add_subparsers(dest="command", required=True)

    favorability_parser = subparsers.add_parser("favorability", help="apply nonlinear favorability")
    favorability_parser.add_argument("--instance", required=True)
    favorability_parser.add_argument("--contact", required=True)
    favorability_parser.add_argument("--delta", type=float, required=True)
    favorability_parser.add_argument("--params", default=None)
    favorability_parser.add_argument("--state-dir", default=None)

    decay_parser = subparsers.add_parser("decay", help="apply natural favorability decay")
    decay_parser.add_argument("--instance", required=True)
    decay_parser.add_argument("--now", default=None)
    decay_parser.add_argument("--params", default=None)
    decay_parser.add_argument("--state-dir", default=None)

    special_parser = subparsers.add_parser("special", help="manage a special relation")
    special_parser.add_argument("--instance", required=True)
    special_parser.add_argument("--contact", required=True)
    special_parser.add_argument("--tag", required=True)
    special_parser.add_argument("--note", default="")
    special_parser.add_argument("--params", default=None)
    special_parser.add_argument("--state-dir", default=None)

    special_list_parser = subparsers.add_parser("special-list", help="list special relations")
    special_list_parser.add_argument("--instance", required=True)
    special_list_parser.add_argument("--state-dir", default=None)

    conflict_parser = subparsers.add_parser("conflict", help="open a conflict repair")
    conflict_parser.add_argument("--instance", required=True)
    conflict_parser.add_argument("--contact", required=True)
    conflict_parser.add_argument("--type", required=True)
    conflict_parser.add_argument("--strategy", default=None)
    conflict_parser.add_argument("--params", default=None)
    conflict_parser.add_argument("--state-dir", default=None)

    conflict_resolve_parser = subparsers.add_parser("resolve-conflict", help="resolve a conflict")
    conflict_resolve_parser.add_argument("--instance", required=True)
    conflict_resolve_parser.add_argument("--id", required=True)
    conflict_resolve_parser.add_argument("--outcome", required=True)
    conflict_resolve_parser.add_argument("--note", default="")
    conflict_resolve_parser.add_argument("--params", default=None)
    conflict_resolve_parser.add_argument("--state-dir", default=None)

    memory_parser = subparsers.add_parser("link-memory", help="link social event to memory")
    memory_parser.add_argument("--instance", required=True)
    memory_parser.add_argument("--contact", required=True)
    memory_parser.add_argument("--event", required=True)
    memory_parser.add_argument("--feeling", default="平静")
    memory_parser.add_argument("--importance", type=int, default=50)
    memory_parser.add_argument("--participants", default=None)
    memory_parser.add_argument("--params", default=None)
    memory_parser.add_argument("--state-dir", default=None)

    profile_parser = subparsers.add_parser("profile", help="show one contact profile")
    profile_parser.add_argument("--instance", required=True)
    profile_parser.add_argument("--contact", required=True)
    profile_parser.add_argument("--state-dir", default=None)

    priority_parser = subparsers.add_parser("priority", help="weighted multi-user priority")
    priority_parser.add_argument("--instance", required=True)
    priority_parser.add_argument("--contacts", required=True, help="comma separated contacts")
    priority_parser.add_argument("--urgency", default=None, help="JSON object contact->urgency")
    priority_parser.add_argument("--params", default=None)
    priority_parser.add_argument("--state-dir", default=None)

    feedback_parser = subparsers.add_parser("feedback", help="social feedback with energy")
    feedback_parser.add_argument("--instance", required=True)
    feedback_parser.add_argument("--contact", required=True)
    feedback_parser.add_argument("--delta", type=float, required=True)
    feedback_parser.add_argument("--energy-delta", type=int, default=0)
    feedback_parser.add_argument("--params", default=None)
    feedback_parser.add_argument("--state-dir", default=None)

    args = parser.parse_args()

    if args.command == "favorability":
        print(json.dumps(apply_favorability(args.instance, args.contact, args.delta, params_path=args.params, state_dir=args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "decay":
        print(json.dumps(apply_decay(args.instance, args.now, params_path=args.params, state_dir=args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "special":
        print(json.dumps(manage_special_relation(args.instance, args.contact, args.tag, args.note, params_path=args.params, state_dir=args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "special-list":
        print(json.dumps(get_special_relations(args.instance, args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "conflict":
        print(json.dumps(conflict_repair(args.instance, args.contact, args.type, args.strategy, params_path=args.params, state_dir=args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "resolve-conflict":
        print(json.dumps(resolve_conflict(args.instance, args.id, args.outcome, args.note, params_path=args.params, state_dir=args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "link-memory":
        print(json.dumps(link_social_memory(args.instance, args.contact, args.event, args.feeling, args.importance, args.participants, params_path=args.params, state_dir=args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "profile":
        print(json.dumps(get_social_profile(args.instance, args.contact, args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "priority":
        contacts = [item.strip() for item in args.contacts.split(",") if item.strip()]
        urgency_map = json.loads(args.urgency) if args.urgency else None
        print(json.dumps(decide_social_priority_deep(args.instance, contacts, urgency_map, params_path=args.params, state_dir=args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "feedback":
        print(json.dumps(feedback(args.instance, args.contact, args.delta, args.energy_delta, params_path=args.params, state_dir=args.state_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
