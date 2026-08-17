#!/usr/bin/env python3
"""Mode A research automation: scaffold six dimensions, prompts, status and validation."""

import argparse
import json
import sys
from pathlib import Path

DIMENSIONS = [
    ("著作", "01-writings.md", "调研书籍、长文、论文和 newsletter"),
    ("对话", "02-conversations.md", "调研播客、访谈、AMA 和深度对话"),
    ("表达", "03-expression.md", "调研社交媒体、短文和公开言论"),
    ("他者视角", "04-external-views.md", "调研书评、人物分析和传记"),
    ("决策", "05-decisions.md", "调研重大决策、转折点和争议行为"),
    ("时间线", "06-timeline.md", "调研从出道到现在的完整时间线"),
]


def build_prompt(dimension, description, subject, focus, use_case, level):
    """Build one dimension prompt."""
    focus_line = f"- 聚焦方向：{focus}" if focus else "- 聚焦方向：不限定"
    use_line = f"- 用途：{use_case}" if use_case else "- 用途：生成可运行的数字生命人格"
    return "\n".join(
        [
            f"# {dimension} 调研提示词",
            "",
            f"- 调研对象：{subject}",
            focus_line,
            use_line,
            f"- 蒸馏档位：{level}",
            "",
            f"## 任务",
            "",
            description,
            "",
            "## 输出规则",
            "",
            "- 每条信息标注来源和可信度",
            "- 区分一手、二手和推断",
            "- 发现矛盾直接记录",
            "- 信息不足时标注 [信息不足]",
            "",
            "## 结果",
            "",
            "- 待调研",
        ]
    )


def build_prompts(subject, focus=None, use_case=None, level="标准"):
    """Build prompts for all six dimensions."""
    return {
        dimension: build_prompt(dimension, description, subject, focus, use_case, level)
        for dimension, _, description in DIMENSIONS
    }


def create_research(name, target_dir):
    """Create the research directory with six empty dimension files."""
    target = Path(target_dir)
    target.mkdir(parents=True, exist_ok=True)
    (target / "sources").mkdir(parents=True, exist_ok=True)
    for _, filename, _ in DIMENSIONS:
        path = target / filename
        if not path.exists():
            path.write_text(f"# {filename}\n\n- 待调研\n", encoding="utf-8")
    return target


def write_prompts(target_dir, subject, focus=None, use_case=None, level="标准"):
    """Write all six prompts into prompts.md inside the research directory."""
    prompts = build_prompts(subject, focus, use_case, level)
    target = Path(target_dir)
    target.mkdir(parents=True, exist_ok=True)
    lines = ["# 模式 A 调研提示词", ""]
    for index, (dimension, filename, _) in enumerate(DIMENSIONS, start=1):
        lines.append(f"## {index} {dimension}")
        lines.append("")
        lines.append(f"- 调研文件：{filename}")
        lines.append("")
        lines.extend(prompts[dimension].splitlines())
        lines.append("")
    path = target / "prompts.md"
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path


def status(target_dir):
    """Return per-dimension completion status."""
    target = Path(target_dir)
    result = []
    for dimension, filename, _ in DIMENSIONS:
        path = target / filename
        if not path.is_file():
            result.append({"dimension": dimension, "file": filename, "exists": False, "lines": 0, "pending": True})
            continue
        text = path.read_text(encoding="utf-8")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        content_lines = [line for line in lines if not line.startswith("- 待调研")]
        pending = any(line == "- 待调研" for line in lines)
        result.append(
            {
                "dimension": dimension,
                "file": filename,
                "exists": True,
                "lines": len(lines),
                "content_lines": len(content_lines),
                "pending": pending,
            }
        )
    return {"research_dir": str(target), "dimensions": result}


def validate(target_dir, allow_pending=False):
    """Validate the research directory structure and completion."""
    target = Path(target_dir)
    issues = []
    if not target.is_dir():
        return {"valid": False, "issues": [f"research directory not found: {target}"]}
    if not (target / "sources").is_dir():
        issues.append("missing sources directory")
    report = status(target_dir)
    for item in report["dimensions"]:
        if not item["exists"]:
            issues.append(f"missing dimension file: {item['file']}")
        elif item["pending"] and not allow_pending:
            issues.append(f"dimension still pending: {item['dimension']}")
        elif item["content_lines"] == 0:
            issues.append(f"dimension has no content: {item['dimension']}")
    return {"valid": not issues, "issues": issues, "status": report}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether mode A research automation")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_parser = subparsers.add_parser("create", help="create research directory")
    create_parser.add_argument("name", help="research subject name")
    create_parser.add_argument("--target", required=True, help="target research directory")

    prompts_parser = subparsers.add_parser("prompts", help="write six dimension prompts")
    prompts_parser.add_argument("--target", required=True)
    prompts_parser.add_argument("--subject", required=True)
    prompts_parser.add_argument("--focus", default=None)
    prompts_parser.add_argument("--use-case", default=None)
    prompts_parser.add_argument("--level", default="标准")

    status_parser = subparsers.add_parser("status", help="show research progress")
    status_parser.add_argument("--target", required=True)

    validate_parser = subparsers.add_parser("validate", help="validate research completion")
    validate_parser.add_argument("--target", required=True)
    validate_parser.add_argument("--allow-pending", action="store_true")

    args = parser.parse_args()

    if args.command == "create":
        print(f"research directory created: {create_research(args.name, args.target)}")
    elif args.command == "prompts":
        print(f"prompts written: {write_prompts(args.target, args.subject, args.focus, args.use_case, args.level)}")
    elif args.command == "status":
        print(json.dumps(status(args.target), ensure_ascii=False, indent=2))
    elif args.command == "validate":
        result = validate(args.target, args.allow_pending)
        print("PASS" if result["valid"] else "FAIL")
        for issue in result["issues"]:
            print(f"- {issue}")
        if not result["valid"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
