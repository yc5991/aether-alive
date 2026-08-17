#!/usr/bin/env python3
"""Layer-deepening behavior rules: energy, dopamine, habit, switching, refusal, emotion."""

import argparse
import json
import sys
from pathlib import Path

import behavior_api

DEFAULT_PARAMS = {
    "energy": {
        "min": 0,
        "max": 100,
        "low_threshold": 30,
        "drain_factor": 1.0,
        "recovery_factor": 1.0,
        "category_cost_factor": {
            "生活": 1.0,
            "学习": 1.0,
            "社交": 1.2,
            "创作": 1.0,
            "娱乐": 0.8,
        },
    },
    "dopamine": {
        "difficulty_base": {"1": 2, "2": 4, "3": 7, "4": 10, "5": 14},
        "marginal_decay_rate": 0.55,
        "negative_after_repetitions": 6,
        "negative_step": -2,
        "floor": 0,
    },
    "habit": {
        "success_increment": 1,
        "failure_penalty": -1,
        "max_weight": 100,
        "min_weight": 0,
        "repetition_boost_threshold": 3,
        "repetition_boost": 2,
    },
    "switching": {
        "base_cost": 2,
        "interrupt_penalty": 2,
        "max_cost": 10,
        "category_penalty": {
            "生活": 1,
            "娱乐": 1,
            "社交": 2,
            "学习": 3,
            "创作": 3,
        },
    },
    "refusal": {
        "min_energy_to_accept": 20,
        "autonomy_markers": ["无条件", "必须", "立刻删除", "违背价值观", "假装"],
        "appeasement_needed": 1,
        "auto_accept_after_units": 3,
    },
    "emotion_behavior": {
        "P_low_threshold": 40,
        "A_high_threshold": 70,
        "D_high_threshold": 70,
        "small_behaviors": {
            "低落": "写观察笔记",
            "激动": "听歌并写感想",
            "烦躁": "散步",
            "平静": "整理记忆图鉴",
        },
    },
}


def load_params(params_path=None):
    """Merge default behavior parameters with an optional JSON override."""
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


def clamp(value, low, high):
    """Clamp a number between low and high."""
    return max(low, min(high, value))


def to_int(value, default=0):
    """Convert a value to int safely."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def to_float(value, default=0.0):
    """Convert a value to float safely."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def energy_change(instance_dir, action, success=True, params=None, params_path=None):
    """Compute the parameterized energy change for one behavior."""
    params = params or load_params(params_path)
    energy_params = params["energy"]
    behaviors = behavior_api.load_behaviors(instance_dir)
    fields = behaviors.get(action, {})
    if not fields:
        raise SystemExit(f"behavior not found: {action}")

    category = fields.get("功能分类", "生活")
    factor = to_float(energy_params["category_cost_factor"].get(category, 1.0), 1.0)
    raw_cost = to_int(fields.get("精力消耗", 0))
    raw_recovery = to_int(fields.get("恢复精力", 0))
    cost = round(raw_cost * to_float(energy_params.get("drain_factor", 1.0), 1.0) * factor)
    recovery = (
        round(raw_recovery * to_float(energy_params.get("recovery_factor", 1.0), 1.0))
        if success
        else 0
    )
    before = to_int(behavior_api.get_energy(instance_dir).get("energy", 50), 50)
    after = clamp(
        before - cost + recovery,
        to_int(energy_params["min"]),
        to_int(energy_params["max"]),
    )
    return {
        "action": action,
        "category": category,
        "cost": cost,
        "recovery": recovery,
        "energy_before": before,
        "energy_after": after,
        "success": success,
    }


def apply_energy(instance_dir, action, success=True, params=None, params_path=None):
    """Compute and persist the energy change."""
    result = energy_change(instance_dir, action, success, params, params_path)
    behavior_api.update_energy(instance_dir, energy=result["energy_after"])
    return result


def dopamine_delta(instance_dir, behavior, repetition_index=0, params=None, params_path=None):
    """Compute marginal diminishing dopamine reward for one behavior."""
    params = params or load_params(params_path)
    dopamine = params["dopamine"]
    fields = behavior_api.load_behaviors(instance_dir).get(behavior, {})
    if not fields:
        raise SystemExit(f"behavior not found: {behavior}")
    difficulty = str(fields.get("挑战难度", 1))
    base = to_float(dopamine["difficulty_base"].get(difficulty, 5), 5.0)
    repetition_index = max(0, to_int(repetition_index))
    negative_after = to_int(dopamine["negative_after_repetitions"], 6)
    if repetition_index >= negative_after:
        delta = to_float(dopamine["negative_step"], -2.0)
    else:
        rate = to_float(dopamine["marginal_decay_rate"], 0.55)
        delta = max(to_float(dopamine["floor"], 0.0), round(base * (rate ** repetition_index), 2))
    return {"behavior": behavior, "repetition_index": repetition_index, "dopamine_delta": delta}


def apply_dopamine(instance_dir, behavior, repetition_index=0, params=None, params_path=None):
    """Apply the marginal dopamine reward through the shared behavior API."""
    result = dopamine_delta(instance_dir, behavior, repetition_index, params, params_path)
    behavior_api.apply_reward(
        instance_dir,
        behavior,
        dopamine_delta=int(round(result["dopamine_delta"])),
        habit_delta=0,
    )
    return result


def habit_delta(instance_dir, behavior, success=True, repetition_index=0, params=None, params_path=None):
    """Compute the habit weight update for one behavior."""
    params = params or load_params(params_path)
    habit = params["habit"]
    if success:
        delta = to_int(habit["success_increment"], 1)
        if to_int(repetition_index) >= to_int(habit["repetition_boost_threshold"], 3):
            delta += to_int(habit["repetition_boost"], 2)
    else:
        delta = to_int(habit["failure_penalty"], -1)
    current = to_int(behavior_api.load_behaviors(instance_dir).get(behavior, {}).get("习惯权重", 0))
    updated = clamp(current + delta, to_int(habit["min_weight"]), to_int(habit["max_weight"]))
    return {
        "behavior": behavior,
        "success": success,
        "habit_delta": updated - current,
        "habit_before": current,
        "habit_after": updated,
    }


def apply_habit(instance_dir, behavior, success=True, repetition_index=0, params=None, params_path=None):
    """Apply the habit weight update through the shared behavior API."""
    result = habit_delta(instance_dir, behavior, success, repetition_index, params, params_path)
    behavior_api.apply_reward(
        instance_dir,
        behavior,
        dopamine_delta=0,
        habit_delta=result["habit_delta"],
    )
    return result


def switching_cost(instance_dir, next_action, interrupted=False, params=None, params_path=None):
    """Return the energy cost of switching from the current action."""
    params = params or load_params(params_path)
    switching = params["switching"]
    energy_data = behavior_api.get_energy(instance_dir)
    current_action = energy_data.get("current_action")
    if current_action in {None, "null", next_action}:
        return {
            "from": current_action,
            "to": next_action,
            "cost": 0,
            "affordable": True,
            "reason": "无需切换",
        }
    behaviors = behavior_api.load_behaviors(instance_dir)
    next_fields = behaviors.get(next_action, {})
    category = next_fields.get("功能分类", "生活")
    cost = to_int(switching["base_cost"], 2) + to_int(switching["category_penalty"].get(category, 2), 2)
    if interrupted:
        cost += to_int(switching["interrupt_penalty"], 2)
    cost = min(to_int(switching["max_cost"], 10), cost)
    energy = to_int(energy_data.get("energy", 50), 50)
    return {
        "from": current_action,
        "to": next_action,
        "category": category,
        "cost": cost,
        "affordable": cost <= energy,
        "reason": "行为切换存在精力成本",
    }


def refuse_or_appease(instance_dir, request, appeasement_units=0, params=None, params_path=None):
    """Decide whether to accept a request and how much appeasement is needed."""
    params = params or load_params(params_path)
    refusal = params["refusal"]
    energy = to_int(behavior_api.get_energy(instance_dir).get("energy", 50), 50)
    if energy < to_int(refusal["min_energy_to_accept"], 20):
        return {
            "accepted": False,
            "reason": "精力不允许",
            "appeasement_needed": 0,
            "appeasement_units": to_float(appeasement_units),
            "ready": False,
        }
    markers = refusal.get("autonomy_markers", [])
    matched = [marker for marker in markers if marker in str(request)]
    if matched:
        needed = to_float(refusal["appeasement_needed"], 1.0)
        auto_after = to_float(refusal["auto_accept_after_units"], 3.0)
        ready = to_float(appeasement_units) >= needed or to_float(appeasement_units) >= auto_after
        return {
            "accepted": ready,
            "reason": "请求违背自主性" if not ready else "已哄好",
            "matched_markers": matched,
            "appeasement_needed": needed,
            "appeasement_units": to_float(appeasement_units),
            "ready": ready,
        }
    return {
        "accepted": True,
        "reason": "可以处理",
        "appeasement_needed": 0,
        "appeasement_units": to_float(appeasement_units),
        "ready": True,
    }


def emotional_behavior_rule(instance_dir, params=None, params_path=None):
    """Map current PAD state to an emotional behavior suggestion and modifiers."""
    params = params or load_params(params_path)
    emotion = behavior_api.get_emotion(instance_dir)
    pleasure = to_int(emotion.get("P", 50), 50)
    arousal = to_int(emotion.get("A", 50), 50)
    dominance = to_int(emotion.get("D", 50), 50)
    emotion_params = params["emotion_behavior"]
    p_low = to_int(emotion_params["P_low_threshold"], 40)
    a_high = to_int(emotion_params["A_high_threshold"], 70)
    d_high = to_int(emotion_params["D_high_threshold"], 70)

    if pleasure < p_low and arousal >= a_high:
        state = "烦躁"
    elif pleasure < p_low:
        state = "低落"
    elif arousal >= a_high:
        state = "激动"
    else:
        state = "平静"

    return {
        "state": state,
        "P": pleasure,
        "A": arousal,
        "D": dominance,
        "small_behavior": emotion_params["small_behaviors"].get(state),
        "modifiers": {
            "recovery_bonus": 10 if pleasure < p_low else 0,
            "creative_bonus": 5 if arousal >= a_high else 0,
            "expression_bonus": 5 if dominance >= d_high else 0,
        },
    }


def decide_deep(instance_dir, preference=None, pending_events=0, params=None, params_path=None):
    """Choose a behavior with deepened rules without persisting the decision."""
    params = params or load_params(params_path)
    energy_data = behavior_api.get_energy(instance_dir)
    energy = to_int(energy_data.get("energy", 50), 50)
    current_action = energy_data.get("current_action")
    emotional = emotional_behavior_rule(instance_dir, params)
    behaviors = behavior_api.load_behaviors(instance_dir)
    if not behaviors:
        return {"action": None, "reason": "no behaviors defined"}

    if energy < to_int(params["energy"]["low_threshold"], 30):
        candidates = [
            (name, fields, to_int(fields.get("恢复精力", 0)))
            for name, fields in behaviors.items()
            if to_int(fields.get("恢复精力", 0)) > 0
        ]
        if candidates:
            name, fields, recovery = max(candidates, key=lambda item: item[2])
            return {
                "action": name,
                "reason": "低精力选择恢复行为",
                "emotional_state": emotional["state"],
                "score": recovery,
            }

    best_name = None
    best_score = -1e9
    best_reason = "no affordable behavior"
    for name, fields in behaviors.items():
        cost = to_int(fields.get("精力消耗", 0))
        switch = switching_cost(instance_dir, name, params=params)
        total_cost = cost + switch["cost"]
        if total_cost > energy:
            continue
        category = fields.get("功能分类", "")
        score = (
            to_int(fields.get("习惯权重", 0)) * 2
            + to_int(fields.get("多巴胺饱和度", 0))
            + emotional["modifiers"]["recovery_bonus"] * (1 if to_int(fields.get("恢复精力", 0)) > 0 else 0)
            + emotional["modifiers"]["creative_bonus"] * (1 if category in {"创作", "娱乐"} else 0)
            + emotional["modifiers"]["expression_bonus"] * (1 if category in {"创作", "社交"} else 0)
            - switch["cost"]
        )
        if preference and (preference in name or preference in category):
            score += 5
        if int(pending_events or 0) > 0 and category == "社交":
            score += 8
        if score > best_score:
            best_score = score
            best_name = name
            best_reason = f"score {round(score, 1)}, switch cost {switch['cost']}"

    return {
        "action": best_name,
        "reason": best_reason,
        "emotional_state": emotional["state"],
        "score": round(best_score, 1) if best_name else None,
        "current_action": current_action,
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether layer-deepening behavior rules")
    subparsers = parser.add_subparsers(dest="command", required=True)

    energy_parser = subparsers.add_parser("energy", help="compute or apply energy change")
    energy_parser.add_argument("--instance", required=True)
    energy_parser.add_argument("--action", required=True)
    energy_parser.add_argument("--success", action="store_true")
    energy_parser.add_argument("--apply", action="store_true")
    energy_parser.add_argument("--params", default=None)

    dopamine_parser = subparsers.add_parser("dopamine", help="compute or apply dopamine reward")
    dopamine_parser.add_argument("--instance", required=True)
    dopamine_parser.add_argument("--behavior", required=True)
    dopamine_parser.add_argument("--repetition-index", type=int, default=0)
    dopamine_parser.add_argument("--apply", action="store_true")
    dopamine_parser.add_argument("--params", default=None)

    habit_parser = subparsers.add_parser("habit", help="compute or apply habit weight update")
    habit_parser.add_argument("--instance", required=True)
    habit_parser.add_argument("--behavior", required=True)
    habit_parser.add_argument("--success", action="store_true")
    habit_parser.add_argument("--repetition-index", type=int, default=0)
    habit_parser.add_argument("--apply", action="store_true")
    habit_parser.add_argument("--params", default=None)

    switch_parser = subparsers.add_parser("switch", help="compute switching cost")
    switch_parser.add_argument("--instance", required=True)
    switch_parser.add_argument("--action", required=True)
    switch_parser.add_argument("--interrupted", action="store_true")
    switch_parser.add_argument("--params", default=None)

    refuse_parser = subparsers.add_parser("refuse", help="refuse or appease decision")
    refuse_parser.add_argument("--instance", required=True)
    refuse_parser.add_argument("--request", required=True)
    refuse_parser.add_argument("--appeasement-units", type=float, default=0)
    refuse_parser.add_argument("--params", default=None)

    emotion_parser = subparsers.add_parser("emotion", help="emotional behavior rule")
    emotion_parser.add_argument("--instance", required=True)
    emotion_parser.add_argument("--params", default=None)

    decide_parser = subparsers.add_parser("decide", help="deep behavior decision")
    decide_parser.add_argument("--instance", required=True)
    decide_parser.add_argument("--preference", default=None)
    decide_parser.add_argument("--pending-events", type=int, default=0)
    decide_parser.add_argument("--params", default=None)

    args = parser.parse_args()

    if args.command == "energy":
        result = apply_energy(args.instance, args.action, args.success, params_path=args.params) if args.apply else energy_change(args.instance, args.action, args.success, params_path=args.params)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "dopamine":
        result = apply_dopamine(args.instance, args.behavior, args.repetition_index, params_path=args.params) if args.apply else dopamine_delta(args.instance, args.behavior, args.repetition_index, params_path=args.params)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "habit":
        result = apply_habit(args.instance, args.behavior, args.success, args.repetition_index, params_path=args.params) if args.apply else habit_delta(args.instance, args.behavior, args.success, args.repetition_index, params_path=args.params)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "switch":
        print(json.dumps(switching_cost(args.instance, args.action, args.interrupted, params_path=args.params), ensure_ascii=False, indent=2))
    elif args.command == "refuse":
        print(json.dumps(refuse_or_appease(args.instance, args.request, args.appeasement_units, params_path=args.params), ensure_ascii=False, indent=2))
    elif args.command == "emotion":
        print(json.dumps(emotional_behavior_rule(args.instance, params_path=args.params), ensure_ascii=False, indent=2))
    elif args.command == "decide":
        print(json.dumps(decide_deep(args.instance, args.preference, args.pending_events, params_path=args.params), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
