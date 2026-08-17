#!/usr/bin/env python3
"""Normalize common chat exports into a simple JSON format for persona extraction."""

import argparse
import json
import re
from pathlib import Path


def normalize_json(data):
    """Normalize a parsed JSON chat structure into message records."""
    if isinstance(data, dict):
        data = data.get("messages", data.get("data", []))
    if not isinstance(data, list):
        return []

    records = []
    for item in data:
        if not isinstance(item, dict):
            continue
        sender = item.get("sender") or item.get("from") or item.get("name") or item.get("user") or "unknown"
        text = item.get("text") or item.get("content") or item.get("message") or ""
        timestamp = item.get("timestamp") or item.get("time") or ""
        records.append({"sender": str(sender), "timestamp": str(timestamp), "text": str(text)})
    return records


def parse_text_line(line):
    """Parse one plain-text chat line into sender and text."""
    line = line.strip()
    match = re.match(r"^(?:\[(.+?)\]\s*)?([^:：]+)[:：]\s*(.+)$", line)
    if match:
        return match.group(1) or "", match.group(2).strip(), match.group(3).strip()
    return "", "unknown", line


def normalize_text(text):
    """Normalize plain-text chat lines into message records."""
    records = []
    for line in text.splitlines():
        timestamp, sender, message = parse_text_line(line)
        if message:
            records.append({"sender": sender, "timestamp": timestamp, "text": message})
    return records


def enqueue_records(records, instance, channel, batch_id, state_dir):
    """Enqueue normalized records into the perception inbox."""
    from perception_api import enqueue

    outcomes = {}
    for record in records:
        result = enqueue(
            instance,
            channel,
            record["text"],
            sender=record["sender"],
            batch_id=batch_id,
            state_dir=state_dir,
        )
        outcome = result["outcome"]
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
    return outcomes


def main():
    parser = argparse.ArgumentParser(description="Normalize chat exports for persona extraction")
    parser.add_argument("input", help="path to chat export, JSON or plain text")
    parser.add_argument("--output", default="tmp/chat-normalized.json", help="output JSON path")
    parser.add_argument("--max", type=int, default=0, help="keep only the first N messages")
    parser.add_argument("--inbox", action="store_true", help="enqueue records into the perception inbox")
    parser.add_argument("--instance", default=None, help="digital-life instance path")
    parser.add_argument("--channel", default="dialogue", help="perception channel for inbox records")
    parser.add_argument("--batch-id", default=None, help="shared batch id for inbox records")
    parser.add_argument("--state-dir", default=None, help="perception runtime state directory")
    args = parser.parse_args()

    source = Path(args.input)
    if not source.is_file():
        raise SystemExit(f"input not found: {source}")

    raw = source.read_text(encoding="utf-8")
    if source.suffix.lower() == ".json":
        records = normalize_json(json.loads(raw))
    else:
        records = normalize_text(raw)

    if args.max > 0:
        records = records[: args.max]

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.inbox:
        if not args.instance:
            raise SystemExit("--instance is required with --inbox")
        outcomes = enqueue_records(records, args.instance, args.channel, args.batch_id, args.state_dir)
        print(f"normalized {len(records)} messages to {output}")
        print(json.dumps(outcomes, ensure_ascii=False))
    else:
        print(f"normalized {len(records)} messages to {output}")


if __name__ == "__main__":
    main()
