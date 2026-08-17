#!/usr/bin/env python3
"""Behavior time simulation for Aether heartbeat execution."""

import argparse
import datetime
import json
import random
import sys
from pathlib import Path

import behavior_api

DIFFICULTY_BASE_SECONDS = {
    1: 300,
    2: 600,
    3: 1200,
    4: 2100,
    5: 3600,
}

CATEGORY_FACTORS = {
    "生活": 0.9,
    "学习": 1.1,
    "社交": 1.0,
    "创作": 1.15,
    "娱乐": 0.85,
}


def to_int(value, default=0):
    """Convert a behavior field value to int safely."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def estimate_duration_seconds(fields, speed=1.0, seed=None, ai_duration_seconds=None):
    """Estimate behavior duration from library fields and optional AI override."""
    speed = max(float(speed), 0.01)
    if ai_duration_seconds is not None:
        duration = max(30, int(round(float(ai_duration_seconds) / speed)))
        factors = {"ai_duration_seconds": float(ai_duration_seconds)}
        return duration, factors

    difficulty = min(5, max(1, to_int(fields.get("挑战难度"), 1)))
    energy_cost = to_int(fields.get("精力消耗"), 0)
    recovery = to_int(fields.get("恢复精力"), 0)
    category = fields.get("功能分类", "")
    activity = fields.get("活动目录", "")
    completion = fields.get("完成标准", "")

    base = DIFFICULTY_BASE_SECONDS.get(difficulty, 1200)
    energy_ratio = 1 + max(0, energy_cost - recovery) / 40.0
    category_factor = CATEGORY_FACTORS.get(category, 1.0)
    completion_factor = 1.05 if len(completion) >= 30 else 1.0
    activity_factor = 0.8 if ("睡眠" in activity or "休息" in activity) else 1.0

    rng = random.Random(seed)
    jitter = rng.uniform(0.95, 1.1)
    raw = base * energy_ratio * category_factor * completion_factor * activity_factor / speed
    duration = max(30, int(round(raw * jitter)))

    factors = {
        "difficulty": difficulty,
        "energy_cost": energy_cost,
        "recovery": recovery,
        "category": category,
        "activity": activity,
        "completion_length": len(completion),
        "base_seconds": base,
        "jitter": round(jitter, 4),
    }
    return duration, factors


def simulate_behavior_time(instance_dir, behavior, speed=1.0, seed=None, duration_seconds=None):
    """Simulate behavior time and write start/end times to energy.json."""
    behaviors = behavior_api.load_behaviors(instance_dir)
    if behavior not in behaviors:
        raise SystemExit(f"behavior not found: {behavior}")

    fields = behaviors[behavior]
    duration, factors = estimate_duration_seconds(fields, speed, seed, duration_seconds)
    now = datetime.datetime.now().astimezone()
    end = now + datetime.timedelta(seconds=duration)
    start_text = now.isoformat(timespec="seconds")
    end_text = end.isoformat(timespec="seconds")

    data = behavior_api.update_energy(
        instance_dir,
        current_action=behavior,
        action_start_time=start_text,
        action_end_time=end_text,
    )
    return {
        "behavior": behavior,
        "duration_seconds": duration,
        "estimated_by": "ai" if duration_seconds is not None else "heuristic",
        "factors": factors,
        "action_start_time": data["action_start_time"],
        "action_end_time": data["action_end_time"],
        "energy": data["energy"],
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether behavior time simulation")
    parser.add_argument("--instance", required=True, help="path to digital-life instance")
    parser.add_argument("--behavior", required=True, help="behavior name from behaviors.md")
    parser.add_argument("--speed", type=float, default=1.0, help="time rate, defaults to 1.0")
    parser.add_argument("--seed", type=int, default=None, help="random seed for jitter")
    parser.add_argument("--duration-seconds", type=float, default=None, help="AI-provided duration override")
    args = parser.parse_args()

    result = simulate_behavior_time(
        args.instance,
        args.behavior,
        speed=args.speed,
        seed=args.seed,
        duration_seconds=args.duration_seconds,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
