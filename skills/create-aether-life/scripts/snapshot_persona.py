#!/usr/bin/env python3
"""Snapshot, evolve, list, and rollback Aether persona files."""

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

SOUL_DIR = "02_soul"
VERSIONS_DIR = "versions"
PERSONA_FILE = "persona.md"
METADATA_FILE = "metadata.json"
EVOLUTION_FILE = "evolution.md"


def now_iso():
    """Return current local time as an ISO string with seconds."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def timestamp():
    """Return a timestamp string suitable for version directory names."""
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def soul_path(instance_dir):
    """Return the 02_soul directory for an instance."""
    return Path(instance_dir) / SOUL_DIR


def versions_path(instance_dir):
    """Return the persona versions directory for an instance."""
    return soul_path(instance_dir) / VERSIONS_DIR


def evolution_path(instance_dir):
    """Return the soul-layer evolution log path."""
    return soul_path(instance_dir) / EVOLUTION_FILE


def persona_path(instance_dir):
    """Return the current persona path."""
    return soul_path(instance_dir) / PERSONA_FILE


def ensure_evolution(instance_dir):
    """Ensure the soul-layer evolution log exists."""
    path = evolution_path(instance_dir)
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# 人格演化记录\n\n- 当前无演化记录\n", encoding="utf-8")
    return path


def parse_sections(text):
    """Split markdown text into heading-to-body sections."""
    sections = {}
    current = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        match = re.match(r"^##\s+(.+)$", line)
        if match:
            current = match.group(1).strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(raw_line)
    return sections


def locked_sections(text):
    """Return sections marked [locked]."""
    return {title: body for title, body in parse_sections(text).items() if "[locked]" in title}


def changed_sections(old_text, new_text):
    """Return section titles whose bodies differ between two personas."""
    old = parse_sections(old_text)
    new = parse_sections(new_text)
    changed = []
    for title in sorted(set(old) | set(new)):
        if "\n".join(old.get(title, [])) != "\n".join(new.get(title, [])):
            changed.append(title)
    return changed


def latest_version(instance_dir):
    """Return the newest version directory name, or None."""
    base = versions_path(instance_dir)
    if not base.is_dir():
        return None
    dirs = [path.name for path in base.iterdir() if path.is_dir()]
    return max(dirs) if dirs else None


def read_metadata(version_dir):
    """Read version metadata as a dict."""
    path = Path(version_dir) / METADATA_FILE
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_metadata(version_dir, version, entry_type, reason, author, changed, previous_version):
    """Write metadata.json for one persona version."""
    data = {
        "version": version,
        "created_at": now_iso(),
        "type": entry_type,
        "reason": reason,
        "author": author,
        "changed_sections": changed,
        "previous_version": previous_version,
    }
    path = Path(version_dir) / METADATA_FILE
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def append_evolution(instance_dir, version, entry_type, reason, author, changed, previous_version):
    """Append one entry to the soul-layer evolution log."""
    ensure_evolution(instance_dir)
    path = evolution_path(instance_dir)
    block = "\n".join(
        [
            f"## {version} {entry_type}",
            "",
            f"- 版本：{version}",
            f"- 时间：{now_iso()}",
            f"- 类型：{entry_type}",
            f"- 原因：{reason}",
            f"- 作者：{author}",
            f"- 变更层：{'、'.join(changed) if changed else '无'}",
            f"- 前置版本：{previous_version or '无'}",
        ]
    )
    text = path.read_text(encoding="utf-8").rstrip() + "\n\n" + block + "\n"
    path.write_text(text, encoding="utf-8")
    return path


def snapshot(instance_dir, reason="创建快照", author="Aether", sections=None):
    """Copy the current persona file into a timestamped version."""
    source = persona_path(instance_dir)
    if not source.is_file():
        raise SystemExit(f"persona not found: {source}")

    version = timestamp()
    previous = latest_version(instance_dir)
    target = versions_path(instance_dir) / version
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target / PERSONA_FILE)

    changed = [item.strip() for item in sections.split(",") if item.strip()] if sections else []
    write_metadata(target, version, "snapshot", reason, author, changed, previous)
    append_evolution(instance_dir, version, "snapshot", reason, author, changed, previous)
    print(f"snapshot created: {target}")
    return target


def evolve(instance_dir, new_persona, reason, author="Aether"):
    """Evolve persona while preserving locked sections."""
    current_path = persona_path(instance_dir)
    draft_path = Path(new_persona)
    if not current_path.is_file():
        raise SystemExit(f"persona not found: {current_path}")
    if not draft_path.is_file():
        raise SystemExit(f"new persona not found: {draft_path}")

    current_text = current_path.read_text(encoding="utf-8")
    draft_text = draft_path.read_text(encoding="utf-8")
    current_locked = locked_sections(current_text)
    draft_locked = locked_sections(draft_text)

    locked_issues = []
    for title in sorted(set(current_locked) | set(draft_locked)):
        if current_locked.get(title) != draft_locked.get(title):
            locked_issues.append(title)
    if locked_issues:
        raise SystemExit(f"locked sections changed: {'、'.join(locked_issues)}")

    previous_snapshot = snapshot(instance_dir, reason=f"演化前快照：{reason}", author=author)
    version = timestamp()
    target = versions_path(instance_dir) / version
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(draft_path, target / PERSONA_FILE)

    changed = changed_sections(current_text, draft_text)
    write_metadata(target, version, "evolved", reason, author, changed, previous_snapshot.name)
    shutil.copy2(draft_path, current_path)
    append_evolution(instance_dir, version, "evolved", reason, author, changed, previous_snapshot.name)
    print(f"persona evolved: {target}")
    return target


def list_versions(instance_dir, as_json=False):
    """Print all persona version directories with metadata."""
    base = versions_path(instance_dir)
    if not base.is_dir():
        print("no versions")
        return
    entries = []
    for path in sorted(base.iterdir()):
        if not path.is_dir():
            continue
        metadata = read_metadata(path)
        entries.append(
            {
                "version": path.name,
                "created_at": metadata.get("created_at", "未知"),
                "type": metadata.get("type", "legacy"),
                "reason": metadata.get("reason", "无"),
                "author": metadata.get("author", "未知"),
            }
        )
    if as_json:
        print(json.dumps(entries, ensure_ascii=False, indent=2))
    else:
        for entry in entries:
            print(f"{entry['version']}  {entry['created_at']}  {entry['reason']}")


def rollback(instance_dir, version, reason="回滚", author="Aether"):
    """Restore the persona file from a version directory."""
    source = versions_path(instance_dir) / version
    if not source.is_dir():
        raise SystemExit(f"version not found: {source}")
    if not (source / PERSONA_FILE).is_file():
        raise SystemExit(f"version persona not found: {source / PERSONA_FILE}")

    target = soul_path(instance_dir)
    shutil.copy2(source / PERSONA_FILE, target / PERSONA_FILE)
    append_evolution(instance_dir, version, "rollback", reason, author, [], version)
    print(f"rolled back to: {source}")
    return target / PERSONA_FILE


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Manage Aether persona versions")
    subparsers = parser.add_subparsers(dest="command", required=True)

    snapshot_parser = subparsers.add_parser("snapshot", help="create a persona snapshot")
    snapshot_parser.add_argument("instance_dir", help="path to digital-life instance")
    snapshot_parser.add_argument("--reason", default="创建快照")
    snapshot_parser.add_argument("--author", default="Aether")
    snapshot_parser.add_argument("--sections", default=None, help="comma separated changed sections")

    list_parser = subparsers.add_parser("list", help="list persona snapshots")
    list_parser.add_argument("instance_dir", help="path to digital-life instance")
    list_parser.add_argument("--json", action="store_true")

    rollback_parser = subparsers.add_parser("rollback", help="restore a persona snapshot")
    rollback_parser.add_argument("instance_dir", help="path to digital-life instance")
    rollback_parser.add_argument("version", help="version directory name")
    rollback_parser.add_argument("--reason", default="回滚")
    rollback_parser.add_argument("--author", default="Aether")

    evolve_parser = subparsers.add_parser("evolve", help="evolve persona with locked protection")
    evolve_parser.add_argument("instance_dir", help="path to digital-life instance")
    evolve_parser.add_argument("--new-persona", required=True, help="path to draft persona.md")
    evolve_parser.add_argument("--reason", required=True)
    evolve_parser.add_argument("--author", default="Aether")

    args = parser.parse_args()

    if args.command == "snapshot":
        snapshot(args.instance_dir, args.reason, args.author, args.sections)
    elif args.command == "list":
        list_versions(args.instance_dir, args.json)
    elif args.command == "rollback":
        rollback(args.instance_dir, args.version, args.reason, args.author)
    elif args.command == "evolve":
        evolve(args.instance_dir, args.new_persona, args.reason, args.author)


if __name__ == "__main__":
    main()
