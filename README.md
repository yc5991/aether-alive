# @deepseek-ai/dsh-alive

[![CI](https://github.com/yc5991/aether-alive/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yc5991/aether-alive/actions/workflows/ci.yml)

## 离线心跳演示

运行 `python skills/create-aether-life/scripts/demo_heartbeat.py`。脚本从插件的六层模板创建 Orchard 示例，使用心跳日志接口写入三条预设事件，再按时间回放。加上 `--output ./example-life` 可保留实例目录，在编辑器里查看六层文件和运行记录。

> Aether 数字生命插件 · 让 DeepSeek Harness 拥有“可创建、可启动、可持续心跳”的数字生命能力。

`dsh-alive` 是一个自包含的 Cordis 插件，内置完整的 `create-aether-life` skill，并通过 `/alive create`、`/alive start <name>` 和模型工具 `alive_start` 驱动数字生命的创建与启动。

---

## ✨ 功能特性

- 🧬 **内置完整 skill**：`create-aether-life` 随插件分发，包含 `SKILL.md`、`references/`、`scripts/`、`assets/instance-template/`
- 🚀 **按需创建**：默认只加载，不自动做任何事
- 🎛️ **人类命令**：
  - `/alive create`：加载创建 skill
  - `/alive start <name>`：启动指定数字生命
- 🤖 **模型工具**：`alive_start`，让 skill 创建完成后可以直接启动
- 💓 **持续心跳**：读取 `01_heartbeat/pulse.md` → 注入上下文 → 创建 goal → 由 dsh goal-round-driver 持续执行
- 📦 **可分发**：npm bundle 格式，`dsh plugin add` 即可安装

---

## 🧠 工作流程

```text
/alive create
    │
    ▼
加载 create-aether-life skill
    │
    ▼
创建 digital-life/<name> 六层实例
    │
    ▼
校验实例
    │
    ▼
运行 /alive start <name>  或调用 alive_start
    │
    ▼
创建新对话（工作区 = digital-life/<name>）
    │
    ▼
读取 01_heartbeat/pulse.md
    │
    ▼
注入 pulse.md 内容
    │
    ▼
创建 goal：按照 pulse.md 持续执行心跳
    │
    ▼
dsh goal-round-driver 自动持续执行
```

---

## 📦 安装

### 从 tarball 安装

```sh
dsh plugin --profile demo add ./deepseek-ai-dsh-alive-0.1.0-rc.5.tgz
```

### 从本地目录安装

```sh
dsh plugin --profile demo add /path/to/aether-alive
```

### 本地开发测试

```sh
npm install
npm run build
pnpm dsh web --patch /path/to/aether-alive/dev-patch.yml
```

---

## 🚀 快速开始

1. 启动 dsh：

```sh
pnpm dsh web --patch /path/to/aether-alive/dev-patch.yml
```

2. 创建数字生命：

```text
/alive create
```

3. 创建完成后，skill 会自动启动：

```text
/alive start aurora
```

4. 新对话中会看到：

```text
[dsh-alive] 当前数字生命实例：...
请按照以下 pulse.md 持续执行心跳：
...
```

---

## 🎛️ 命令与工具

| 入口 | 类型 | 作用 |
|---|---|---|
| `/alive create` | 人类命令 | 加载 `create-aether-life` skill 到当前对话 |
| `/alive start <name>` | 人类命令 | 创建新对话并启动数字生命心跳 |
| `alive_start` | 模型工具 | 让模型在 skill 流程中直接启动数字生命 |

---

## ⚙️ 配置

```yaml
- id: dsh-alive
  name: '@deepseek-ai/dsh-alive'
  config:
    # 单个数字生命实例目录；留空则按 instancesDir 解析
    instanceDir: ''
    # 数字生命实例的根目录，默认 digital-life
    instancesDir: 'digital-life'
    # 持续心跳 goal 的文本
    goalText: '按照 pulse.md 持续执行心跳'
    # 兼容字段；当前版本只通过命令/工具触发，不会自动启动
    manual: true
```

### 实例目录解析顺序

1. `instanceDir` 配置（精确匹配）
2. `instancesDir/<name>`
3. 当前工作区 `digital-life/<name>`

---

## 📁 项目结构

```text
aether-alive/
├── package.json
├── tsconfig.json
├── README.md
├── cordis.patch.yml
├── dev-patch.yml
├── skills/
│   └── create-aether-life/
│       ├── SKILL.md
│       ├── agents/
│       ├── assets/
│       │   └── instance-template/
│       ├── references/
│       └── scripts/
└── src/
    ├── index.ts       # 插件入口
    ├── commands.ts    # /alive 命令
    ├── tools.ts       # alive_start 模型工具
    ├── pulse.ts       # pulse.md 读取、注入、goal 启动
    ├── skill.ts       # 内置 skill 注册
    ├── types.ts       # 配置与类型
    └── invariant.ts   # invariant companion
```

---

## 🛠️ 开发

```sh
npm install
npm run build
```

---

## 📤 打包分发

```sh
npm run build
npm pack
```

生成：

```text
deepseek-ai-dsh-alive-0.1.0-rc.5.tgz
```

产物包含：

- `lib/`
- `skills/create-aether-life/`
- `cordis.patch.yml`
- `README.md`

别人拿到 tarball 后直接 `dsh plugin add` 即可使用。

---

## ❓ 常见问题

### 1. 插件加载后没有任何反应？

正常。插件默认只注册 skill 和命令，不会自动启动。

请使用：

```text
/alive create
```

### 2. 创建完实例后没有自动启动？

确认 skill 是否完整复制，并且当前环境有 `alive_start` 工具。

也可以手动启动：

```text
/alive start aurora
```

### 3. 不想自动持续跑？

当前版本不会自动启动，只有 `/alive start <name>` 或 `alive_start` 会启动。

如果已经启动，想停止，可以让 agent：

```text
清除当前 goal
```

---

## 📄 License

MIT
