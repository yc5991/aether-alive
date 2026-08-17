#!/usr/bin/env python3
"""Mode B dedicated parsers for WeChat, QQ and Telegram chat exports."""

import argparse
import json
import re
import sys
from pathlib import Path

DATE_TIME_PATTERN = r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}\s+\d{1,2}:\d{2}(?::\d{2})?"


def normalize_records(records, channel):
    """Normalize records into sender, timestamp, text and channel."""
    normalized = []
    for record in records:
        normalized.append(
            {
                "sender": str(record.get("sender") or "unknown"),
                "timestamp": str(record.get("timestamp") or ""),
                "text": str(record.get("text") or ""),
                "channel": channel,
            }
        )
    return normalized


def parse_wechat_text(text):
    """Parse WeChat single-line and block exports."""
    records = []
    single = re.compile(rf"^\s*({DATE_TIME_PATTERN})\s+([^:：]+?)[:：]\s*(.*)$")
    block_date = re.compile(rf"^\s*({DATE_TIME_PATTERN})\s*$")
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        match = single.match(line)
        if match:
            records.append(
                {
                    "timestamp": match.group(1).strip(),
                    "sender": match.group(2).strip(),
                    "text": match.group(3).strip(),
                }
            )
            index += 1
            continue
        date_match = block_date.match(line)
        if date_match:
            timestamp = date_match.group(1).strip()
            index += 1
            sender = None
            content = []
            while index < len(lines):
                candidate = lines[index].strip()
                if block_date.match(candidate):
                    break
                if sender is None and candidate:
                    sender = candidate
                elif sender is not None and candidate:
                    content.append(candidate)
                index += 1
            if sender:
                records.append(
                    {
                        "timestamp": timestamp,
                        "sender": sender,
                        "text": " ".join(content),
                    }
                )
            continue
        index += 1
    return normalize_records(records, "wechat")


def parse_qq_text(text):
    """Parse common QQ text exports."""
    records = []
    time_first = re.compile(
        rf"^\s*({DATE_TIME_PATTERN})\s+([^\(]+?)(?:\(([^)]*)\))?\s+(.+)$"
    )
    sender_first = re.compile(
        rf"^\s*([^：:]+?)\s+({DATE_TIME_PATTERN})\s+(.+)$"
    )
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = time_first.match(line)
        if match:
            timestamp = match.group(1).strip()
            sender = match.group(2).strip().rstrip("：:").strip()
            content = match.group(4).strip()
            records.append({"timestamp": timestamp, "sender": sender, "text": content})
            continue
        match = sender_first.match(line)
        if match:
            sender = match.group(1).strip()
            timestamp = match.group(2).strip()
            content = match.group(3).strip()
            records.append({"timestamp": timestamp, "sender": sender, "text": content})
    return normalize_records(records, "qq")


def _sender_name(value):
    """Return a sender display name from Telegram message sender data."""
    if isinstance(value, dict):
        parts = [
            str(value.get("first_name") or ""),
            str(value.get("last_name") or ""),
        ]
        name = " ".join(part for part in parts if part).strip()
        return name or str(value.get("username") or value.get("id") or "unknown")
    return str(value or "unknown")


def _telegram_text(value):
    """Flatten Telegram text which may be a string or entity list."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        chunks = []
        for item in value:
            if isinstance(item, str):
                chunks.append(item)
            elif isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    chunks.append(text)
        return "".join(chunks)
    return ""


def parse_telegram_json(data):
    """Parse Telegram Desktop JSON export into normalized records."""
    records = []
    messages = []
    if isinstance(data, list):
        messages = data
    elif isinstance(data, dict):
        messages = data.get("messages", [])
        if not messages:
            chats = data.get("chats", {})
            if isinstance(chats, dict):
                chats = chats.get("list", [])
            if isinstance(chats, list):
                for chat in chats:
                    if isinstance(chat, dict):
                        messages.extend(chat.get("messages", []))
    for item in messages:
        if not isinstance(item, dict):
            continue
        text = _telegram_text(item.get("text"))
        if not text and item.get("media_type"):
            text = f"[{item.get('media_type')}]"
        records.append(
            {
                "timestamp": str(item.get("date") or ""),
                "sender": _sender_name(item.get("from")),
                "text": text,
            }
        )
    return normalize_records(records, "telegram")


def anonymize_records(records):
    """Map senders to S1/S2 and redact identifiable text patterns."""
    mapping = {}
    next_id = 1
    redacted = []
    email_pattern = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    phone_pattern = re.compile(r"(?<!\d)(?:\+?\d{1,3}[- ]?)?1\d{2}[- ]?\d{4}[- ]?\d{4}(?!\d)")
    id_pattern = re.compile(r"\d{17}[\dXx]")
    for record in records:
        sender = record.get("sender", "unknown")
        if sender not in mapping:
            mapping[sender] = f"S{next_id}"
            next_id += 1
        text = record.get("text", "")
        text = email_pattern.sub("[邮箱]", text)
        text = phone_pattern.sub("[手机号]", text)
        text = id_pattern.sub("[证件号]", text)
        redacted.append({**record, "sender": mapping[sender], "text": text})
    return redacted, mapping


def parse_file(path):
    """Auto-detect export type and parse into normalized records."""
    source = Path(path)
    if not source.is_file():
        raise SystemExit(f"input not found: {source}")
    raw = source.read_text(encoding="utf-8")
    if source.suffix.lower() == ".json":
        return parse_telegram_json(json.loads(raw))
    wechat = parse_wechat_text(raw)
    qq = parse_qq_text(raw)
    if len(wechat) >= len(qq):
        return wechat
    return qq


def save_records(records, output):
    """Write normalized records to a JSON file."""
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether mode B chat export parsers")
    subparsers = parser.add_subparsers(dest="command", required=True)

    parse_parser = subparsers.add_parser("parse", help="auto-detect and parse an export")
    parse_parser.add_argument("--input", required=True)
    parse_parser.add_argument("--output", default="tmp/chat-parsed.json")
    parse_parser.add_argument("--anonymize", action="store_true")

    wechat_parser = subparsers.add_parser("wechat", help="parse a WeChat text export")
    wechat_parser.add_argument("--input", required=True)
    wechat_parser.add_argument("--output", default="tmp/chat-wechat.json")
    wechat_parser.add_argument("--anonymize", action="store_true")

    qq_parser = subparsers.add_parser("qq", help="parse a QQ text export")
    qq_parser.add_argument("--input", required=True)
    qq_parser.add_argument("--output", default="tmp/chat-qq.json")
    qq_parser.add_argument("--anonymize", action="store_true")

    telegram_parser = subparsers.add_parser("telegram", help="parse a Telegram JSON export")
    telegram_parser.add_argument("--input", required=True)
    telegram_parser.add_argument("--output", default="tmp/chat-telegram.json")
    telegram_parser.add_argument("--anonymize", action="store_true")

    args = parser.parse_args()

    if args.command == "parse":
        records = parse_file(args.input)
    elif args.command == "wechat":
        records = parse_wechat_text(Path(args.input).read_text(encoding="utf-8"))
    elif args.command == "qq":
        records = parse_qq_text(Path(args.input).read_text(encoding="utf-8"))
    elif args.command == "telegram":
        records = parse_telegram_json(json.loads(Path(args.input).read_text(encoding="utf-8")))

    if args.anonymize:
        records, mapping = anonymize_records(records)
        print(f"anonymized senders: {json.dumps(mapping, ensure_ascii=False)}")
    path = save_records(records, args.output)
    print(f"parsed {len(records)} messages to {path}")


if __name__ == "__main__":
    main()
