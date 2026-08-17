#!/usr/bin/env python3
"""Validate an Aether persona.md against the eight-layer structure."""

import argparse
import re
from pathlib import Path

REQUIRED_SECTIONS = [
    ("Layer 0 硬规则", "locked"),
    ("Layer 1 身份与特质基线", "locked"),
    ("Layer 2 心智模型与价值观", "locked"),
    ("Layer 3 决策启发式", "evolvable"),
    ("Layer 4 语言指纹", "evolvable"),
    ("Layer 5 情绪模式", "evolvable"),
    ("Layer 6 关系风格", "evolvable"),
    ("Layer 7 反模式", "locked"),
    ("Layer 8 诚实边界", "evolvable"),
]


def parse_sections(text):
    """Split markdown text into heading-to-content sections."""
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


def validate(path):
    """Return a list of issue strings, empty when valid."""
    issues = []
    text = Path(path).read_text(encoding="utf-8")
    sections = parse_sections(text)

    for title, marker in REQUIRED_SECTIONS:
        found = next((key for key in sections if key.startswith(title)), None)
        if found is None:
            issues.append(f"missing section: {title}")
            continue
        if marker == "locked" and "[locked]" not in found:
            issues.append(f"{title} must be marked [locked]")
        if marker == "evolvable" and "[evolvable]" not in found:
            issues.append(f"{title} must be marked [evolvable]")
        body = [line.strip() for line in sections[found] if line.strip()]
        if not body:
            issues.append(f"empty section: {title}")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Validate an Aether persona.md")
    parser.add_argument("path", help="path to persona.md")
    args = parser.parse_args()

    issues = validate(args.path)
    if issues:
        print("FAIL")
        for issue in issues:
            print(f"- {issue}")
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()
