#!/usr/bin/env python3
"""Perception layer interfaces for Aether instances."""

import argparse
import copy
import datetime
import hashlib
import json
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from pathlib import Path

PERCEPTION_DIR = "04_perception"
CAPABILITIES_FILE = "capabilities.json"
CONFIG_FILE = "perception_config.json"
INBOX_FILE = "inbox.json"

DEFAULT_CONFIG = {
    "inbox": {"enabled": True, "max_queue": 200, "history_size": 500},
    "dedup": {"enabled": True, "window_seconds": 300},
    "rate_limit": {
        "enabled": True,
        "default": {"window_seconds": 60, "max_events": 10},
        "strategy": "drop",
        "per_channel": {},
    },
    "retry": {
        "enabled": True,
        "max_attempts": 3,
        "timeout_seconds": 10,
        "backoff_seconds": 1,
    },
    "degrade": {"enabled": True, "confidence": 0.0, "deliver_degraded": True},
    "fusion": {"enabled": True, "window_seconds": 30},
    "audio_mcp": {
        "enabled": False,
        "server": "aether_speech",
        "tool": "transcribe",
        "command": None,
        "args": [],
        "timeout_seconds": 30,
        "default_confidence": 0.9,
    },
}


def now_iso():
    """Return the current time as an ISO timestamp."""
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def epoch_seconds(value):
    """Convert an ISO timestamp to seconds since the epoch."""
    try:
        return datetime.datetime.fromisoformat(value).timestamp()
    except (TypeError, ValueError):
        return 0.0


def load_capabilities(instance_dir):
    """Load the machine-readable capability registry."""
    path = Path(instance_dir) / PERCEPTION_DIR / CAPABILITIES_FILE
    if not path.is_file():
        raise SystemExit(f"capabilities.json not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_config(instance_dir):
    """Load operational limits, falling back to safe defaults."""
    path = Path(instance_dir) / PERCEPTION_DIR / CONFIG_FILE
    config = copy.deepcopy(DEFAULT_CONFIG)
    if not path.is_file():
        return config
    override = json.loads(path.read_text(encoding="utf-8"))
    return merge_config(config, override)


def merge_config(base, override):
    """Recursively merge a config override over its defaults."""
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_config(result[key], value)
        else:
            result[key] = value
    return result


def runtime_dir(instance_dir, state_dir=None):
    """Return the runtime state directory outside the instance."""
    if state_dir:
        return Path(state_dir)
    instance = Path(instance_dir).resolve()
    root = instance.parents[1] if len(instance.parents) > 1 else Path.cwd()
    return root / "tmp" / "runtime" / instance.name / "perception"


def state_path(instance_dir, state_dir=None):
    """Return the inbox state file path."""
    return runtime_dir(instance_dir, state_dir) / INBOX_FILE


def load_state(instance_dir, state_dir=None):
    """Load runtime inbox state without storing memory."""
    path = state_path(instance_dir, state_dir)
    empty = {"version": 1, "items": [], "seen": [], "events": [], "stats": {}}
    if not path.is_file():
        return empty
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return empty
    state.setdefault("items", [])
    state.setdefault("seen", [])
    state.setdefault("events", [])
    state.setdefault("stats", {})
    return state


def save_state(instance_dir, state, state_dir=None):
    """Persist runtime inbox state."""
    path = state_path(instance_dir, state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def find_capability(data, channel):
    """Find a capability by channel name or registry key."""
    for key, value in data.get("capabilities", {}).items():
        if value.get("channel") == channel or key == channel:
            return value
    return None


def capability_status(instance_dir, channel=None):
    """Return capability status for all channels or one channel."""
    data = load_capabilities(instance_dir)
    capabilities = data.get("capabilities", {})
    if channel:
        result = {}
        for key, value in capabilities.items():
            if value.get("channel") == channel or key == channel:
                result[key] = value
        return result
    return capabilities


def build_event(channel, raw, sender=None, batch_id=None, confidence=1.0, parsed=None, **extra):
    """Build one unified perception event."""
    event = {
        "event_id": str(uuid.uuid4()),
        "channel": channel,
        "timestamp": now_iso(),
        "sender": sender or "unknown",
        "raw": raw,
        "parsed": raw if parsed is None else parsed,
        "batch_id": batch_id or str(uuid.uuid4()),
        "confidence": confidence,
    }
    event.update(extra)
    return event


def fingerprint(channel, raw, sender=None, external_id=None):
    """Build a content fingerprint for deduplication."""
    if not isinstance(raw, str):
        raw = json.dumps(raw, ensure_ascii=False, sort_keys=True)
    material = "|".join([str(channel), str(sender or ""), str(external_id or ""), raw])
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def is_duplicate(state, key, config, now=None):
    """Return the original event id for a duplicate fingerprint."""
    window = float(config.get("dedup", {}).get("window_seconds", 300))
    now_ts = epoch_seconds(now or now_iso())
    for seen in reversed(state.get("seen", [])):
        if seen.get("key") != key:
            continue
        if now_ts - epoch_seconds(seen.get("seen_at", now)) <= window:
            return seen.get("event_id") or seen.get("inbox_id")
    return None


def mark_seen(state, key, event_id, seen_at):
    """Record a fingerprint for future deduplication."""
    state.setdefault("seen", []).append({"key": key, "event_id": event_id, "seen_at": seen_at})


def rate_limit_for_channel(config, channel):
    """Return the rate limit for a channel, or None when disabled."""
    rate_limit = config.get("rate_limit", {})
    if not rate_limit.get("enabled", True):
        return None
    per_channel = rate_limit.get("per_channel", {})
    if channel in per_channel:
        return per_channel[channel]
    return rate_limit.get("default")


def count_recent(state, channel, window_seconds, now_ts):
    """Count queued and delivered events inside the window."""
    window = float(window_seconds)
    count = 0
    for item in state.get("items", []):
        if item.get("channel") == channel and item.get("status") in {"queued", "processing"}:
            if now_ts - epoch_seconds(item.get("received_at", now_iso())) <= window:
                count += 1
    for entry in state.get("events", []):
        if entry.get("channel") == channel and entry.get("status") in {"delivered", "degraded"}:
            if now_ts - epoch_seconds(entry.get("received_at", now_iso())) <= window:
                count += 1
    return count


def rate_limit_exceeded(state, channel, config, now=None):
    """Check whether a channel exceeds its configured window limit."""
    limit = rate_limit_for_channel(config, channel)
    if limit is None:
        return False
    now_ts = epoch_seconds(now or now_iso())
    count = count_recent(state, channel, limit.get("window_seconds", 60), now_ts)
    return count >= int(limit.get("max_events", 10))


def prune_state(state, config, now=None):
    """Trim runtime history while preserving queued items."""
    now_ts = epoch_seconds(now or now_iso())
    dedup_window = float(config.get("dedup", {}).get("window_seconds", 300))
    fusion_window = float(config.get("fusion", {}).get("window_seconds", 30))
    keep_window = max(dedup_window, fusion_window, 300)
    state["seen"] = [
        seen
        for seen in state.get("seen", [])
        if now_ts - epoch_seconds(seen.get("seen_at", now)) <= keep_window
    ]
    history = max(1, int(config.get("inbox", {}).get("history_size", 500)))
    active = [item for item in state.get("items", []) if item.get("status") in {"queued", "processing"}]
    done = [item for item in state.get("items", []) if item not in active]
    done.sort(key=lambda item: epoch_seconds(item.get("received_at", now)), reverse=True)
    done = done[: max(0, history - len(active))]
    state["items"] = active + list(reversed(done))
    events = [entry for entry in state.get("events", []) if now_ts - epoch_seconds(entry.get("received_at", now)) <= keep_window]
    state["events"] = events[-history:]


def record_event(state, event, status, inbox_id=None, received_at=None):
    """Record a delivered or suppressed event for stats and batching."""
    state.setdefault("events", []).append(
        {
            "inbox_id": inbox_id,
            "event_id": event.get("event_id"),
            "channel": event.get("channel"),
            "batch_id": event.get("batch_id"),
            "status": status,
            "received_at": received_at or event.get("timestamp"),
            "event": event,
        }
    )


def perceive(instance_dir, channel, raw, sender=None, batch_id=None, confidence=1.0, external_id=None):
    """Build a unified perception event without storing it."""
    data = load_capabilities(instance_dir)
    capability = find_capability(data, channel)
    if capability is None:
        raise SystemExit(f"unknown channel: {channel}")
    if capability.get("status") != "available":
        return build_event(
            channel,
            raw,
            sender,
            batch_id,
            0.0,
            parsed="",
            degraded=True,
            degrade_reason=f"capability status is {capability.get('status')}",
        )
    return build_event(channel, raw, sender, batch_id, confidence)


def enqueue(instance_dir, channel, raw, sender=None, batch_id=None, confidence=1.0, external_id=None, state_dir=None, now=None):
    """Enqueue one passive input item into the inbox."""
    data = load_capabilities(instance_dir)
    capability = find_capability(data, channel)
    if capability is None:
        raise SystemExit(f"unknown channel: {channel}")
    config = load_config(instance_dir)
    state = load_state(instance_dir, state_dir)
    ts = now or now_iso()
    batch = batch_id or str(uuid.uuid4())
    event_id = str(uuid.uuid4())

    if capability.get("status") != "available":
        event = build_event(
            channel,
            raw,
            sender,
            batch,
            0.0,
            parsed="",
            degraded=True,
            degrade_reason=f"capability status is {capability.get('status')}",
            delivered=True,
        )
        record_event(state, event, "degraded", None, ts)
        save_state(instance_dir, state, state_dir)
        return {"outcome": "degraded", "event": event}

    if not config.get("inbox", {}).get("enabled", True):
        return {"outcome": "direct", "event": build_event(channel, raw, sender, batch, confidence, delivered=True)}

    dedup = config.get("dedup", {})
    key = None
    if dedup.get("enabled", True):
        key = fingerprint(channel, raw, sender, external_id)
        duplicate_event_id = is_duplicate(state, key, config, ts)
        if duplicate_event_id:
            event = build_event(
                channel,
                raw,
                sender,
                batch,
                0.0,
                parsed="",
                deduplicated=True,
                dedup_of=duplicate_event_id,
                delivered=False,
            )
            record_event(state, event, "duplicate", None, ts)
            save_state(instance_dir, state, state_dir)
            return {"outcome": "duplicate", "event": event}

    limit = rate_limit_for_channel(config, channel)
    if limit is not None and rate_limit_exceeded(state, channel, config, ts):
        strategy = limit.get("strategy") or config.get("rate_limit", {}).get("strategy", "drop")
        if strategy == "coalesce":
            target = next(
                (item for item in reversed(state.get("items", [])) if item.get("channel") == channel and item.get("status") == "queued"),
                None,
            )
            if target is not None:
                target.setdefault("coalesced", []).append({"raw": raw, "at": ts})
                event = build_event(
                    channel,
                    raw,
                    sender,
                    batch,
                    confidence,
                    rate_limited=True,
                    coalesced_into=target["inbox_id"],
                    delivered=False,
                )
                save_state(instance_dir, state, state_dir)
                return {"outcome": "coalesced", "event": event}
        event = build_event(
            channel,
            raw,
            sender,
            batch,
            0.0,
            parsed="",
            rate_limited=True,
            delivered=False,
        )
        record_event(state, event, "rate_limited", None, ts)
        save_state(instance_dir, state, state_dir)
        return {"outcome": "rate_limited", "event": event}

    queued_count = sum(1 for item in state.get("items", []) if item.get("status") == "queued")
    max_queue = int(config.get("inbox", {}).get("max_queue", 200))
    if queued_count >= max_queue:
        event = build_event(
            channel,
            raw,
            sender,
            batch,
            0.0,
            parsed="",
            degraded=True,
            degrade_reason="inbox full",
            delivered=True,
        )
        record_event(state, event, "degraded", None, ts)
        save_state(instance_dir, state, state_dir)
        return {"outcome": "degraded", "event": event}

    inbox_id = str(uuid.uuid4())
    item = {
        "inbox_id": inbox_id,
        "event_id": event_id,
        "channel": channel,
        "raw": raw,
        "sender": sender or "unknown",
        "batch_id": batch,
        "external_id": external_id,
        "confidence": confidence,
        "received_at": ts,
        "status": "queued",
        "attempts": 0,
        "last_error": None,
    }
    state.setdefault("items", []).append(item)
    if key:
        mark_seen(state, key, event_id, ts)
    prune_state(state, config, ts)
    save_state(instance_dir, state, state_dir)
    event = build_event(
        channel,
        raw,
        sender,
        batch,
        confidence,
        event_id=event_id,
        inbox_id=inbox_id,
        received_at=ts,
        delivered=False,
        status="queued",
    )
    return {"outcome": "queued", "inbox_id": inbox_id, "event": event}


def run_with_timeout(func, item, timeout_seconds):
    """Run a processor with a hard timeout."""
    if timeout_seconds and timeout_seconds > 0:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(func, item)
            try:
                return future.result(timeout=timeout_seconds)
            except FutureTimeout:
                future.cancel()
                raise TimeoutError(f"processor timed out after {timeout_seconds}s")
    return func(item)


def drain(instance_dir, processor=None, limit=None, channel=None, state_dir=None, now=None):
    """Drain queued inputs into unified events with controls."""
    config = load_config(instance_dir)
    state = load_state(instance_dir, state_dir)
    items = [
        item
        for item in state.get("items", [])
        if item.get("status") == "queued" and (channel is None or item.get("channel") == channel)
    ]
    if limit is not None:
        items = items[:limit]

    retry = config.get("retry", {})
    retry_enabled = retry.get("enabled", True)
    max_attempts = max(1, int(retry.get("max_attempts", 1))) if retry_enabled else 1
    timeout_seconds = float(retry.get("timeout_seconds", 0) or 0) if retry_enabled else 0
    backoff_seconds = float(retry.get("backoff_seconds", 0) or 0) if retry_enabled else 0
    ts = now or now_iso()
    results = []

    for item in items:
        item["status"] = "processing"
        item["attempts"] = int(item.get("attempts", 0))
        parsed = item.get("raw")
        confidence = float(item.get("confidence", 1.0))
        error = None
        attempts = 0
        succeeded = False

        for attempt in range(1, max_attempts + 1):
            attempts = attempt
            try:
                output = parsed if processor is None else run_with_timeout(processor, item, timeout_seconds)
                if output is None:
                    raise RuntimeError("processor returned no result")
                if isinstance(output, dict):
                    parsed = output.get("parsed", item.get("raw"))
                    confidence = float(output.get("confidence", item.get("confidence", 1.0)))
                else:
                    parsed = output
                succeeded = True
                break
            except Exception as exc:
                error = str(exc)
                item["last_error"] = error
                if attempt < max_attempts and backoff_seconds > 0:
                    time.sleep(backoff_seconds * attempt)

        item["processed_at"] = ts
        if not succeeded:
            item["status"] = "degraded"
            event = build_event(
                item["channel"],
                item["raw"],
                item.get("sender"),
                item.get("batch_id"),
                float(config.get("degrade", {}).get("confidence", 0.0)),
                parsed="",
                degraded=True,
                degrade_reason=f"processing failed after {attempts} attempts: {error}",
                attempts=attempts,
                inbox_id=item["inbox_id"],
                event_id=item.get("event_id"),
                received_at=item.get("received_at"),
                delivered=bool(config.get("degrade", {}).get("deliver_degraded", True)),
            )
            record_event(state, event, "degraded", item["inbox_id"], item.get("received_at"))
            if event.get("delivered"):
                results.append(event)
            continue

        limit = rate_limit_for_channel(config, item["channel"])
        if limit is not None and rate_limit_exceeded(state, item["channel"], config, ts):
            item["status"] = "rate_limited"
            event = build_event(
                item["channel"],
                item["raw"],
                item.get("sender"),
                item.get("batch_id"),
                0.0,
                parsed="",
                rate_limited=True,
                delivered=False,
                attempts=attempts,
                inbox_id=item["inbox_id"],
                event_id=item.get("event_id"),
                received_at=item.get("received_at"),
            )
            record_event(state, event, "rate_limited", item["inbox_id"], item.get("received_at"))
            results.append(event)
            continue

        item["status"] = "processed"
        event = build_event(
            item["channel"],
            item["raw"],
            item.get("sender"),
            item.get("batch_id"),
            confidence,
            parsed=parsed,
            attempts=attempts,
            inbox_id=item["inbox_id"],
            event_id=item.get("event_id"),
            received_at=item.get("received_at"),
            delivered=True,
        )
        record_event(state, event, "delivered", item["inbox_id"], item.get("received_at"))
        results.append(event)

    prune_state(state, config, ts)
    save_state(instance_dir, state, state_dir)
    return results


def inbox_status(instance_dir, state_dir=None):
    """Return inbox queue statistics."""
    state = load_state(instance_dir, state_dir)
    counts = {}
    per_channel = {}
    for item in state.get("items", []):
        status = item.get("status", "unknown")
        counts[status] = counts.get(status, 0) + 1
        if status == "queued":
            per_channel[item["channel"]] = per_channel.get(item["channel"], 0) + 1
    return {
        "state_path": str(state_path(instance_dir, state_dir)),
        "counts": counts,
        "queued_by_channel": per_channel,
    }


def fuse(events=None, instance_dir=None, batch_id=None, state_dir=None):
    """Group unified events by batch_id without semantic fusion."""
    if events is None:
        if instance_dir is None:
            raise SystemExit("events or instance_dir required")
        state = load_state(instance_dir, state_dir)
        events = [entry.get("event", {}) for entry in state.get("events", [])]

    groups = {}
    for event in events:
        groups.setdefault(event.get("batch_id") or "", []).append(event)

    batches = []
    for batch, group in groups.items():
        first = min(group, key=lambda event: epoch_seconds(event.get("received_at") or event.get("timestamp", "")))
        batches.append(
            {
                "batch_id": batch,
                "event_ids": [event.get("event_id") for event in group],
                "channels": sorted({event.get("channel") for event in group}),
                "received_at": first.get("received_at") or first.get("timestamp"),
                "event_count": len(group),
                "confidence": round(sum(float(event.get("confidence", 0) or 0) for event in group) / len(group), 4),
                "raws": [event.get("raw") for event in group],
            }
        )
    batches.sort(key=lambda batch: batch["received_at"])
    if batch_id is not None:
        return [batch for batch in batches if batch["batch_id"] == batch_id]
    return batches


def recognize_audio(instance_dir, audio_path, sender=None, batch_id=None, transcript=None, state_dir=None):
    """Recognize audio through the configured sound MCP adapter."""
    data = load_capabilities(instance_dir)
    capability = find_capability(data, "audio")
    if capability is None:
        raise SystemExit("unknown channel: audio")
    config = load_config(instance_dir)
    audio_cfg = config.get("audio_mcp", {})
    state = load_state(instance_dir, state_dir)

    if transcript is not None:
        event = build_event(
            "audio",
            str(audio_path),
            sender,
            batch_id,
            float(audio_cfg.get("default_confidence", 0.9)),
            parsed=transcript,
            delivered=True,
        )
        record_event(state, event, "delivered", None)
        save_state(instance_dir, state, state_dir)
        return {"outcome": "recognized", "event": event}

    reason = None
    if capability.get("status") != "available":
        reason = f"capability status is {capability.get('status')}"
    elif not audio_cfg.get("enabled"):
        reason = "audio_mcp not enabled"
    elif not audio_cfg.get("command"):
        reason = "audio_mcp command not configured"

    if reason is not None:
        event = build_event(
            "audio",
            str(audio_path),
            sender,
            batch_id,
            0.0,
            parsed="",
            degraded=True,
            degrade_reason=reason,
            delivered=True,
        )
        record_event(state, event, "degraded", None)
        save_state(instance_dir, state, state_dir)
        return {"outcome": "degraded", "event": event}

    retry = config.get("retry", {})
    retry_enabled = retry.get("enabled", True)
    max_attempts = max(1, int(retry.get("max_attempts", 1))) if retry_enabled else 1
    timeout_seconds = float(audio_cfg.get("timeout_seconds") or retry.get("timeout_seconds", 30)) if retry_enabled else 0
    backoff_seconds = float(retry.get("backoff_seconds", 0) or 0) if retry_enabled else 0
    command = [audio_cfg["command"]] + [str(arg) for arg in audio_cfg.get("args", [])] + [str(audio_path)]
    error = None

    for attempt in range(1, max_attempts + 1):
        try:
            proc = subprocess.run(command, capture_output=True, text=True, timeout=timeout_seconds, encoding="utf-8")
            if proc.returncode != 0:
                detail = (proc.stderr or proc.stdout or "").strip() or f"exit code {proc.returncode}"
                raise RuntimeError(detail)
            stdout = proc.stdout.strip()
            parsed = stdout
            confidence = float(audio_cfg.get("default_confidence", 0.9))
            try:
                payload = json.loads(stdout)
                if isinstance(payload, dict):
                    parsed = payload.get("text") or payload.get("transcript") or payload.get("parsed") or stdout
                    confidence = float(payload.get("confidence", confidence))
            except json.JSONDecodeError:
                pass
            event = build_event(
                "audio",
                str(audio_path),
                sender,
                batch_id,
                confidence,
                parsed=parsed,
                attempts=attempt,
                delivered=True,
            )
            record_event(state, event, "delivered", None)
            save_state(instance_dir, state, state_dir)
            return {"outcome": "recognized", "event": event}
        except Exception as exc:
            error = str(exc)
            if attempt < max_attempts and backoff_seconds > 0:
                time.sleep(backoff_seconds * attempt)

    event = build_event(
        "audio",
        str(audio_path),
        sender,
        batch_id,
        0.0,
        parsed="",
        degraded=True,
        degrade_reason=f"audio MCP failed after {max_attempts} attempts: {error}",
        attempts=max_attempts,
        delivered=True,
    )
    record_event(state, event, "degraded", None)
    save_state(instance_dir, state, state_dir)
    return {"outcome": "degraded", "event": event}


def request_action(instance_dir, channel, content):
    """Request an output action through a perception channel."""
    capabilities = capability_status(instance_dir)
    capability = next((value for value in capabilities.values() if value.get("channel") == channel), None)
    if capability is None:
        raise SystemExit(f"unknown channel: {channel}")
    if capability.get("status") != "available":
        raise SystemExit(f"capability not available: {channel}")
    if capability.get("direction") not in {"output", "bidirectional"}:
        raise SystemExit(f"channel does not support output: {channel}")
    return {
        "channel": channel,
        "action": content,
        "timestamp": now_iso(),
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether perception layer interfaces")
    subparsers = parser.add_subparsers(dest="command", required=True)

    status_parser = subparsers.add_parser("status", help="show capability status")
    status_parser.add_argument("--instance", required=True)
    status_parser.add_argument("--channel", default=None)

    perceive_parser = subparsers.add_parser("perceive", help="build a unified perception event")
    perceive_parser.add_argument("--instance", required=True)
    perceive_parser.add_argument("--channel", required=True)
    perceive_parser.add_argument("--raw", required=True)
    perceive_parser.add_argument("--sender", default=None)
    perceive_parser.add_argument("--batch-id", default=None)
    perceive_parser.add_argument("--confidence", type=float, default=1.0)
    perceive_parser.add_argument("--external-id", default=None)

    enqueue_parser = subparsers.add_parser("enqueue", help="write a passive input into the inbox")
    enqueue_parser.add_argument("--instance", required=True)
    enqueue_parser.add_argument("--channel", required=True)
    enqueue_parser.add_argument("--raw", required=True)
    enqueue_parser.add_argument("--sender", default=None)
    enqueue_parser.add_argument("--batch-id", default=None)
    enqueue_parser.add_argument("--confidence", type=float, default=1.0)
    enqueue_parser.add_argument("--external-id", default=None)
    enqueue_parser.add_argument("--state-dir", default=None)

    drain_parser = subparsers.add_parser("drain", help="drain the inbox into unified events")
    drain_parser.add_argument("--instance", required=True)
    drain_parser.add_argument("--channel", default=None)
    drain_parser.add_argument("--limit", type=int, default=None)
    drain_parser.add_argument("--state-dir", default=None)

    inbox_parser = subparsers.add_parser("inbox-status", help="show inbox queue statistics")
    inbox_parser.add_argument("--instance", required=True)
    inbox_parser.add_argument("--state-dir", default=None)

    fuse_parser = subparsers.add_parser("fuse", help="group events by batch_id")
    fuse_parser.add_argument("--instance", required=True)
    fuse_parser.add_argument("--batch-id", default=None)
    fuse_parser.add_argument("--state-dir", default=None)

    audio_parser = subparsers.add_parser("recognize-audio", help="recognize audio through MCP")
    audio_parser.add_argument("--instance", required=True)
    audio_parser.add_argument("--audio", required=True)
    audio_parser.add_argument("--sender", default=None)
    audio_parser.add_argument("--batch-id", default=None)
    audio_parser.add_argument("--transcript", default=None)
    audio_parser.add_argument("--state-dir", default=None)

    request_parser = subparsers.add_parser("request", help="request an output action")
    request_parser.add_argument("--instance", required=True)
    request_parser.add_argument("--channel", required=True)
    request_parser.add_argument("--content", required=True)

    args = parser.parse_args()

    if args.command == "status":
        print(json.dumps(capability_status(args.instance, args.channel), ensure_ascii=False, indent=2))
    elif args.command == "perceive":
        print(json.dumps(perceive(args.instance, args.channel, args.raw, args.sender, args.batch_id, args.confidence, args.external_id), ensure_ascii=False, indent=2))
    elif args.command == "enqueue":
        print(json.dumps(enqueue(args.instance, args.channel, args.raw, args.sender, args.batch_id, args.confidence, args.external_id, args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "drain":
        print(json.dumps(drain(args.instance, None, args.limit, args.channel, args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "inbox-status":
        print(json.dumps(inbox_status(args.instance, args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "fuse":
        print(json.dumps(fuse(None, args.instance, args.batch_id, args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "recognize-audio":
        print(json.dumps(recognize_audio(args.instance, args.audio, args.sender, args.batch_id, args.transcript, args.state_dir), ensure_ascii=False, indent=2))
    elif args.command == "request":
        print(json.dumps(request_action(args.instance, args.channel, args.content), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
