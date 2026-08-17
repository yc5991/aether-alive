# 人格蒸馏方法调研

调研时间：2026-08-13
目的：为 Aether 的人格蒸馏 Skill 提供可借鉴的方法
本文件只记录外部方案；Aether 当前不采用逐特征证据标注

## 1 开源方案

### 1.1 agenmod/immortal-skill

来源：https://github.com/agenmod/immortal-skill

核心方法：

- 7 种角色模板：自己、同事、导师、亲人、伴侣、朋友、公众人物
- 四维提取：程序性、互动性、记忆、性格
- 证据分级：verbatim、artifact、impression
- 多平台采集：飞书、钉钉、微信、iMessage、Telegram、WhatsApp、Slack、Discord、Email 等
- 冲突单独写入 conflicts.md
- 支持追加材料、版本快照和回滚
- 自检清单要求 verbatim 和 artifact 占比达标，impression 隔离

### 1.2 acnlabs/anyone-skill

来源：https://github.com/acnlabs/anyone-skill

核心方法：

- 先分类蒸馏对象：自己、身边人、公众人物、虚构角色、历史人物、复合原型
- 先做伦理和版权检查
- 三维 intake 后收集材料
- 四维人格提取：Procedure、Interaction、Memory、Personality
- 证据分级 L1-L4：L1 直接引用，L4 推测
- 输出 OpenPersona skill pack
- 支持后续追加数据、纠正和回滚

### 1.3 Losii-L/SoulCraft

来源：https://github.com/Losii-L/SoulCraft

核心方法：

- CAPS 理论：人格是 if-then 情境行为模式，不是静态标签
- 七情六欲：喜、怒、哀、惧、爱、恶、欲 与六根结合
- 六维操作框架：语言指纹、情感、关系、防御机制、叙事弧线、生命阶段
- 证据分级 L1-L4，每条特征可追溯原文
- 保留人格内在矛盾和自我认知差异
- 分 Lite、Standard、Full 三档蒸馏深度
- 产出 persona.md、memory.md、meta.json、_evidence.md、_contradictions.md 等
- 有质量验证：金标准测试、已知边界测试、风格测试

### 1.4 HeDaas-Code/persona-distillation

来源：https://github.com/HeDaas-Code/persona-distillation

核心方法：

- 用分馏、冷凝、提纯三个阶段处理长文本语料
- 分馏：按信号类别逐 chunk 提取
- 冷凝：跨 chunk 聚合，超过 30 条走 map-reduce
- 提纯：丢弃低 salience，处理冲突
- DNA 五层：表达 DNA、心智模型、决策启发式、反模式、诚实边界
- 心智模型要求三重验证：引文、逻辑推演、反例检测
- 质量评估：覆盖度、忠实度、可识别度
- 支持 OC 共创，从设定文本生成虚构人格

### 1.5 alchaincyf/nuwa-skill

来源：https://github.com/alchaincyf/nuwa-skill

核心方法：

- 输入人物名后自动完成调研、提炼、验证
- 五层提取：怎么说话、怎么想、怎么判断、什么不做、知道局限
- 每个 Skill 明确诚实边界
- 强调提取认知框架，不是语录复读
- 遵循 Agent Skills 协议，可在 Codex、Claude Code、Cursor 等运行

### 1.6 acnlabs/openpersona

来源：https://github.com/acnlabs/openpersona

核心方法：

- 4+5+3 架构：Soul、Body、Faculty、Skill 四层
- Evolution、Economy、Vitality、Social、Rhythm 五个系统概念
- Generate、Install、Runtime 三个门
- persona.json 编译成可移植 SKILL.md
- 支持心跳式主动数据检查
- 最小 persona 只需要 identity 和 character 字段

### 1.7 cyber-immortal/cyber-figures

来源：https://github.com/cyber-immortal/cyber-figures

核心方法：

- 用多轮扫描代替一轮蒸馏
- 每轮只处理一部分转录，最后合并
- 三层身份模型：外壳、动力、底色
- 保留内在矛盾，不强行消除
- 每条特征记录真实频率和场景分布
- 明确诚实边界和不能做的事

## 2 可借鉴要点

### 2.1 证据分级

外部方案常用 verbatim、artifact、impression 或 L1-L4 标注特征来源
Aether 不要求 persona.md 携带逐特征证据等级

### 2.2 多维人格结构

常见维度：

- 表达 DNA：词汇、句式、修辞、口头禅
- 心智模型：深层信念和认知框架
- 决策启发式：面对选择时的规则
- 反模式：不该做什么
- 诚实边界：做不到什么
- 情境行为模式：什么情境下对什么人如何反应

### 2.3 冲突处理

- 不强行消除矛盾
- 单独记录 contradictions
- 把矛盾视为人格的一部分

### 2.4 质量验证

可借鉴的三维验证：

- 覆盖度：维度是否完整
- 忠实度：人格是否忠于输入材料
- 可识别度：人格是否能被独立识别

### 2.5 版本与演化

- 每次追加材料前先做快照
- 支持回滚
- 支持用户纠正

### 2.6 伦理与边界

- 蒸馏真人需获得授权
- 输出不保留真实姓名、地址等可识别信息
- 明确声明这是模拟，不是本人

## 3 对 Aether 的启示

Aether 的人格不是从真人复刻，而是从创造对话中生成

可以借鉴：

- persona.md 增加反模式和诚实边界
- 语言指纹独立成节，记录词汇、句式、口头禅和修辞偏好
- 保留人格矛盾记录，不强行统一
- 增加人格质量检查，检查维度完整度和可运行性
- 增加版本快照，支持后续人格演化

不宜照搬：

- 不需要多平台聊天记录采集
- 不需要 NER 实体归并
- 不需要 LLM-as-judge 对比真人

## 4 建议升级顺序

1. 增加 persona.md 的反模式和诚实边界
2. 增加语言指纹维度
3. 增加人格质量检查脚本
4. 增加人格版本快照
