#!/usr/bin/env python3
"""Layer-deepening heartbeat runtime: dynamic intervals, goal autonomy, logs and alerts."""

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

import behavior_api
import goals_api

DEFAULT_INTERVAL_PARAMS = {
    "base_minutes": 15,
    "active_minutes": 10,
    "sleep_minutes": 30,
    "event_minutes": 5,
    "low_energy_minutes": 30,
    "high_arousal_minutes": 10,
    "min_minutes": 5,
    "max_minutes": 60,
    "pending_event_threshold": 1,
    "low_energy_threshold": 30,
    "high_arousal_threshold": 70,
    "active_start_hour": 8,
    "active_end_hour": 23,
}

DEFAULT_GOAL_PARAMS = {
    "max_active_weekly": 3,
    "complete_progress": "100%",
    "approve_when_weekly_empty": True,
    "approve_keywords": ["学习", "创作", "整理", "社交", "健康"],
}

ALERT_THRESHOLD = 3


def now_iso(now=None):
    """Return an ISO timestamp with seconds."""
    if now is None:
        return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    if isinstance(now, str):
        return now
    return now.isoformat(timespec="seconds")


def parse_hour(timestamp):
    """Extract hour from a timestamp string or datetime."""
    try:
        if isinstance(timestamp, datetime.datetime):
            return timestamp.hour
        value = datetime.datetime.fromisoformat(str(timestamp))
        return value.hour
    except (TypeError, ValueError):
        return None


def is_sleep_period(timestamp, params=None):
    """Return True when the timestamp falls in the sleep window."""
    params = params or DEFAULT_INTERVAL_PARAMS
    hour = parse_hour(timestamp)
    if hour is None:
        return False
    start = int(params.get("active_start_hour", 8))
    end = int(params.get("active_end_hour", 23))
    return hour < start or hour >= end


def load_params(defaults, params_path=None):
    """Merge defaults with an optional JSON override file."""
    merged = dict(defaults)
    if not params_path:
        return merged
    path = Path(params_path)
    if not path.is_file():
        return merged
    data = json.loads(path.read_text(encoding="utf-8"))
    merged.update(data)
    return merged


def runtime_dir_for(instance_dir, runtime_dir=None):
    """Return the deepening runtime directory for an instance."""
    base = Path(runtime_dir) if runtime_dir else Path("tmp") / "runtime" / Path(instance_dir).name
    return base / "deepening"


def next_interval_minutes(
    instance_dir,
    now=None,
    pending_events=0,
    current_action=None,
    params=None,
    params_path=None,
):
    """Compute the next heartbeat interval from state and parameters."""
    params = load_params(DEFAULT_INTERVAL_PARAMS, params_path)

    if is_sleep_period(now or datetime.datetime.now().astimezone(), params):
        return int(params["sleep_minutes"])

    energy = behavior_api.get_energy(instance_dir).get("energy", 50)
    emotion = behavior_api.get_emotion(instance_dir)
    try:
        arousal = int(emotion.get("A", 50) or 50)
    except (TypeError, ValueError):
        arousal = 50

    candidates = [int(params["base_minutes"])]
    if int(pending_events or 0) >= int(params["pending_event_threshold"]):
        candidates.append(int(params["event_minutes"]))
    if int(energy) < int(params["low_energy_threshold"]):
        candidates.append(int(params["low_energy_minutes"]))
    if arousal >= int(params["high_arousal_threshold"]):
        candidates.append(int(params["high_arousal_minutes"]))
    if current_action:
        candidates.append(int(params["active_minutes"]))

    interval = min(candidates)
    interval = max(int(params["min_minutes"]), min(int(params["max_minutes"]), interval))
    return {
        "interval_minutes": interval,
        "sleep": False,
        "energy": energy,
        "arousal": arousal,
        "pending_events": int(pending_events or 0),
        "current_action": current_action,
        "factors": candidates,
    }


def heartbeat_log_path(instance_dir, runtime_dir=None):
    """Return the heartbeat JSONL log path."""
    return runtime_dir_for(instance_dir, runtime_dir) / "heartbeat" / "heartbeat-log.jsonl"


def log_heartbeat(instance_dir, status, details=None, now=None, runtime_dir=None):
    """Append one heartbeat record to the JSONL log."""
    record = {
        "timestamp": now_iso(now),
        "status": status,
        "details": details or {},
    }
    path = heartbeat_log_path(instance_dir, runtime_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return path


def read_heartbeat_log(instance_dir, limit=100, runtime_dir=None):
    """Return the newest heartbeat log records."""
    path = heartbeat_log_path(instance_dir, runtime_dir)
    records = []
    if not path.is_file():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records[-limit:]


def consecutive_failures(instance_dir, runtime_dir=None):
    """Return the number of trailing failed heartbeat records."""
    count = 0
    for record in reversed(read_heartbeat_log(instance_dir, limit=1000, runtime_dir=runtime_dir)):
        if record.get("status") == "failed":
            count += 1
        else:
            break
    return count


def alerts_path(instance_dir, runtime_dir=None):
    """Return the alerts JSON path."""
    return runtime_dir_for(instance_dir, runtime_dir) / "heartbeat" / "alerts.json"


def load_alerts(instance_dir, runtime_dir=None):
    """Load alerts data."""
    path = alerts_path(instance_dir, runtime_dir)
    if not path.is_file():
        return {"alerts": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_alerts(instance_dir, data, runtime_dir=None):
    """Save alerts data."""
    path = alerts_path(instance_dir, runtime_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def raise_alert(instance_dir, kind, message, now=None, runtime_dir=None, dedupe=True):
    """Write one alert; dedupe open alerts of the same kind when requested."""
    data = load_alerts(instance_dir, runtime_dir)
    if dedupe and any(item.get("kind") == kind and item.get("status") == "open" for item in data["alerts"]):
        return next(item for item in data["alerts"] if item.get("kind") == kind and item.get("status") == "open")
    timestamp = now_iso(now)
    stamp = re.sub(r"\D", "", timestamp)
    alert = {
        "id": f"AL-{stamp}-{len(data['alerts']) + 1:03d}",
        "timestamp": timestamp,
        "kind": kind,
        "message": message,
        "status": "open",
    }
    data["alerts"].append(alert)
    save_alerts(instance_dir, data, runtime_dir)
    return alert


def resolve_alert(instance_dir, alert_id, resolution, now=None, runtime_dir=None):
    """Mark one open alert as resolved."""
    data = load_alerts(instance_dir, runtime_dir)
    for alert in data["alerts"]:
        if alert["id"] == alert_id:
            alert["status"] = "resolved"
            alert["resolution"] = resolution
            alert["resolved_at"] = now_iso(now)
            save_alerts(instance_dir, data, runtime_dir)
            return alert
    raise SystemExit(f"alert not found: {alert_id}")


def check_failures_and_alert(instance_dir, runtime_dir=None, threshold=ALERT_THRESHOLD):
    """Raise an alert when consecutive heartbeat failures reach the threshold."""
    count = consecutive_failures(instance_dir, runtime_dir)
    if count >= threshold:
        alert = raise_alert(
            instance_dir,
            "heartbeat-failure",
            f"连续 {count} 次心跳失败，需要人工干预",
            runtime_dir=runtime_dir,
        )
        return {"failures": count, "alert": alert}
    return {"failures": count, "alert": None}


def propose_observation(instance_dir, observation, reason, importance=60, now=None, runtime_dir=None):
    """Propose a goal from a heartbeat observation using the shared goal API."""
    proposal = goals_api.propose(instance_dir, observation, reason, importance=importance)
    decision = {
        "timestamp": now_iso(now),
        "type": "propose",
        "proposal_id": proposal["id"],
        "title": observation,
        "reason": reason,
    }
    path = runtime_dir_for(instance_dir, runtime_dir) / "goals" / "goal-decisions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(decision, ensure_ascii=False) + "\n")
    return decision


def autonomous_goal_decisions(instance_dir, now=None, params=None, params_path=None, runtime_dir=None):
    """Complete finished weekly goals and approve eligible proposals."""
    params = load_params(DEFAULT_GOAL_PARAMS, params_path)
    goals = goals_api.get_goals(instance_dir)
    decisions = []

    complete_progress = params["complete_progress"].rstrip("%")
    for goal_id, fields in goals.get("weekly", {}).items():
        progress = str(fields.get("进度", "")).rstrip("%")
        if fields.get("状态") == "active" and progress == complete_progress:
            updated = goals_api.update_goal(instance_dir, goal_id, status="completed")
            decisions.append(
                {
                    "timestamp": now_iso(now),
                    "type": "complete",
                    "goal_id": goal_id,
                    "title": updated.get("目标"),
                }
            )

    goals = goals_api.get_goals(instance_dir)
    active_weekly = [
        goal_id
        for goal_id, fields in goals.get("weekly", {}).items()
        if fields.get("状态") == "active"
    ]
    keywords = params.get("approve_keywords", [])
    for proposal_id, fields in goals.get("proposals", {}).items():
        if fields.get("状态") != "proposed":
            continue
        if len(active_weekly) >= int(params["max_active_weekly"]):
            break
        reason = fields.get("理由", "")
        title = fields.get("提案", "")
        eligible = any(keyword in reason or keyword in title for keyword in keywords)
        if params.get("approve_when_weekly_empty") and not active_weekly:
            eligible = True
        if not eligible:
            continue
        approved = goals_api.approve(instance_dir, proposal_id, target="weekly")
        active_weekly.append(approved["id"])
        decisions.append(
            {
                "timestamp": now_iso(now),
                "type": "approve",
                "proposal_id": proposal_id,
                "goal_id": approved["id"],
                "title": approved.get("目标"),
            }
        )

    if decisions:
        path = runtime_dir_for(instance_dir, runtime_dir) / "goals" / "goal-decisions.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            for decision in decisions:
                handle.write(json.dumps(decision, ensure_ascii=False) + "\n")
    return decisions


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether layer-deepening heartbeat runtime")
    subparsers = parser.add_subparsers(dest="command", required=True)

    interval_parser = subparsers.add_parser("interval", help="compute dynamic heartbeat interval")
    interval_parser.add_argument("--instance", required=True)
    interval_parser.add_argument("--now", default=None)
    interval_parser.add_argument("--pending-events", type=int, default=0)
    interval_parser.add_argument("--current-action", default=None)
    interval_parser.add_argument("--params", default=None)

    log_parser = subparsers.add_parser("log", help="append a heartbeat log record")
    log_parser.add_argument("--instance", required=True)
    log_parser.add_argument("--status", required=True, choices=["ok", "failed", "skipped"])
    log_parser.add_argument("--details", default="{}")
    log_parser.add_argument("--now", default=None)
    log_parser.add_argument("--runtime-dir", default=None)

    log_list_parser = subparsers.add_parser("log-list", help="show heartbeat log records")
    log_list_parser.add_argument("--instance", required=True)
    log_list_parser.add_argument("--limit", type=int, default=20)
    log_list_parser.add_argument("--runtime-dir", default=None)

    alert_parser = subparsers.add_parser("alert", help="raise a heartbeat alert")
    alert_parser.add_argument("--instance", required=True)
    alert_parser.add_argument("--kind", required=True)
    alert_parser.add_argument("--message", required=True)
    alert_parser.add_argument("--runtime-dir", default=None)

    alert_list_parser = subparsers.add_parser("alerts", help="list alerts")
    alert_list_parser.add_argument("--instance", required=True)
    alert_list_parser.add_argument("--runtime-dir", default=None)

    alert_resolve_parser = subparsers.add_parser("resolve-alert", help="resolve an alert")
    alert_resolve_parser.add_argument("--instance", required=True)
    alert_resolve_parser.add_argument("--id", required=True)
    alert_resolve_parser.add_argument("--resolution", required=True)
    alert_resolve_parser.add_argument("--runtime-dir", default=None)

    check_parser = subparsers.add_parser("check-failures", help="check consecutive failures and alert")
    check_parser.add_argument("--instance", required=True)
    check_parser.add_argument("--runtime-dir", default=None)

    propose_parser = subparsers.add_parser("propose", help="propose a goal from an observation")
    propose_parser.add_argument("--instance", required=True)
    propose_parser.add_argument("--observation", required=True)
    propose_parser.add_argument("--reason", required=True)
    propose_parser.add_argument("--importance", type=int, default=60)
    propose_parser.add_argument("--runtime-dir", default=None)

    manage_parser = subparsers.add_parser("manage-goals", help="run autonomous goal decisions")
    manage_parser.add_argument("--instance", required=True)
    manage_parser.add_argument("--params", default=None)
    manage_parser.add_argument("--runtime-dir", default=None)

    args = parser.parse_args()

    if args.command == "interval":
        result = next_interval_minutes(
            args.instance,
            now=args.now,
            pending_events=args.pending_events,
            current_action=args.current_action,
            params_path=args.params,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "log":
        details = json.loads(args.details)
        path = log_heartbeat(args.instance, args.status, details, args.now, args.runtime_dir)
        print(f"logged: {path}")
    elif args.command == "log-list":
        print(json.dumps(read_heartbeat_log(args.instance, args.limit, args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "alert":
        print(json.dumps(raise_alert(args.instance, args.kind, args.message, runtime_dir=args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "alerts":
        print(json.dumps(load_alerts(args.instance, args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "resolve-alert":
        print(json.dumps(resolve_alert(args.instance, args.id, args.resolution, runtime_dir=args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "check-failures":
        print(json.dumps(check_failures_and_alert(args.instance, args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "propose":
        print(json.dumps(propose_observation(args.instance, args.observation, args.reason, args.importance, runtime_dir=args.runtime_dir), ensure_ascii=False, indent=2))
    elif args.command == "manage-goals":
        print(json.dumps(autonomous_goal_decisions(args.instance, params_path=args.params, runtime_dir=args.runtime_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
