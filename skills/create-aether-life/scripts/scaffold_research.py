#!/usr/bin/env python3
"""Create a mode A research directory for historical figure persona generation."""

import argparse
from pathlib import Path

RESEARCH_FILES = [
    "01-writings.md",
    "02-conversations.md",
    "03-expression.md",
    "04-external-views.md",
    "05-decisions.md",
    "06-timeline.md",
]


def main():
    parser = argparse.ArgumentParser(description="Create mode A research directories")
    parser.add_argument("name", help="research subject name")
    parser.add_argument("--path", default=None, help="research output directory")
    args = parser.parse_args()

    target = Path(args.path) if args.path else Path("tmp") / f"research-{args.name}"
    target.mkdir(parents=True, exist_ok=True)
    (target / "sources").mkdir(parents=True, exist_ok=True)

    for filename in RESEARCH_FILES:
        filepath = target / filename
        if not filepath.exists():
            filepath.write_text(f"# {filename}\n\n- 待调研\n", encoding="utf-8")

    print(f"research directory created: {target}")


if __name__ == "__main__":
    main()
