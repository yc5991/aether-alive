#!/usr/bin/env python3
"""Create a new Aether digital life instance from the bundled template."""

import argparse
import datetime
import shutil
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = SKILL_ROOT / "assets" / "instance-template"


def normalize_name(name):
    """Validate an instance name and reject path-hostile characters."""
    name = name.strip()
    if not name or name in {".", ".."}:
        raise SystemExit("name must not be empty")
    if any(char in name for char in '<>:"/\\|?*'):
        raise SystemExit('name must not contain path-hostile characters: < > : " / \\ | ? *')
    if any(ord(char) < 32 for char in name):
        raise SystemExit("name must not contain control characters")
    return name


def replace_placeholders(text, name, project, created_at):
    """Replace template placeholders with the new instance values."""
    return (
        text.replace("{{INSTANCE_NAME}}", name)
        .replace("{{PROJECT_NAME}}", project)
        .replace("{{CREATED_AT}}", created_at)
    )


def main():
    parser = argparse.ArgumentParser(description="Create a new Aether digital life instance")
    parser.add_argument("name", help="instance name, any characters safe for a directory name")
    parser.add_argument("--path", default="digital-life", help="parent directory for instances")
    parser.add_argument("--project", default="Aether", help="project name for placeholders")
    args = parser.parse_args()

    name = normalize_name(args.name)
    Path(args.path).mkdir(parents=True, exist_ok=True)
    target = Path(args.path) / name
    if target.exists():
        raise SystemExit(f"target already exists: {target}")

    shutil.copytree(TEMPLATE, target)
    created_at = datetime.date.today().isoformat()

    for path in target.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            path.write_text(replace_placeholders(text, name, args.project, created_at), encoding="utf-8")

    (target / "03_memory" / "episodes").mkdir(parents=True, exist_ok=True)
    (target / "02_soul" / "versions").mkdir(parents=True, exist_ok=True)
    (target / "06_social" / "profiles").mkdir(parents=True, exist_ok=True)
    print(f"created instance at {target}")


if __name__ == "__main__":
    main()
