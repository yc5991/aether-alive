#!/usr/bin/env python3
"""First-startup lifecycle automation for Aether instances."""

import argparse
import datetime
import json
import shutil
import sys
from pathlib import Path

import goals_api
import memory_store
import validate_startup_lifecycle

HEARTBEAT_DIR = "01_heartbeat"
SOUL_DIR = "02_soul"
STATE_DIR = "05_behavior_state"


def now_iso():
    """Return current local time as an ISO string with seconds."""
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def runtime_base(instance_dir, runtime_dir=None):
    """Return the runtime state base directory for an instance."""
    name = Path(instance_dir).name
    if runtime_dir:
        return Path(runtime_dir)
    return Path("tmp") / "runtime" / name


def phase_path(instance_dir, runtime_dir=None):
    """Return the phase state file path."""
    return runtime_base(instance_dir, runtime_dir) / "startup" / "phase.json"


def read_phase(instance_dir, runtime_dir=None):
    """Read current startup phase state."""
    path = phase_path(instance_dir, runtime_dir)
    if not path.is_file():
        return {"instance": Path(instance_dir).name, "phase": None, "completed": False}
    return json.loads(path.read_text(encoding="utf-8"))


def write_phase(instance_dir, phase, runtime_dir=None, **extra):
    """Write startup phase state outside the instance directory."""
    path = phase_path(instance_dir, runtime_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "instance": Path(instance_dir).name,
        "phase": phase,
        "completed": True,
        **extra,
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def ensure_emotion(instance_dir):
    """Initialize emotion.md when required fields are missing."""
    path = Path(instance_dir) / STATE_DIR / "emotion.md"
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        if all(f"- {field}：" in text or f"- {field}:" in text for field in ["P", "A", "D"]):
            return path
    path.parent.mkdir(parents=True, exist_ok=True)
    now = now_iso()
    path.write_text(
        "\n".join(
            [
                "# 情绪状态",
                "",
                "- P：50",
                "- A：50",
                "- D：50",
                f"- updated_at：{now}",
                "- 说明：初始中性状态",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return path


def ensure_energy(instance_dir):
    """Initialize energy.json with startup defaults when invalid."""
    path = Path(instance_dir) / STATE_DIR / "energy.json"
    required = ["energy", "current_action", "action_start_time", "action_end_time", "last_recovery_at"]
    valid = False
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            valid = all(field in data for field in required)
        except json.JSONDecodeError:
            valid = False
    if not valid:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "energy": 80,
            "current_action": None,
            "action_start_time": None,
            "action_end_time": None,
            "last_recovery_at": now_iso(),
        }
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def ensure_versions(instance_dir):
    """Ensure 02_soul/versions exists for persona snapshots."""
    path = Path(instance_dir) / SOUL_DIR / "versions"
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_evolution(instance_dir):
    """Ensure 02_soul/evolution.md exists."""
    path = Path(instance_dir) / SOUL_DIR / "evolution.md"
    if not path.is_file():
        path.write_text("# 人格演化记录\n\n- 当前无演化记录\n", encoding="utf-8")
    return path


def ensure_first_episode(instance_dir):
    """Write the first wake episode when no 我醒来了 memory exists."""
    memory = Path(instance_dir) / "03_memory"
    episodes = memory / "episodes"
    if episodes.is_dir():
        for path in sorted(episodes.glob("*.md")):
            if "我醒来了" in path.read_text(encoding="utf-8"):
                return path
    return memory_store.write_episode(
        instance_dir,
        timestamp=now_iso(),
        participants="无",
        event="我醒来了",
        feeling="平静，带一点好奇",
        importance=80,
    )


def phase1_init(instance_dir, runtime_dir=None, phase_name="初始苏醒"):
    """Complete first-startup phase 1 initialization and validation."""
    root = Path(instance_dir)
    if not root.is_dir():
        raise SystemExit(f"instance not found: {root}")

    ensure_versions(instance_dir)
    ensure_evolution(instance_dir)
    goals_api.init_goals(instance_dir, phase_name=phase_name)
    ensure_emotion(instance_dir)
    ensure_energy(instance_dir)
    first_episode = ensure_first_episode(instance_dir)

    issues = validate_startup_lifecycle.validate(instance_dir, runtime_dir)
    if issues:
        raise SystemExit("phase1 validation failed:\n- " + "\n- ".join(issues))

    data = write_phase(instance_dir, 1, runtime_dir, completed_at=now_iso(), source_dir=str(root.resolve()))
    return {
        "phase": data,
        "first_episode": str(first_episode),
        "goals": goals_api.get_goals(instance_dir),
    }


def package_instance(instance_dir, target=None, runtime_dir=None):
    """Package an instance into a clean directory with a manifest."""
    root = Path(instance_dir)
    name = root.name
    package_root = Path(target) if target else runtime_base(root, runtime_dir) / "packages" / name
    if package_root.exists():
        raise SystemExit(f"package target already exists: {package_root}")

    instance_target = package_root / "instance"
    shutil.copytree(root, instance_target)
    files = [str(path.relative_to(instance_target)) for path in instance_target.rglob("*") if path.is_file()]
    manifest = {
        "name": name,
        "source": str(root.resolve()),
        "packaged_at": now_iso(),
        "file_count": len(files),
        "files": files,
        "first_episode_ok": any("我醒来了" in path.read_text(encoding="utf-8") for path in (instance_target / "03_memory" / "episodes").glob("*.md")) if (instance_target / "03_memory" / "episodes").is_dir() else False,
    }
    (package_root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return package_root


def inject_instance(package_dir, target=None, runtime_dir=None):
    """Inject a packaged instance and verify first wake."""
    package_root = Path(package_dir)
    manifest_path = package_root / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"package manifest not found: {manifest_path}")
    source = package_root / "instance"
    if not source.is_dir():
        raise SystemExit(f"package instance not found: {source}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    name = manifest.get("name", source.name)
    default_base = Path(runtime_dir) if runtime_dir else Path("tmp") / "runtime" / name
    inject_root = Path(target) if target else default_base / "injected" / name
    if inject_root.exists():
        raise SystemExit(f"inject target already exists: {inject_root}")

    shutil.copytree(source, inject_root)
    issues = validate_startup_lifecycle.validate(inject_root, runtime_dir)
    if issues:
        raise SystemExit("inject verification failed:\n- " + "\n- ".join(issues))

    write_phase(inject_root, 2, runtime_dir, injected_at=now_iso(), target=str(inject_root.resolve()))
    return inject_root


def verify_startup(instance_dir, runtime_dir=None, require_phase=None):
    """Run startup verification and return issues."""
    return validate_startup_lifecycle.validate(instance_dir, runtime_dir, require_phase)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether startup lifecycle automation")
    subparsers = parser.add_subparsers(dest="command", required=True)

    phase1_parser = subparsers.add_parser("phase1", help="initialize and validate first phase")
    phase1_parser.add_argument("--instance", required=True)
    phase1_parser.add_argument("--runtime-dir", default=None)
    phase1_parser.add_argument("--phase-name", default="初始苏醒")

    package_parser = subparsers.add_parser("package", help="package an instance")
    package_parser.add_argument("--instance", required=True)
    package_parser.add_argument("--target", default=None)
    package_parser.add_argument("--runtime-dir", default=None)

    inject_parser = subparsers.add_parser("inject", help="inject a packaged instance")
    inject_parser.add_argument("--package", required=True)
    inject_parser.add_argument("--target", default=None)
    inject_parser.add_argument("--runtime-dir", default=None)

    verify_parser = subparsers.add_parser("verify", help="verify startup readiness")
    verify_parser.add_argument("--instance", required=True)
    verify_parser.add_argument("--runtime-dir", default=None)
    verify_parser.add_argument("--phase2", action="store_true")

    status_parser = subparsers.add_parser("status", help="show startup phase state")
    status_parser.add_argument("--instance", required=True)
    status_parser.add_argument("--runtime-dir", default=None)

    args = parser.parse_args()

    if args.command == "phase1":
        print(json.dumps(phase1_init(args.instance, args.runtime_dir, args.phase_name), ensure_ascii=False, indent=2))
    elif args.command == "package":
        print(json.dumps({"package": str(package_instance(args.instance, args.target, args.runtime_dir))}, ensure_ascii=False, indent=2))
    elif args.command == "inject":
        print(json.dumps({"injected": str(inject_instance(args.package, args.target, args.runtime_dir))}, ensure_ascii=False, indent=2))
    elif args.command == "verify":
        issues = verify_startup(args.instance, args.runtime_dir, 2 if args.phase2 else None)
        if issues:
            raise SystemExit("FAIL\n- " + "\n- ".join(issues))
        print("PASS")
    elif args.command == "status":
        print(json.dumps(read_phase(args.instance, args.runtime_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
