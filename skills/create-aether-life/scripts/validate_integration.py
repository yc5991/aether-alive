#!/usr/bin/env python3
"""Validate Aether cross-layer integration readiness."""

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import integration_api
import validate_behavior
import validate_memory
import validate_perception
import validate_persona
import validate_social


def validate(instance_dir, include_layer_validators=False):
    """Return a list of issue strings, empty when valid."""
    issues = []
    instance = Path(instance_dir)
    if not instance.is_dir():
        return [f"missing instance directory: {instance}"]

    if include_layer_validators:
        issues.extend(validate_memory.validate(instance_dir))
        issues.extend(validate_perception.validate(instance_dir))
        issues.extend(validate_behavior.validate(instance_dir))
        issues.extend(validate_social.validate(instance_dir))
        persona_path = instance / "02_soul" / "persona.md"
        if persona_path.is_file():
            issues.extend(validate_persona.validate(str(persona_path)))

    wake = integration_api.verify_first_wake(instance_dir)
    issues.extend(wake.get("issues", []))

    return issues


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Validate Aether cross-layer integration")
    parser.add_argument("instance_dir", help="path to digital-life instance")
    parser.add_argument("--layers", action="store_true", help="also run layer validators")
    args = parser.parse_args()

    issues = validate(args.instance_dir, include_layer_validators=args.layers)
    if issues:
        print("FAIL")
        for issue in issues:
            print(f"- {issue}")
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    main()
