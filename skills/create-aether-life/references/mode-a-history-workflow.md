# 模式 A 历史人物生成工作流

## 输入

- 人物名或主题
- 可选本地资料
- 可选聚焦方向
- 可选蒸馏档位

## 工作目录

调研中间产物写入 tmp/research-NAME/：

- 01-writings.md：著作和系统思考
- 02-conversations.md：对话和即兴表达
- 03-expression.md：表达 DNA
- 04-external-views.md：他者视角
- 05-decisions.md：决策记录
- 06-timeline.md：时间线
- sources/：一手素材

## 步骤

1. 确认对象、用途和档位
2. 运行 scripts/scaffold_research.py NAME --path tmp/research-NAME 创建调研目录
3. 按六个维度并行调研
4. 区分一手、二手和推断
5. 提炼心智模型、决策启发式、表达 DNA、反模式、诚实边界
6. 使用 references/persona-builder.md 生成八层 persona
7. 生成相关记忆：知识、重要事件、代表表达、时间线
8. 运行 validate_persona.py
9. 用户确认后运行 snapshot_persona.py snapshot

调研提示词见 references/mode-a-research-prompts.md

## 约束

- 只使用公开资料
- 不模拟私人对话
- 明确声明这是模拟，不是本人

## 最终写入实例

- 02_soul/persona.md
- 03_memory/semantic.md
- 03_memory/procedural.md
- 03_memory/episodes/
