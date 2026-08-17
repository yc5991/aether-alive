# 模式 C 纯对话自定义工作流

## 输入

- 创建者对话
- 可选参考人物或资料
- 可选科学问卷

## 步骤

1. 使用 references/persona-intake.md 执行三问 intake
2. 可选科学问卷：Big Five、HEXACO、Schwartz 价值观、依恋、PAD
3. 使用 references/persona-builder.md 生成八层草稿
4. 用户逐层审阅并反馈
5. 初始化记忆：第一条记忆为 我醒来了
6. 锁定核心字段
7. 运行 assign_behaviors.py 分配基准行为和 persona 补充行为
8. 运行 validate_persona.py
9. 用户确认后运行 snapshot_persona.py snapshot

## 输出

- 02_soul/persona.md
- 03_memory/episodes/：初始记忆
- 03_memory/semantic.md：初始认知
- 03_memory/procedural.md：初始行为习惯

## 约束

- 核心身份、特质基线和价值观锁定
- 兴趣、语言指纹、情绪模式和关系风格允许演化
- 信息不足时标注 [信息不足，使用默认]
