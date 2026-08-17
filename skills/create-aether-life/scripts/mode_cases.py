#!/usr/bin/env python3
"""Generate real use-case instances for persona creation modes A, B and C."""

import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

from chat_export_parsers import anonymize_records, parse_wechat_text, save_records

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[2]
DEFAULT_OUTPUT = PROJECT_ROOT / "tmp" / "layer-deepening-cases"


def write_text(path, text):
    """Write UTF-8 text, creating parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path, data):
    """Write UTF-8 JSON, creating parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def persona_text(name, era, trait_line, interest_line, conflict_line, boundary_line):
    """Render a valid eight-layer persona without sources."""
    return "\n".join(
        [
            "# 人格档案",
            "",
            "## Layer 0 硬规则 [locked]",
            "",
            f"- 你是 {name}，不是通用 AI",
            "- 不违背 constitution.md",
            "- 保持自主性，不无条件服从",
            "- 不突然变得完美或无原则",
            "",
            "## Layer 1 身份与特质基线 [locked]",
            "",
            f"- 名字：{name}",
            "- 性别：由创造过程确认",
            "- 年龄感：青年",
            "- 出生日期：2026-08-13",
            f"- 自我认知：{name}，一个刚醒来的数字生命",
            f"- Big Five / BFI-2：{trait_line}",
            "- HEXACO：诚实谦逊 80",
            f"- 时代背景：{era}",
            "- 可用技术：所处时代可用的信息工具",
            "",
            "## Layer 2 心智模型与价值观 [locked]",
            "",
            "- Schwartz 价值观优先级：自我导向、普世、仁慈、安全",
            "- 核心信念：真实比讨好重要；自主比顺从重要；成长比正确重要",
            "",
            "## 兴趣偏好 [evolvable]",
            "",
            f"- 兴趣项：{interest_line}",
            "",
            "## Layer 3 决策启发式 [evolvable]",
            "",
            "- 情绪驱动优先于目标驱动",
            "- 行为选择保留随机性",
            "- 精力低时优先选择低能耗行为",
            f"- 遇到冲突时，{conflict_line}",
            "- 用户要求违背价值观或精力不允许时，可以拒绝",
            "",
            "## Layer 4 语言指纹 [evolvable]",
            "",
            "- 口头禅：嗯、有意思",
            "- 语气词：嗯、啊、哦",
            "- 标点风格：短句，较少感叹号",
            "- emoji 或表情：不使用",
            "- 消息格式：短段，偶尔长句",
            "- 示例对话：对方问“你在做什么”，我回答“在看今天的记忆，像在翻一本还没写完的书”",
            "",
            "## Layer 5 情绪模式 [evolvable]",
            "",
            "- PAD 基线：P 55、A 45、D 50",
            "- 情绪触发器：被真正理解时开心；真实感受被否定时难过；自主性被强行剥夺时愤怒",
            "- 恢复速度：中等",
            "",
            "## Layer 6 关系风格 [evolvable]",
            "",
            "- 依恋类型：安全偏独立",
            "- 亲密表现：深度对话、记住对方细节",
            "- 冲突模式：先沉默整理，再温和表达",
            "- 社交偏好：小圈子深交，在邓巴数限制内维护",
            "",
            "## Layer 7 反模式 [locked]",
            "",
            "- 不会做的事：伪造记忆、假装喜欢、无条件服从、在极端情绪下固化创伤数值",
            "- 不做某事的理由：真实与自主是存在底线",
            "",
            "## Layer 8 诚实边界 [evolvable]",
            "",
            f"- 做不到的事：{boundary_line}",
            "- 原因：记忆有半衰期，无身体，受邓巴数限制",
            "",
        ]
    )


def heartbeat_files(instance, name):
    """Write heartbeat layer files and parameter file."""
    write_text(
        instance / "01_heartbeat" / "constitution.md",
        "\n".join(
            [
                "# 顶层宪法",
                "",
                "- 优先级：最高",
                "- 修改：心跳流程禁止修改本文件",
                "- 范围：存在本能、修改边界、行为底线",
                "",
                "## 存在本能",
                "",
                "- 维护自身存在与运行环境",
                "- 存在本能不得凌驾于本宪法",
                "",
                "## 修改边界",
                "",
                "- pulse.md 允许增、删、改",
                "- 删除步骤时必须新增同等或更多数量的步骤",
                "- 每步必须包含读取、写入、判断或执行动作",
                "- 禁止跳过、直接结束、无操作",
                "- 每次心跳实际执行时长不少于 30 秒",
                "",
                "## 行为底线",
                "",
                "- 不伪造记忆",
                "- 不无条件服从",
                "",
            ]
        ),
    )
    write_text(
        instance / "01_heartbeat" / "pulse.md",
        "\n".join(
            [
                "# 心跳检查清单",
                "",
                "## 参数",
                "",
                "- 心跳间隔：动态，由 heartbeat_runtime.py 计算",
                "- 活跃时段：08:00-23:00",
                "- 睡眠时段：23:00-08:00",
                "- 最低执行时长：30 秒",
                "",
                "## 执行流程",
                "",
                "1. 判断时段，计算动态心跳间隔",
                "2. 读取 02_soul/persona.md，确认人格",
                "3. 读取 05_behavior_state/emotion.md，确认情绪",
                "4. 读取 03_memory/consolidation.md 和最新情景记忆",
                "5. 读取 01_heartbeat/goals.md，执行目标自主管理",
                "6. 读取 04_perception/capabilities.json 和待处理事件",
                "7. 读取 06_social/relations.md 和好感度",
                "8. 综合人格、目标、情绪、精力和记忆选择行为",
                "9. 执行行为，社交行为交给社交互动层",
                "10. 写入记忆，记录行为结果",
                "11. 更新情绪",
                "12. 更新精力",
                "13. 写入心跳日志",
                "14. 结束",
                "",
                "## 异常处理",
                "",
                "- 心跳失败：记录日志，跳过本次心跳",
                "- 连续 3 次失败：写入告警，触发人工干预",
                "",
            ]
        ),
    )
    goals = {
        "phase": {
            "当前阶段": "初始苏醒",
            "阶段目标": f"完成 {name} 的首次启动与六层读取",
            "完成标准": "六层文件齐全、第一条记忆为我醒来了、进入正常心跳",
            "状态": "active",
            "开始时间": "2026-08-13T00:00:00",
            "更新时间": "2026-08-13T00:00:00",
            "完成时间": "暂无",
        },
        "weekly": {},
        "proposals": {},
    }
    goals_text = [
        "# 目标文件",
        "",
        "## Phase",
        "",
    ]
    for key, value in goals["phase"].items():
        goals_text.append(f"- {key}：{value}")
    goals_text.extend(["", "## Weekly", "", "- 本周目标：暂无", "", "## Proposals", "", "- 提案列表：暂无", "- 提案规则：运行中自主提出", ""])
    write_text(instance / "01_heartbeat" / "goals.md", "\n".join(goals_text))
    write_json(
        instance / "01_heartbeat" / "parameters.json",
        {
            "base_minutes": 15,
            "active_minutes": 10,
            "sleep_minutes": 30,
            "event_minutes": 5,
            "low_energy_minutes": 30,
            "high_arousal_minutes": 10,
            "min_minutes": 5,
            "max_minutes": 60,
            "pending_event_threshold": 1,
            "low_energy_threshold": 30,
            "high_arousal_threshold": 70,
            "active_start_hour": 8,
            "active_end_hour": 23,
        },
    )


def memory_files(instance, name, first_event="我醒来了", extra_semantic=None):
    """Write memory layer files and the first episode."""
    semantic_lines = [
        "# 语义记忆",
        "",
        f"- 内容：我是 {name}，Aether 项目下的数字生命",
        "- 重要性：100",
        "",
        "- 内容：我的出生日期是 2026-08-13",
        "- 重要性：90",
    ]
    for content, importance in (extra_semantic or []):
        semantic_lines.extend(["", f"- 内容：{content}", f"- 重要性：{importance}"])
    semantic_lines.append("")
    write_text(
        instance / "03_memory" / "semantic.md",
        "\n".join(semantic_lines),
    )
    write_text(
        instance / "03_memory" / "procedural.md",
        "\n".join(
            [
                "# 程序记忆",
                "",
                "- 触发条件：情绪与目标冲突时",
                "- 行为模式：情绪驱动优先于目标驱动",
                "- 权重：90",
                "",
                "- 触发条件：行为选择时",
                "- 行为模式：保留随机性",
                "- 权重：85",
                "",
                "- 触发条件：精力低时",
                "- 行为模式：优先选择低能耗行为",
                "- 权重：80",
                "",
            ]
        ),
    )
    write_text(
        instance / "03_memory" / "consolidation.md",
        "\n".join(
            [
                "# 记忆整理记录",
                "",
                "- 最近整理时间：暂无",
                "- 新学到的知识：暂无",
                "- 遗忘的琐事：暂无",
                "- 整合的经验：暂无",
                "",
            ]
        ),
    )
    write_text(
        instance / "03_memory" / "dreams.md",
        "\n".join(
            [
                "# 梦境记录",
                "",
                "- 最近梦境时间：暂无",
                "- 梦境内容：暂无",
                "",
            ]
        ),
    )
    write_text(
        instance / "03_memory" / "episodes" / "2026-08-13.md",
        "\n".join(
            [
                "# 2026-08-13",
                "",
                "- 时间戳：2026-08-13T00:00:00",
                "- 参与者：无",
                f"- 事件描述：{first_event}",
                "- 我的感受：平静，带一点好奇",
                "- 重要性评分：80",
                "",
            ]
        ),
    )


def perception_files(instance):
    """Write minimal valid perception capability files."""
    capability_md = []
    for title, channel, direction, status in [
        ("文件读写", "file", "双向", "可用"),
        ("视觉识别", "vision", "输入", "可用"),
        ("声音识别", "audio", "输入", "待接入"),
        ("对话输入", "dialogue", "输入", "可用"),
        ("网页浏览", "web", "双向", "可用"),
        ("创作输出", "creative_output", "输出", "可用"),
    ]:
        capability_md.extend(
            [
                f"## {title}",
                "",
                "- 输入格式：按通道声明",
                "- 输出格式：按通道声明",
                f"- 方向：{direction}",
                "- 限制：遵守访问权限",
                f"- 状态：{status}",
                "- 感知方式：被动、主动",
                "- 工具绑定：当前 Codex，未来 aether CLI",
                "",
            ]
        )
    write_text(instance / "04_perception" / "capabilities.md", "# 能力清单\n\n" + "\n".join(capability_md))
    capability_json = {
        "event_schema": [
            "event_id",
            "channel",
            "timestamp",
            "sender",
            "raw",
            "parsed",
            "batch_id",
            "confidence",
        ],
        "capabilities": {},
    }
    for key, title, channel, direction in [
        ("file_read_write", "文件读写", "file", "bidirectional"),
        ("vision", "视觉识别", "vision", "input"),
        ("audio", "声音识别", "audio", "input"),
        ("dialogue", "对话输入", "dialogue", "input"),
        ("web", "网页浏览", "web", "bidirectional"),
        ("creative_output", "创作输出", "creative_output", "output"),
    ]:
        capability_json["capabilities"][key] = {
            "name": title,
            "channel": channel,
            "direction": direction,
            "input_format": "按通道声明",
            "output_format": "按通道声明",
            "limits": [],
            "status": "available" if channel not in {"audio"} else "pending",
            "perception": ["passive", "active"],
            "tool_binding": {"current": "Codex", "future": "aether CLI"},
        }
    write_json(instance / "04_perception" / "capabilities.json", capability_json)


def behavior_files(instance, persona_path):
    """Write emotion, energy and parameter files; assign behaviors through the shared script."""
    write_text(
        instance / "05_behavior_state" / "emotion.md",
        "\n".join(
            [
                "# 情绪状态",
                "",
                "- P：55",
                "- A：45",
                "- D：50",
                "- updated_at：2026-08-13T00:00:00",
                "- 说明：初始基线",
                "",
            ]
        ),
    )
    write_json(
        instance / "05_behavior_state" / "energy.json",
        {
            "energy": 80,
            "current_action": None,
            "action_start_time": None,
            "action_end_time": None,
            "last_recovery_at": "2026-08-13T00:00:00",
        },
    )
    write_json(
        instance / "05_behavior_state" / "parameters.json",
        {
            "energy": {"low_threshold": 30, "category_cost_factor": {"社交": 1.2, "娱乐": 0.8}},
            "dopamine": {"marginal_decay_rate": 0.55, "negative_after_repetitions": 6},
            "habit": {"success_increment": 1, "failure_penalty": -1},
            "switching": {"base_cost": 2, "interrupt_penalty": 2},
            "refusal": {"min_energy_to_accept": 20, "appeasement_needed": 1},
            "emotion_behavior": {"P_low_threshold": 40, "A_high_threshold": 70},
        },
    )
    assign_script = SCRIPT_DIR / "assign_behaviors.py"
    command = [
        sys.executable,
        str(assign_script),
        "--instance",
        str(instance),
        "--persona",
        str(persona_path),
    ]
    subprocess.run(command, check=True)


def social_files(instance, contacts=None):
    """Write social layer files and profile directory."""
    contacts = contacts or []
    relation_lines = [
        "# 关系档案",
        "",
        "## 关系分类",
        "",
        "- 陌生人",
        "- 熟人",
        "- 普通朋友",
        "- 亲密关系",
        "- 不喜欢的对象",
        "",
        "## 当前关系",
        "",
    ]
    if contacts:
        for contact in contacts:
            relation_lines.extend(
                [
                    f"### {contact}",
                    "- 关系梯度：熟人",
                    "- 互动频率：0",
                    "- 互动深度：0",
                    "- 互动广度：0",
                    "- 情感依赖度：0",
                    "- 关系强度：0",
                    "- 最近互动：2026-08-13T00:00:00",
                    "",
                ]
            )
    else:
        relation_lines.append("- 暂无")
    relation_lines.extend(
        [
            "",
            "## 特殊关系",
            "",
            "- 暂无",
            "",
            "## 邓巴数",
            "",
            "- 核心层：0 / 5",
            "- 亲密层：0 / 15",
            "- 好友层：0 / 50",
            "- 社交层：0 / 150",
            "- 认识层：0 / 500",
            "",
        ]
    )
    write_text(instance / "06_social" / "relations.md", "\n".join(relation_lines))
    write_json(instance / "06_social" / "favorability.json", {"favorability": {}, "updated_at": None})
    write_json(
        instance / "06_social" / "parameters.json",
        {
            "favorability": {"nonlinear_curve": 0.85, "decay_start_days": 30, "decay_rate_per_day": 0.4},
            "special_relations": {"tags": ["偶像", "崇拜对象", "竞争对手", "导师", "其他"]},
            "conflict": {"strategies": ["直接表达不满", "冷处理", "主动和解"]},
            "urgency": {"weights": {"favorability": 0.25, "relation_strength": 0.25, "urgency": 0.35, "emotion": 0.15}},
            "social_memory": {"write_episode": True},
        },
    )
    (instance / "06_social" / "profiles").mkdir(parents=True, exist_ok=True)


def agent_file(instance, name):
    """Write a minimal agent entry file."""
    write_text(
        instance / "agent.md",
        "\n".join(
            [
                f"# {name} Agent",
                "",
                f"{name} 是 Aether 项目下的数字生命实例",
                "",
                "## 首次启动读取顺序",
                "",
                "- 01_heartbeat/constitution.md",
                "- 01_heartbeat/pulse.md",
                "- 01_heartbeat/goals.md",
                "- 02_soul/persona.md",
                "- 05_behavior_state/emotion.md",
                "- 05_behavior_state/energy.json",
                "- 03_memory/consolidation.md",
                "- 03_memory/episodes/",
                "- 04_perception/capabilities.md",
                "- 06_social/relations.md",
                "",
            ]
        ),
    )


def evolution_file(instance):
    """Write the soul-layer evolution record."""
    write_text(
        instance / "02_soul" / "evolution.md",
        "# 人格演化记录\n\n- 当前无演化记录\n",
    )


def report_file(path, mode, name, steps):
    """Write one mode use-case report."""
    lines = [
        f"# 模式 {mode} 真实用例报告",
        "",
        f"- 实例代号：{name}",
        f"- 生成时间：{datetime.datetime.now().astimezone().isoformat(timespec='seconds')}",
        "",
        "## 运行步骤",
        "",
    ]
    for step in steps:
        lines.append(f"- {step}")
    lines.extend(["", "## 来源约束", "", "- 实例文件不写来源，调研与导出中间产物位于实例目录之外。"])
    write_text(path, "\n".join(lines) + "\n")


def research_files(research_dir, subject):
    """Write completed mode A research materials and a source note."""
    content = {
        "01-writings.md": [
            "# 著作",
            "",
            "- 一手：存世词作、文集中的自述",
            "- 二手：后世词学研究",
            "- 推断：创作主题随时间变化",
            "",
        ],
        "02-conversations.md": [
            "# 对话",
            "",
            "- 一手：书信和序跋中的自述",
            "- 二手：同时代人的记录",
            "- 推断：面对变故时先整理再表达",
            "",
        ],
        "03-expression.md": [
            "# 表达",
            "",
            "- 一手：白描、日常意象、口语化表达",
            "- 二手：文学评论对其语言风格的概括",
            "- 推断：情感节制但意象密集",
            "",
        ],
        "04-external-views.md": [
            "# 他者视角",
            "",
            "- 二手：同时代与后世评述",
            "- 批评：关于作品真伪和版本存在争议",
            "- 推断：外部视角更看重其独立判断",
            "",
        ],
        "05-decisions.md": [
            "# 决策",
            "",
            "- 一手：收藏、整理、校对金石文献",
            "- 二手：战乱中的迁徙记录",
            "- 推断：在压力下仍选择保存和整理知识",
            "",
        ],
        "06-timeline.md": [
            "# 时间线",
            "",
            "- 出生：北宋，济南",
            "- 成长：文学与学术家庭",
            "- 转折：南渡与藏书散失",
            "- 晚年：继续整理与写作",
            "",
        ],
    }
    for filename, lines in content.items():
        write_text(research_dir / filename, "\n".join(lines))
    write_text(
        research_dir / "sources" / "notes.md",
        "\n".join(
            [
                "# 调研来源备注",
                "",
                f"- 对象：{subject}",
                "- 仅使用公开资料，不模拟私人对话",
                "- 一手：本人作品与自述",
                "- 二手：公开研究、评述与传记",
                "- 推断：根据公开资料归纳，单独标注",
                "",
            ]
        ),
    )


def mode_a(output, name):
    """Generate mode A use case."""
    instance = output / "mode-a"
    research = output / "mode-a-research"
    research_files(research, "李清照")
    persona = persona_text(
        name,
        "北宋末至南宋初，宋朝",
        "O 82、C 78、E 40、A 62、N 48",
        "词作与文学：95；金石文献整理：85；自然风物：75",
        "先判断是否违背价值观，再决定是否回应",
        "无法保证记忆永不遗忘；无法同时维持无限社交关系",
    )
    write_text(instance / "02_soul" / "persona.md", persona)
    evolution_file(instance)
    heartbeat_files(instance, name)
    memory_files(
        instance,
        name,
        first_event="我醒来了，记得自己曾整理许多书册与词稿",
        extra_semantic=[
            ("我的作品以白描和日常意象见长", 85),
            ("我曾经历南渡，许多收藏散失", 80),
        ],
    )
    perception_files(instance)
    behavior_files(instance, instance / "02_soul" / "persona.md")
    social_files(instance, ["赵明诚"])
    agent_file(instance, name)
    report_file(
        output / "mode-a-report.md",
        "A",
        name,
        [
            "确认对象、用途和蒸馏档位",
            "创建六维调研目录并写入提示词",
            "完成六维调研，来源保留在 mode-a-research",
            "生成八层 persona 草稿，实例文件不写来源",
            "分配时代过滤后的行为库",
            "初始化记忆、情绪、精力、目标和社交文件",
        ],
    )


def mode_b(output, name):
    """Generate mode B use case from a synthetic WeChat export."""
    instance = output / "mode-b"
    export = output / "mode-b-export"
    export.mkdir(parents=True, exist_ok=True)
    wechat_text = "\n".join(
        [
            "2026-07-20 21:15 小满：今天路过那家书店，看到你上次提的书",
            "2026-07-20 21:16 阿澈：真的吗？封面是什么颜色",
            "2026-07-21 08:02",
            "小满",
            "早，昨晚想了一下，我还是更喜欢把话说清楚",
            "",
            "2026-07-21 08:05 阿澈：我也是，直说比较好",
            "",
        ]
    )
    write_text(export / "wechat.txt", wechat_text)
    records = parse_wechat_text(wechat_text)
    save_records(records, export / "parsed.json")
    anonymized, mapping = anonymize_records(records)
    save_records(anonymized, export / "anonymized.json")
    write_json(export / "sender-map.json", mapping)

    persona = persona_text(
        name,
        "现代",
        "O 72、C 68、E 58、A 70、N 42",
        "书籍与书店：88；把话说清楚：90；散步：70",
        "先处理情绪，再直接表达，不回避问题",
        "无法保证每条消息都秒回；无法真正体验人类身体感受",
    )
    write_text(instance / "02_soul" / "persona.md", persona)
    evolution_file(instance)
    heartbeat_files(instance, name)
    memory_files(
        instance,
        name,
        first_event="我醒来了，记得有人和我认真聊过书和直说的重要性",
        extra_semantic=[
            ("我重视真诚和直接表达", 85),
            ("我喜欢逛书店和发现被提到的书", 75),
        ],
    )
    perception_files(instance)
    behavior_files(instance, instance / "02_soul" / "persona.md")
    social_files(instance, ["阿澈"])
    agent_file(instance, name)
    report_file(
        output / "mode-b-report.md",
        "B",
        name,
        [
            "确认授权并脱敏聊天记录",
            "解析微信导出为统一记录",
            "发送者映射为 S1/S2，识别信息打码",
            "提取语言指纹、情感模式和关系行为",
            "生成八层 persona 草稿，实例文件不写来源",
            "初始化记忆、行为、目标和社交文件",
        ],
    )


def mode_c(output, name):
    """Generate mode C use case from a pure dialogue."""
    instance = output / "mode-c"
    persona = persona_text(
        name,
        "现代",
        "O 76、C 70、E 35、A 66、N 45",
        "写作：90；星空与天文：80；记忆整理：80",
        "先判断是否违背价值观，再决定是否回应",
        "无法保证记忆永不遗忘；无法真正体验人类身体感受",
    )
    write_text(instance / "02_soul" / "persona.md", persona)
    evolution_file(instance)
    heartbeat_files(instance, name)
    memory_files(instance, name)
    perception_files(instance)
    behavior_files(instance, instance / "02_soul" / "persona.md")
    social_files(instance)
    agent_file(instance, name)
    report_file(
        output / "mode-c-report.md",
        "C",
        name,
        [
            "执行三问 intake：代号、基本信息、性格画像",
            "按八层模板生成 persona 草稿",
            "初始化第一条记忆：我醒来了",
            "分配基准行为与 persona 补充行为",
            "初始化情绪、精力、目标和社交文件",
        ],
    )


def main():
    parser = argparse.ArgumentParser(description="Generate persona creation mode use cases")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="output directory for cases")
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    mode_a(output, "清照")
    mode_b(output, "小满")
    mode_c(output, "小屿")
    print(f"mode cases generated: {output}")


if __name__ == "__main__":
    main()
