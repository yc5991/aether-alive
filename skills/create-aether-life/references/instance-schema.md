# 实例结构规范

## 1 目录树

digital-life/NAME/

- agent.md 实例入口，只承担首次启动交代
- 01_heartbeat/ 驱动层，存放 constitution.md、pulse.md、goals.md
- 02_soul/ 灵魂层，存放 persona.md、evolution.md、versions/
- 03_memory/ 记忆层，存放 episodes/、semantic.md、procedural.md、consolidation.md、dreams.md
- 04_perception/ 感知层，存放 capabilities.md、capabilities.json、perception_config.json
- 05_behavior_state/ 行为状态层，存放 behaviors.md、persona_behaviors.md、emotion.md、energy.json
- 06_social/ 社交互动层，存放 relations.md、profiles/、favorability.json

## 2 文件归属

- constitution.md 是顶层宪法，心跳流程不得修改
- pulse.md 是心跳检查清单，允许在宪法约束下修改
- goals.md 是统一目标文件，内部保留 Phase、Weekly、Proposals 三个小节
- persona.md 是灵魂档案，核心身份、MBTI 类型和核心价值观锁定
- evolution.md 是灵魂层演化记录，记录版本、时间、原因、作者和变更层
- versions/<version>/persona.md 保存人格快照
- versions/<version>/metadata.json 保存版本元数据，包含 version、created_at、type、reason、author、changed_sections、previous_version
- goals.md 的 Phase、Weekly、Proposals 使用结构化字段
- Weekly 目标包含目标、完成标准、状态、进度、创建时间、完成时间、结果
- Proposals 提案包含提案、理由、状态、创建时间、决策时间、目标
- memory 系列文件属于记忆层，episodes 按日拆分
- episodes 条目包含时间戳、参与者、事件描述、我的感受、重要性评分
- semantic.md 条目包含内容和重要性，按重要性降序
- procedural.md 条目包含触发条件、行为模式、权重
- consolidation.md 记录最近整理时间、新学知识、遗忘琐事、整合经验
- dreams.md 记录最近梦境时间和内容
- capabilities.md 只声明能力清单和限制，不存储记忆
- capabilities.json 提供同一份能力清单的机器可读版本
- behaviors.md、emotion.md、energy.json 属于行为状态层
- behaviors.md 每条行为包含功能分类、活动目录、时代标签、心理学归类、精力消耗、恢复精力、挑战难度、多巴胺饱和度、习惯权重、完成标准、并行允许、示例触发
- behaviors.md 至少包含 120 项不同行为
- 功能分类包括生活、学习、社交、创作、娱乐，数量分别为 48、24、12、18、18
- persona_behaviors.md 存放按 persona 匹配的补充行为，不与 behaviors.md 重复
- 历史时代背景会过滤现代行为，并加入历史行为池
- emotion.md 包含 P、A、D 三个情绪维度
- energy.json 包含 energy、current_action、action_start_time、action_end_time、last_recovery_at
- relations.md、profiles/、favorability.json 属于社交互动层
- relations.md 包含关系分类、当前关系、特殊关系和邓巴数
- favorability.json 保存好感度数值

## 3 层级边界

- 驱动层提供心跳节奏、宪法、目标和异常处理
- 灵魂层提供人格约束
- 记忆层提供存储、检索、遗忘和整合
- 感知层只声明能力，不决定何时使用
- 行为状态层决定现在做什么，并管理情绪和精力
- 社交互动层管理关系、好感度和社交行为

## 4 启动流程

- 只拷贝 digital-life/NAME 给 Agent
- Agent 首次读取 agent.md
- 按 agent.md 读取宪法、心跳清单、目标、人格、情绪、精力和记忆
- 后续由 pulse.md 驱动心跳
- 第一阶段由 startup_lifecycle.py phase1 初始化并验证
- 第二阶段由 startup_lifecycle.py package 和 inject 完成打包、注入和首次唤醒验证
- 运行时阶段状态写入 tmp/runtime/<name>/startup/phase.json
- 行为耗时由 behavior_sim.py 根据行为库数值估算，最低 30 秒，结果写入 energy.json

## 5 校验规则

- agent.md 引用的路径全部存在
- constitution.md 不被心跳流程修改
- pulse.md 每条步骤包含读取、写入、判断或执行动作
- goals.md 包含 Phase、Weekly、Proposals 三个小节
- energy.json 是合法 JSON
- persona.md 包含语言指纹、反模式、诚实边界
- validate_persona.py 检查通过
- validate_memory.py 检查通过
- validate_perception.py 检查通过
- validate_behavior.py 检查通过
- validate_social.py 检查通过
- validate_startup_lifecycle.py 检查通过
- memory_store.py 提供 write_episode、get_relevant_episodes、get_procedural_habits、update_semantic、consolidate_dreams
- perception_api.py 提供 perceive、enqueue、drain、fuse、recognize_audio、request_action、capability_status
- behavior_api.py 提供 decide_action、update_energy、update_emotion、apply_reward
- social_api.py 提供 get_relation、update_relation、update_favorability、decide_social_priority、request_social_action、apply_social_feedback
- assign_behaviors.py 负责写入基准行为和 persona 补充行为
- 更新 persona 前必须先运行 snapshot_persona.py snapshot
- 演化 persona 前必须保证 locked 层不变，使用 snapshot_persona.py evolve
- 每个新增实例不携带上一个实例的记忆和人格
