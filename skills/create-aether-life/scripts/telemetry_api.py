#!/usr/bin/env python3
"""Performance and cost telemetry for Aether heartbeat runs."""

import argparse
import datetime
import json
import sys
import uuid
from pathlib import Path


def telemetry_dir(instance_dir, runtime_dir=None):
    """Return the telemetry directory for an instance."""
    if runtime_dir:
        return Path(runtime_dir) / "telemetry"
    return Path("tmp") / "telemetry"


def telemetry_path(instance_dir, runtime_dir=None):
    """Return the JSONL telemetry file for an instance."""
    return telemetry_dir(instance_dir, runtime_dir) / f"{Path(instance_dir).name}.jsonl"


def record(
    instance_dir,
    event_type,
    duration_ms=0,
    input_tokens=0,
    output_tokens=0,
    estimated_cost=0.0,
    payload=None,
    runtime_dir=None,
):
    """Append one telemetry event."""
    entry = {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "instance": Path(instance_dir).name,
        "event_type": event_type,
        "duration_ms": int(duration_ms),
        "input_tokens": int(input_tokens),
        "output_tokens": int(output_tokens),
        "estimated_cost": round(float(estimated_cost), 6),
        "payload": payload or {},
    }
    path = telemetry_path(instance_dir, runtime_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read_entries(instance_dir, runtime_dir=None):
    """Read all telemetry entries for an instance."""
    path = telemetry_path(instance_dir, runtime_dir)
    if not path.is_file():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entries.append(json.loads(line))
    return entries


def summary(instance_dir, runtime_dir=None):
    """Return aggregate telemetry summary."""
    entries = read_entries(instance_dir, runtime_dir)
    by_event_type = {}
    total_duration_ms = 0
    total_input_tokens = 0
    total_output_tokens = 0
    total_cost = 0.0
    for entry in entries:
        event_type = entry.get("event_type", "unknown")
        by_event_type[event_type] = by_event_type.get(event_type, 0) + 1
        total_duration_ms += int(entry.get("duration_ms", 0))
        total_input_tokens += int(entry.get("input_tokens", 0))
        total_output_tokens += int(entry.get("output_tokens", 0))
        total_cost += float(entry.get("estimated_cost", 0.0))
    return {
        "instance": Path(instance_dir).name,
        "total_events": len(entries),
        "total_duration_ms": total_duration_ms,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "total_cost": round(total_cost, 6),
        "by_event_type": by_event_type,
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether performance and cost telemetry")
    subparsers = parser.add_subparsers(dest="command", required=True)

    record_parser = subparsers.add_parser("record", help="append one telemetry event")
    record_parser.add_argument("--instance", required=True)
    record_parser.add_argument("--event-type", required=True)
    record_parser.add_argument("--duration-ms", type=int, default=0)
    record_parser.add_argument("--input-tokens", type=int, default=0)
    record_parser.add_argument("--output-tokens", type=int, default=0)
    record_parser.add_argument("--estimated-cost", type=float, default=0.0)
    record_parser.add_argument("--payload", default="{}")
    record_parser.add_argument("--runtime-dir", default=None)

    summary_parser = subparsers.add_parser("summary", help="show telemetry summary")
    summary_parser.add_argument("--instance", required=True)
    summary_parser.add_argument("--runtime-dir", default=None)

    args = parser.parse_args()

    if args.command == "record":
        try:
            payload = json.loads(args.payload)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"invalid payload JSON: {exc}")
        entry = record(
            args.instance,
            args.event_type,
            args.duration_ms,
            args.input_tokens,
            args.output_tokens,
            args.estimated_cost,
            payload,
            args.runtime_dir,
        )
        print(json.dumps(entry, ensure_ascii=False, indent=2))
    elif args.command == "summary":
        print(json.dumps(summary(args.instance, args.runtime_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
