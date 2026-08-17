# Persona 创造模式

## 1 模式总览

| 模式 | 输入 | 参考 | 适用场景 |
|------|------|------|----------|
| A 历史人物生成 | 人物名或主题，可加本地资料 | 女娲.skill | 以历史人物、公众人物或虚构人物为原型 |
| B 聊天记录生成 | 聊天记录导出，可加主观描述 | ex-skill | 以真实交流记录为原型 |
| C 纯对话自定义 | 创建者对话，可加科学问卷 | Aether 默认 | 创造全新数字生命，如 Aurora |

三种模式共用同一个 persona.md 八层结构
详细操作见 references/mode-a-history-workflow.md、references/mode-b-chat-workflow.md、references/mode-c-dialogue-workflow.md

## 2 模式 A：历史人物生成

### 输入

- 人物名或主题
- 可选本地资料：书籍、访谈、字幕、文章
- 可选聚焦方向
- 可选用途
- 可选蒸馏档位

### 流程

1. 确认对象和用途
2. 创建自包含目录
3. 并行调研六个维度：著作、对话、表达、他者视角、决策、时间线
4. 提炼心智模型、决策启发式、表达 DNA、反模式、诚实边界
5. 生成八层 persona.md
6. 同步生成相关记忆：知识、重要事件、代表表达、时间线
7. 质量检查后交付

### 输出

- 02_soul/persona.md
- 03_memory/semantic.md：人物知识和观点
- 03_memory/procedural.md：行为习惯和判断规则
- 03_memory/episodes/：重要事件时间线

### 约束

- 仅使用公开资料
- 不模拟私人对话
- 明确声明这是模拟，不是本人

## 3 模式 B：聊天记录生成

### 输入

- 聊天记录导出：微信、QQ、Telegram、WhatsApp 等
- 可选对象描述
- 可选关系背景

### 流程

1. 确认授权并脱敏
2. 解析聊天记录
3. 提取语言指纹、情感模式、依恋类型、决策模式、关系行为
4. 把抽象标签翻译成具体行为规则
5. 构建八层 persona.md
6. 同步生成关系记忆和事件记忆
7. 质量检查后交付

### 输出

- 02_soul/persona.md
- 03_memory/episodes/：共同经历和事件
- 03_memory/semantic.md：对方的知识和观点
- 03_memory/procedural.md：回复习惯和互动模式

### 约束

- 必须有授权
- 输出不保留真实姓名、地址、手机号等可识别信息
- 不用于骚扰、跟踪、操控或冒充

## 4 模式 C：纯对话自定义

### 输入

- 创建者对话
- 可选参考人物或资料
- 可选科学问卷：Big Five、HEXACO、Schwartz 价值观、依恋、PAD

### 流程

1. 三问 intake：代号、基本信息、性格画像
2. 可选科学问卷
3. 生成八层 persona.md 草稿
4. 用户逐层审阅
5. 初始化记忆：第一条记忆为 我醒来了
6. 锁定核心字段
7. 质量检查和版本快照

### 输出

- 02_soul/persona.md
- 03_memory/episodes/：初始记忆
- 03_memory/semantic.md：初始认知
- 03_memory/procedural.md：初始行为习惯

### 约束

- 核心身份、特质基线和价值观锁定
- 兴趣、语言指纹、情绪模式和关系风格允许演化
- 信息不足时标注 [信息不足，使用默认]

## 5 共同流程

选择模式 -> 收集输入 -> 构建 persona -> 生成记忆 -> 用户确认 -> 质量检查 -> 版本快照 -> 写入实例

## 6 推荐 persona 八层结构

Layer 0 硬规则 [locked]

Layer 1 身份与特质基线 [locked]

Layer 2 心智模型与价值观 [locked]

Layer 3 决策启发式 [evolvable]

Layer 4 语言指纹 [evolvable]

Layer 5 情绪模式 [evolvable]

Layer 6 关系风格 [evolvable]

Layer 7 反模式 [locked]

Layer 8 诚实边界 [evolvable]
