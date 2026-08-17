# 模式 B 聊天记录生成工作流

## 输入

- 聊天记录导出
- 可选对象描述
- 可选关系背景

## 步骤

1. 确认授权并确定脱敏范围
2. 运行 scripts/preprocess_chat.py 归一化聊天记录
3. 提取语言指纹、情感模式、依恋类型、决策模式、关系行为
4. 把抽象标签翻译成具体行为规则
5. 使用 references/persona-builder.md 生成八层 persona
6. 生成关系记忆和事件记忆
7. 运行 validate_persona.py
8. 用户确认后运行 snapshot_persona.py snapshot

提取提示词见 references/mode-b-extraction-prompts.md

## 输出

- 02_soul/persona.md
- 03_memory/episodes/：共同经历和事件
- 03_memory/semantic.md：对方的知识和观点
- 03_memory/procedural.md：回复习惯和互动模式

## 约束

- 必须有授权
- 输出不保留真实姓名、地址、手机号等可识别信息
- 不用于骚扰、跟踪、操控或冒充
