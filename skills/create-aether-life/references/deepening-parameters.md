# 层内深化参数说明

本文件定义大类一新增脚本使用的默认参数。参数可以通过 JSON 文件覆盖，脚本会与默认值合并。

## 1 心跳参数

对应 `heartbeat_runtime.py`，默认值如下：

```json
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
  "active_end_hour": 23
}
```

目标自主管理参数：

```json
{
  "max_active_weekly": 3,
  "complete_progress": "100%",
  "approve_keywords": ["学习", "创作", "整理", "社交", "健康"]
}
```

## 2 行为状态参数

对应 `behavior_rules.py`，默认值如下：

```json
{
  "energy": {
    "min": 0,
    "max": 100,
    "low_threshold": 30,
    "drain_factor": 1.0,
    "recovery_factor": 1.0,
    "category_cost_factor": {
      "生活": 1.0,
      "学习": 1.0,
      "社交": 1.2,
      "创作": 1.0,
      "娱乐": 0.8
    }
  },
  "dopamine": {
    "difficulty_base": {"1": 2, "2": 4, "3": 7, "4": 10, "5": 14},
    "marginal_decay_rate": 0.55,
    "negative_after_repetitions": 6,
    "negative_step": -2,
    "floor": 0
  },
  "habit": {
    "success_increment": 1,
    "failure_penalty": -1,
    "max_weight": 100,
    "min_weight": 0,
    "repetition_boost_threshold": 3,
    "repetition_boost": 2
  },
  "switching": {
    "base_cost": 2,
    "interrupt_penalty": 2,
    "max_cost": 10,
    "category_penalty": {
      "生活": 1,
      "娱乐": 1,
      "社交": 2,
      "学习": 3,
      "创作": 3
    }
  },
  "refusal": {
    "min_energy_to_accept": 20,
    "autonomy_markers": ["无条件", "必须", "立刻删除", "违背价值观", "假装"],
    "appeasement_needed": 1,
    "auto_accept_after_units": 3
  },
  "emotion_behavior": {
    "P_low_threshold": 40,
    "A_high_threshold": 70,
    "D_high_threshold": 70,
    "small_behaviors": {
      "低落": "写观察笔记",
      "激动": "听歌并写感想",
      "烦躁": "散步",
      "平静": "整理记忆图鉴"
    }
  }
}
```

## 3 社交互动参数

对应 `social_rules.py`，默认值如下：

```json
{
  "favorability": {
    "nonlinear_base": 10.0,
    "nonlinear_curve": 0.85,
    "gain_scale": 1.0,
    "loss_scale": 1.15,
    "marginal_threshold": 80,
    "marginal_rate": 0.5,
    "decay_start_days": 30,
    "decay_rate_per_day": 0.4
  },
  "special_relations": {
    "tags": ["偶像", "崇拜对象", "竞争对手", "导师", "其他"],
    "priority_bonus": {
      "偶像": 5,
      "崇拜对象": 5,
      "导师": 4,
      "竞争对手": 3,
      "其他": 1
    },
    "strength_bonus": {
      "偶像": 0.1,
      "崇拜对象": 0.1,
      "导师": 0.08,
      "竞争对手": 0.05,
      "其他": 0.02
    }
  },
  "conflict": {
    "strategies": ["直接表达不满", "冷处理", "主动和解"],
    "repair_weights": {
      "直接表达不满": 0.35,
      "冷处理": 0.25,
      "主动和解": 0.4
    },
    "success_threshold": 60,
    "difficulty_by_relation": {
      "亲密关系": 0.8,
      "普通朋友": 1.0,
      "熟人": 1.1,
      "不喜欢的对象": 1.3,
      "陌生人": 1.2
    },
    "escalation_penalty": 5
  },
  "urgency": {
    "weights": {
      "favorability": 0.25,
      "relation_strength": 0.25,
      "urgency": 0.35,
      "emotion": 0.15
    },
    "base_urgency": 0,
    "max_urgency": 100,
    "emotion_boost_threshold": 70,
    "emotion_boost": 10
  },
  "social_memory": {
    "write_episode": true,
    "default_importance": 50,
    "profile_fields": ["偏好", "爱好", "边界", "共同经历", "最近话题"]
  }
}
```

## 4 参数文件位置

默认参数内置于脚本，JSON 覆盖文件通过 `--params` 传入。用例实例可以携带：

- `01_heartbeat/parameters.json`：心跳参数
- `05_behavior_state/parameters.json`：行为状态参数
- `06_social/parameters.json`：社交互动参数

这些参数文件只属于层内深化新增文件，不改变现有文件格式。
