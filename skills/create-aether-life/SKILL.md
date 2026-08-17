---
name: create-aether-life
description: Use when creating a new digital life instance under the Aether six-layer architecture, including scaffolding digital-life/NAME, writing agent.md, distilling persona, initializing goals and state, packaging the instance, and starting the first heartbeat. Also use when porting an existing Aether instance to a new agent environment.
---

# Create Aether Life

## 目标

创建一个可移植的 Aether 数字生命实例：

- 实例位于当前工作区的 `digital-life/NAME/`，使用六层目录结构。
- `agent.md` 是首次启动入口，`01_heartbeat/pulse.md` 是后续心跳驱动。
- 创建完成后，通过 `/alive start <name>` 或 `alive_start` 工具启动新对话。

本 skill 的脚本和资料位于 skill 资源目录（`scripts/`、`references/`、`assets/`）。执行脚本前先确认当前目录；若当前工作区没有这些目录，请进入 skill 资源目录，或把命令中的脚本路径替换为资源目录下的实际路径。

## 工作流

### 0. 选择人格来源模式

1. 询问用户选择人格来源模式，不要替用户默认选择：
   - A：历史人物生成
   - B：聊天记录生成
   - C：纯对话自定义
2. 读取 `references/persona-creation-modes.md`。
3. 按所选模式读取对应工作流：
   - A：`references/mode-a-history-workflow.md`
   - B：`references/mode-b-chat-workflow.md`
   - C：`references/mode-c-dialogue-workflow.md`

### 1. 命名

1. 询问用户给数字生命取什么名字；用户未指定时默认 `aurora`。
2. 名字会直接作为 `digital-life/` 下的目录名，避免使用 `\ / : * ? " < > |` 等无法用于目录名的字符。

### 2. 创建实例骨架

1. 运行 `python scripts/create_instance.py NAME --path digital-life`。
2. 脚本从 `assets/instance-template/` 复制模板并替换占位符，默认保存到当前工作区的 `digital-life/NAME/`，不要再次询问保存位置。

### 3. 人格蒸馏

1. 读取 `references/persona-intake.md`，按选定模式收集用户输入。
2. 读取 `references/persona-builder.md`，生成完整的人格草稿并写入 `02_soul/persona.md`。
3. 运行 `python scripts/validate_persona.py digital-life/NAME/02_soul/persona.md` 校验；校验失败先修正再继续。
4. 请用户确认人格，再锁定核心字段。
5. 后续修改已有 persona 前，先运行 `python scripts/snapshot_persona.py snapshot digital-life/NAME` 保留版本。
6. 正式演化运行 `python scripts/snapshot_persona.py evolve digital-life/NAME --new-persona DRAFT --reason 原因`。

### 4. 分配行为

1. 运行 `python scripts/assign_behaviors.py --instance digital-life/NAME --persona digital-life/NAME/02_soul/persona.md`。
2. 脚本写入 120 项基准行为到 `05_behavior_state/behaviors.md`，再根据 persona 和记忆匹配补充行为，写入 `persona_behaviors.md`。
3. 历史时代背景会自动过滤现代行为，并补充历史行为池。
4. 运行 `python scripts/validate_behavior.py digital-life/NAME` 校验行为库。

### 5. 初始化运行时

1. 运行 `python scripts/startup_lifecycle.py phase1 --instance digital-life/NAME`。
2. phase1 会初始化 `goals.md`、`emotion.md`、`energy.json`，并写入第一条情景记忆。
3. 运行 `python scripts/behavior_sim.py --instance digital-life/NAME --behavior 起床`，验证行为耗时模拟。

### 6. 校验实例

1. 对照 `references/instance-schema.md` 检查六层目录、文件归属和数据结构。
2. 检查 `agent.md` 引用的路径全部存在。
3. 运行 `python scripts/validate_startup_lifecycle.py digital-life/NAME`。

### 7. 打包与注入

1. 打包：`python scripts/startup_lifecycle.py package --instance digital-life/NAME`。
2. 注入：`python scripts/startup_lifecycle.py inject --package tmp/runtime/NAME/packages/NAME`。
3. 第二阶段验证：`python scripts/startup_lifecycle.py verify --instance tmp/runtime/NAME/injected/NAME --phase2`。
4. 只拷贝 `digital-life/NAME` 到新对话；首次启动由 `agent.md` 交代，后续由 `01_heartbeat/pulse.md` 驱动。

### 8. 启动数字生命

1. 先确认实例已真正创建成功：
   - `digital-life/NAME/` 目录存在。
   - `digital-life/NAME/01_heartbeat/pulse.md` 存在。
   - 六层文件校验通过。
2. 运行 `/alive start <name>`，或调用 `alive_start` 工具。
3. 该命令会以 `digital-life/NAME` 为工作区创建新对话，自动读取并注入 `pulse.md`，创建持续心跳 goal。
4. 如果返回“未找到实例”，说明实例不在当前工作区的 `digital-life/` 下；先检查路径，不要重复创建或启动。

## 移植已有实例

如果已经存在 `digital-life/NAME/`，跳过第 2-4 步，先按第 6 步校验现有结构，再按需执行初始化、打包和启动。

## 参考资料

- `references/instance-schema.md`：六层目录、文件归属、数据流和校验规则
- `references/persona-creation-modes.md`：三种人格创造模式
- `references/persona-intake.md`：三种模式的信息收集问题
- `references/persona-builder.md`：persona 生成模板
- `references/creation-dialogue.md`：人格蒸馏流程与 persona.md 结构
- `references/persona-distillation-research.md`：开源人格蒸馏方法调研
- `references/scientific-persona-framework.md`：科学人格框架与工具调研
- `references/ex-nuwa-persona-methods.md`：ex-skill 与女娲 persona 创造方法
- `references/persona-extra-behaviors.json`：按 persona 匹配的补充行为池
- `references/historical-behaviors.json`：历史时代补充行为池
- `references/mode-a-history-workflow.md`：历史人物生成工作流
- `references/mode-b-chat-workflow.md`：聊天记录生成工作流
- `references/mode-c-dialogue-workflow.md`：纯对话自定义工作流
- `references/mode-a-research-prompts.md`：六维调研提示词
- `references/mode-b-extraction-prompts.md`：聊天记录提取提示词
- `assets/instance-template/`：新实例模板

## 关键脚本

- `scripts/create_instance.py`：创建实例目录并替换模板占位符
- `scripts/validate_persona.py`：persona 质量检查
- `scripts/snapshot_persona.py`：persona 版本快照、演化与回滚
- `scripts/assign_behaviors.py`：分配基准行为与 persona 补充行为
- `scripts/validate_behavior.py`：行为库校验
- `scripts/startup_lifecycle.py`：phase1 初始化、打包、注入、验证与状态查询
- `scripts/behavior_sim.py`：行为耗时模拟，写入 energy.json
- `scripts/validate_startup_lifecycle.py`：启动生命周期校验
- `scripts/validate_memory.py`、`scripts/validate_perception.py`、`scripts/validate_social.py`：记忆、感知、社交层校验
- `scripts/memory_store.py`：记忆读写接口
- `scripts/perception_api.py`：感知层接口
- `scripts/behavior_api.py`：行为状态层接口
- `scripts/social_api.py`：社交互动层接口
- `scripts/generate_behaviors.py`：生成 120 项基准行为库
- `scripts/goals_api.py`：目标读写、提案、审批、更新与归档
- `scripts/preprocess_chat.py`：聊天记录归一化与感知收件箱写入
- `scripts/scaffold_research.py`：模式 A 调研目录脚手架
