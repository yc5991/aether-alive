# 三种创造模式真实用例

本文件记录模式 A、B、C 的真实用例运行结果。用例实例由 `mode_cases.py` 生成到 `tmp/layer-deepening-cases/`，实例文件不写来源；调研材料、聊天导出和运行报告放在实例目录之外。

## 1 模式 A：历史人物生成

### 用例内容

- 对象：李清照（公众历史人物，仅使用公开资料）
- 聚焦方向：词作、人生转折、独立判断
- 蒸馏档位：标准

### 生成文件

- `tmp/layer-deepening-cases/mode-a/`：模式 A 实例
- `tmp/layer-deepening-cases/mode-a-research/`：六维调研目录和提示词
- `tmp/layer-deepening-cases/mode-a-report.md`：运行报告

### 验证

```text
python scripts/validate_deepening.py --cases-dir tmp/layer-deepening-cases
python scripts/validate_persona.py tmp/layer-deepening-cases/mode-a/02_soul/persona.md
python scripts/validate_behavior.py tmp/layer-deepening-cases/mode-a
```

## 2 模式 B：聊天记录生成

### 用例内容

- 输入：脱敏后的微信聊天导出示例
- 关系背景：长期朋友
- 输出人格：小满

### 生成文件

- `tmp/layer-deepening-cases/mode-b/`：模式 B 实例
- `tmp/layer-deepening-cases/mode-b-export/`：原始示例和解析结果
- `tmp/layer-deepening-cases/mode-b-report.md`：运行报告

### 验证

```text
python scripts/chat_export_parsers.py parse --input tmp/layer-deepening-cases/mode-b-export/wechat.txt
python scripts/validate_deepening.py --cases-dir tmp/layer-deepening-cases
```

## 3 模式 C：纯对话自定义

### 用例内容

- 代号：小屿
- 性格画像：安静、好奇、重视自主
- 价值观：真实、成长、温和

### 生成文件

- `tmp/layer-deepening-cases/mode-c/`：模式 C 实例
- `tmp/layer-deepening-cases/mode-c-report.md`：运行报告

### 验证

```text
python scripts/validate_deepening.py --cases-dir tmp/layer-deepening-cases
```

## 4 实例文件来源约束

三个用例实例的 `02_soul/persona.md`、`03_memory/`、`05_behavior_state/`、`06_social/` 均不写来源。模式 A 的来源只出现在 `mode-a-research/`，模式 B 的导出和脱敏过程只出现在 `mode-b-export/` 与报告。
