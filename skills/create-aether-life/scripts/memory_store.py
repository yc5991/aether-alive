#!/usr/bin/env python3
"""Read and write Aether memory files through stable interfaces."""

import argparse
import datetime
import json
import math
import random
import re
import sys
import uuid
from pathlib import Path

MEMORY_DIR = "03_memory"
EPISODES_DIR = "episodes"

EPISODE_FIELDS = [
    "记忆编号",
    "时间戳",
    "参与者",
    "事件描述",
    "我的感受",
    "重要性评分",
    "保留强度",
    "锚定保护",
    "聚类编号",
    "整合来源",
    "上下文压缩",
]
SEMANTIC_FIELDS = ["内容", "重要性", "锚定情景"]
DREAM_FIELDS = ["最近梦境时间", "梦境内容", "梦境来源"]
CONSOLIDATION_FIELDS = ["最近整理时间", "新学到的知识", "遗忘的琐事", "整合的经验"]

HIGH_IMPORTANCE = 80
LOW_IMPORTANCE = 40
CLEANUP_RETENTION = 15.0
SIMILARITY_THRESHOLD = 0.72

EMOTION_KEYWORDS = [
    "开心", "快乐", "兴奋", "平静", "好奇", "感动", "幸福", "温暖",
    "难过", "悲伤", "委屈", "失望", "孤独", "害怕", "紧张", "焦虑",
    "愤怒", "生气", "疲惫", "惊喜", "不安", "遗憾", "怀念", "期待",
]

RECALL_CUES = [
    "还记得", "回忆", "想起", "记得", "当时", "那次", "过去",
    "以前", "曾经", "往事", "发生了什么",
]

DREAM_SCENES = [
    ("一条没有尽头的路", "上"),
    ("熟悉又陌生的房间", "里"),
    ("一片微微发光的森林", "里"),
    ("安静的海边", ""),
    ("人来人往的街道", "上"),
]


def memory_path(instance_dir):
    """Return the memory directory for an instance."""
    return Path(instance_dir) / MEMORY_DIR


def parse_blocks(text):
    """Split dash-list markdown into entry blocks."""
    blocks = []
    current = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            current.append(stripped)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    return blocks


def block_to_dict(block):
    """Convert a dash-list entry block into a dictionary."""
    result = {}
    for line in block:
        if "：" in line:
            key, value = line.split("：", 1)
        elif ":" in line:
            key, value = line.split(":", 1)
        else:
            continue
        result[key.lstrip("- ").strip()] = value.strip()
    return result


def _read_records(path):
    """Return dash-list records from one markdown file."""
    if not path.is_file():
        return []
    return [
        block_to_dict(block)
        for block in parse_blocks(path.read_text(encoding="utf-8"))
        if block_to_dict(block)
    ]


def _format_record(record, field_order):
    """Format a record as dash-list markdown preserving field order."""
    lines = []
    seen = set()
    for key in field_order:
        if key not in record or key.startswith("_"):
            continue
        lines.append(f"- {key}：{record[key]}")
        seen.add(key)
    for key, value in record.items():
        if key in seen or key.startswith("_"):
            continue
        lines.append(f"- {key}：{value}")
    return "\n".join(lines)


def _append_record(path, header, record, field_order):
    """Append one record to a markdown file, creating the header when needed."""
    entry = _format_record(record, field_order)
    if path.exists() and path.read_text(encoding="utf-8").strip():
        text = path.read_text(encoding="utf-8").rstrip() + "\n\n" + entry + "\n"
    else:
        text = header + "\n\n" + entry + "\n"
    path.write_text(text, encoding="utf-8")
    return path


def _new_memory_id(timestamp=None):
    """Create an episodic memory id from a timestamp."""
    value = timestamp or datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    compact = re.sub(r"\D", "", str(value))[:14]
    if not compact:
        compact = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    return f"M-{compact}-{uuid.uuid4().hex[:6]}"


def load_episodes(instance_dir):
    """Load all episode records with their source filename."""
    episodes = memory_path(instance_dir) / EPISODES_DIR
    records = []
    if not episodes.is_dir():
        return records
    for path in sorted(episodes.glob("*.md")):
        for block in parse_blocks(path.read_text(encoding="utf-8")):
            record = block_to_dict(block)
            if record:
                record["_source"] = path.name
                records.append(record)
    return records


def save_episodes(instance_dir, records):
    """Write episode records back to daily files."""
    episodes = memory_path(instance_dir) / EPISODES_DIR
    episodes.mkdir(parents=True, exist_ok=True)
    by_date = {}
    for record in records:
        if not record.get("记忆编号"):
            record["记忆编号"] = _new_memory_id(record.get("时间戳"))
        timestamp = str(record.get("时间戳", "") or "")
        date = timestamp[:10]
        if len(date) != 10:
            date = Path(str(record.get("_source", ""))).stem
        if len(date) != 10:
            date = datetime.date.today().isoformat()
        by_date.setdefault(date, []).append(record)
    for date, daily_records in by_date.items():
        blocks = [_format_record(record, EPISODE_FIELDS) for record in daily_records]
        text = f"# {date}\n\n" + "\n\n".join(blocks) + "\n"
        (episodes / f"{date}.md").write_text(text, encoding="utf-8")
    for path in episodes.glob("*.md"):
        if path.stem not in by_date:
            path.unlink()


def write_episode(instance_dir, timestamp, participants, event, feeling, importance):
    """Append one episodic memory entry to the daily episode file."""
    record = {
        "记忆编号": _new_memory_id(timestamp),
        "时间戳": timestamp,
        "参与者": participants,
        "事件描述": event,
        "我的感受": feeling,
        "重要性评分": str(importance),
    }
    records = load_episodes(instance_dir)
    records.append(record)
    save_episodes(instance_dir, records)
    date = timestamp[:10] if len(timestamp) >= 10 else datetime.date.today().isoformat()
    path = memory_path(instance_dir) / EPISODES_DIR / f"{date}.md"
    return path


def _bigrams(text):
    """Return character bigrams for a piece of text."""
    normalized = re.sub(r"[\s\W_]+", "", str(text).lower())
    return [normalized[index:index + 2] for index in range(len(normalized) - 1)]


def _vectorize(text):
    """Build a normalized character-bigram vector."""
    counts = {}
    for gram in _bigrams(text):
        counts[gram] = counts.get(gram, 0) + 1
    norm = math.sqrt(sum(value * value for value in counts.values()))
    if norm == 0:
        return {}
    return {gram: count / norm for gram, count in counts.items()}


def _cosine_similarity(left, right):
    """Return cosine similarity between two sparse vectors."""
    if not left or not right:
        return 0.0
    return sum(left[gram] * right[gram] for gram in left if gram in right)


def _semantic_similarity(left, right):
    """Return character-bigram semantic similarity."""
    return _cosine_similarity(_vectorize(left), _vectorize(right))


def _participant_overlap(left, right):
    """Return Jaccard overlap between participant lists."""
    left_set = {
        part for part in re.split(r"[，,、\s]+", str(left or ""))
        if part and part != "无"
    }
    right_set = {
        part for part in re.split(r"[，,、\s]+", str(right or ""))
        if part and part != "无"
    }
    if not left_set and not right_set:
        return 1.0
    if not left_set or not right_set:
        return 0.0
    return len(left_set & right_set) / len(left_set | right_set)


def _record_similarity(left, right):
    """Combine event semantics and participant overlap."""
    event_score = _semantic_similarity(
        left.get("事件描述", ""), right.get("事件描述", "")
    )
    participant_score = _participant_overlap(
        left.get("参与者", ""), right.get("参与者", "")
    )
    return round(0.75 * event_score + 0.25 * participant_score, 4)


def _record_text(record, active_recall=False):
    """Return fields allowed for retrieval in the current recall mode."""
    keys = ["时间戳", "参与者", "事件描述"]
    if active_recall:
        keys.append("我的感受")
    return " ".join(str(record.get(key, "") or "") for key in keys)


def _query_terms(query):
    """Split a query into searchable terms."""
    return [
        part for part in re.split(r"[\s，。！？、；：,.!?;:]+", str(query or "").strip())
        if part
    ]


def _keyword_score(query, text):
    """Score exact and n-gram keyword matches."""
    full_query = str(query or "").strip()
    score = 0.0
    if full_query and full_query in text:
        score += 2.0
    for term in _query_terms(query):
        if term in text:
            score += 1.0
    if full_query:
        for gram in _bigrams(full_query):
            if gram in text:
                score += 0.1
    return score


def get_relevant_episodes(
    instance_dir, query=None, limit=5, active_recall=False, vector=False
):
    """Return episode entries matching query, newest first by default."""
    records = load_episodes(instance_dir)
    if not query:
        records.sort(key=lambda record: record.get("时间戳", ""), reverse=True)
        return records[:limit]

    scored = []
    for record in records:
        text = _record_text(record, active_recall=active_recall)
        keyword_score = _keyword_score(query, text)
        if vector:
            score = round(
                keyword_score * 1.5 + _semantic_similarity(query, text) * 2.0,
                4,
            )
        else:
            score = keyword_score
        if score <= 0:
            continue
        item = dict(record)
        item["_score"] = score
        scored.append(item)
    scored.sort(
        key=lambda item: (item["_score"], item.get("时间戳", "")),
        reverse=True,
    )
    return scored[:limit]


def semantic_search(instance_dir, query, limit=5, active_recall=False):
    """Return episodes ranked by semantic vector similarity."""
    return get_relevant_episodes(
        instance_dir,
        query=query,
        limit=limit,
        active_recall=active_recall,
        vector=True,
    )


def should_active_recall(query):
    """Judge whether a query is an active-recall request."""
    text = str(query or "")
    cues = [cue for cue in RECALL_CUES if cue in text]
    emotions = [word for word in EMOTION_KEYWORDS if word in text]
    return {
        "active_recall": bool(cues),
        "matched_cues": cues,
        "emotion_keywords": emotions,
    }


def get_procedural_habits(instance_dir):
    """Return all procedural memory entries."""
    path = memory_path(instance_dir) / "procedural.md"
    if not path.is_file():
        return []
    habits = []
    for block in parse_blocks(path.read_text(encoding="utf-8")):
        habit = block_to_dict(block)
        if habit:
            habits.append(habit)
    return habits


def _split_values(value):
    """Split a string or list into non-empty values."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    return [
        item.strip()
        for item in re.split(r"[，,、\s]+", str(value))
        if item.strip()
    ]


def _semantic_anchors(instance_dir):
    """Return all episode anchors declared by semantic memory."""
    anchors = set()
    path = memory_path(instance_dir) / "semantic.md"
    for record in _read_records(path):
        anchors.update(_split_values(record.get("锚定情景")))
    return anchors


def _is_anchored(record, anchors):
    """Return whether an episode is protected by a semantic anchor."""
    return bool(anchors) and (
        record.get("记忆编号") in anchors or record.get("时间戳") in anchors
    )


def update_semantic(instance_dir, content, importance, anchors=None):
    """Upsert one semantic memory entry and re-sort by importance."""
    path = memory_path(instance_dir) / "semantic.md"
    blocks = _read_records(path) if path.is_file() else []
    existing = next((block for block in blocks if block.get("内容") == content), None)
    if existing and anchors is None:
        anchors = existing.get("锚定情景")
    blocks = [block for block in blocks if block.get("内容") != content]
    entry = {"内容": content, "重要性": str(importance)}
    if anchors:
        entry["锚定情景"] = "，".join(_split_values(anchors))
    blocks.append(entry)
    blocks.sort(
        key=lambda block: int(block.get("重要性", 0) or 0),
        reverse=True,
    )
    text = "# 语义记忆\n\n" + "\n\n".join(
        _format_record(block, SEMANTIC_FIELDS) for block in blocks
    ) + "\n"
    path.write_text(text, encoding="utf-8")
    return path


def _now_iso(now=None):
    """Return an ISO timestamp with seconds precision."""
    if now is None:
        now = datetime.datetime.now().astimezone()
    return now.isoformat(timespec="seconds")


def _parse_timestamp(value):
    """Parse a timestamp string, defaulting naive values to UTC."""
    try:
        parsed = datetime.datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed


def _age_days(timestamp, now=None):
    """Return age of a timestamp in days."""
    parsed = _parse_timestamp(timestamp)
    if parsed is None:
        return 0.0
    if now is None:
        now = datetime.datetime.now(datetime.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=datetime.timezone.utc)
    return max(0.0, (now - parsed).total_seconds() / 86400.0)


def _decay_rate(importance):
    """Return daily decay rate and retention floor by importance band."""
    if importance > HIGH_IMPORTANCE:
        return 0.003, 60.0
    if importance >= LOW_IMPORTANCE:
        return 0.01, 30.0
    return 0.03, 10.0


def _retention_score(record, now=None):
    """Compute exponential retention from importance and age."""
    try:
        importance = int(record.get("重要性评分", 0) or 0)
    except (TypeError, ValueError):
        importance = 0
    rate, floor = _decay_rate(importance)
    age = _age_days(record.get("时间戳"), now=now)
    retention = importance * math.exp(-rate * age)
    if importance <= 0:
        return 0.0
    return round(min(importance, max(floor, retention)), 2)


def decay_episodes(instance_dir, now=None):
    """Apply forgetting decay and mark anchored protection."""
    anchors = _semantic_anchors(instance_dir)
    records = load_episodes(instance_dir)
    report = []
    for record in records:
        retention = _retention_score(record, now=now)
        anchored = _is_anchored(record, anchors)
        record["保留强度"] = str(retention)
        record["锚定保护"] = "是" if anchored else "否"
        report.append({
            "记忆编号": record.get("记忆编号"),
            "时间戳": record.get("时间戳"),
            "保留强度": retention,
            "锚定保护": record["锚定保护"],
        })
    save_episodes(instance_dir, records)
    return report


def clean_episodes(instance_dir, threshold=CLEANUP_RETENTION, now=None):
    """Remove unanchored episodes below the retention threshold."""
    anchors = _semantic_anchors(instance_dir)
    records = load_episodes(instance_dir)
    kept = []
    removed = []
    for record in records:
        if record.get("保留强度") is None:
            record["保留强度"] = str(_retention_score(record, now=now))
        try:
            retention = float(record.get("保留强度", 0))
        except (TypeError, ValueError):
            retention = 0.0
        if (
            not _is_anchored(record, anchors)
            and record.get("上下文压缩") != "是"
            and retention < threshold
        ):
            removed.append(record)
        else:
            kept.append(record)
    save_episodes(instance_dir, kept)
    return removed


def _unique_values(records, field):
    """Return unique values from records in first-seen order."""
    values = []
    for record in records:
        for part in re.split(r"[，,、；;]+", str(record.get(field, "") or "")):
            part = part.strip()
            if part and part not in values:
                values.append(part)
    return values


def _unique_participants(records):
    """Return merged participants, treating 无 as an empty list."""
    values = [value for value in _unique_values(records, "参与者") if value != "无"]
    return values or ["无"]


def cluster_similar_episodes(instance_dir, threshold=SIMILARITY_THRESHOLD):
    """Merge unanchored episodes whose similarity passes the threshold."""
    anchors = _semantic_anchors(instance_dir)
    records = load_episodes(instance_dir)
    pool = [
        record for record in records
        if (
            not _is_anchored(record, anchors)
            and record.get("上下文压缩") != "是"
        )
    ]
    used = [False] * len(pool)
    clusters = []
    for index, record in enumerate(pool):
        if used[index]:
            continue
        group = [record]
        used[index] = True
        for other_index in range(index + 1, len(pool)):
            if (
                not used[other_index]
                and _record_similarity(record, pool[other_index]) >= threshold
            ):
                group.append(pool[other_index])
                used[other_index] = True
        if len(group) > 1:
            clusters.append(group)

    if not clusters:
        return []

    removed_keys = set()
    merged_records = []
    for group in clusters:
        sources = [
            record.get("记忆编号") or record.get("时间戳")
            for record in group
        ]
        latest_timestamp = max(
            (record.get("时间戳", "") or "" for record in group),
            default="",
        )
        cluster_compact = re.sub(r"\D", "", latest_timestamp)[:12] or "unknown"
        merged = {
            "记忆编号": _new_memory_id(latest_timestamp or None),
            "时间戳": latest_timestamp,
            "参与者": "、".join(_unique_participants(group)),
            "事件描述": "；".join(_unique_values(group, "事件描述")),
            "我的感受": "、".join(_unique_values(group, "我的感受")),
            "重要性评分": str(
                max(int(record.get("重要性评分", 0) or 0) for record in group)
            ),
            "聚类编号": f"C-{cluster_compact}",
            "整合来源": "、".join(str(source) for source in sources),
        }
        merged_records.append(merged)
        for record in group:
            removed_keys.add((
                record.get("记忆编号"),
                record.get("时间戳"),
                record.get("_source", ""),
            ))

    kept = [
        record for record in records
        if (
            record.get("记忆编号"),
            record.get("时间戳"),
            record.get("_source", ""),
        ) not in removed_keys
    ]
    kept.extend(merged_records)
    save_episodes(instance_dir, kept)
    return clusters


def _event_stem(event):
    """Remove a leading 我 so dream sentences read naturally."""
    text = str(event or "").strip()
    if text.startswith("我"):
        return text[1:].lstrip("，, ")
    return text


def _dream_content(fragments, rng):
    """Recombine episode fragments into one dream narrative."""
    scenes = rng.sample(DREAM_SCENES, min(len(fragments), 3))
    parts = []
    for fragment, (scene, place) in zip(fragments, scenes):
        stem = _event_stem(fragment.get("事件描述", "一段模糊的经历"))
        participants = str(fragment.get("参与者", "") or "")
        if participants and participants != "无":
            parts.append(f"我和{participants}在{scene}{place}，{stem}")
        else:
            parts.append(f"我在{scene}{place}，{stem}")
    feelings = _unique_values(fragments, "我的感受")
    feeling_text = "、".join(feelings) if feelings else "一丝说不清的情绪"
    return "；".join(parts) + f"。醒来后，{feeling_text}仍然留在心里。"


def generate_dream(instance_dir, seed=None, now=None):
    """Create a dream from 2-3 same-day episodes, falling back to recent ones."""
    records = load_episodes(instance_dir)
    if len(records) < 2:
        return None
    if now is None:
        now = datetime.datetime.now().astimezone()
    today = now.date().isoformat()
    same_day = [
        record for record in records
        if str(record.get("时间戳", ""))[:10] == today
    ]
    pool = same_day if len(same_day) >= 2 else records
    rng = random.Random(seed)
    chosen = rng.sample(pool, min(3, len(pool)))
    if len(chosen) < 2:
        return None
    entry = {
        "最近梦境时间": _now_iso(now),
        "梦境内容": _dream_content(chosen, rng),
        "梦境来源": "、".join(
            str(record.get("记忆编号") or record.get("时间戳"))
            for record in chosen
        ),
    }
    path = memory_path(instance_dir) / "dreams.md"
    return _append_record(path, "# 梦境记录", entry, DREAM_FIELDS)


def consolidate_dreams(instance_dir, seed=None, now=None):
    """Run the dream-stage memory pipeline: scan, integrate, decay, clean, report."""
    if now is None:
        now = datetime.datetime.now().astimezone()
    scanned = load_episodes(instance_dir)
    integrated = cluster_similar_episodes(instance_dir)
    decayed = decay_episodes(instance_dir, now=now)
    removed = clean_episodes(instance_dir, now=now)
    dream_path = generate_dream(instance_dir, seed=seed, now=now)

    if integrated:
        knowledge = (
            f"从 {len(integrated)} 组相似情景中归纳出 "
            f"{len(integrated)} 条整合记忆"
        )
        integrated_text = "；".join(
            "、".join(
                str(record.get("记忆编号") or record.get("时间戳"))
                for record in group
            )
            for group in integrated
        )
    else:
        knowledge = "暂无新增语义认知"
        integrated_text = "暂无"
    removed_text = "；".join(
        record.get("事件描述", "未命名记忆") for record in removed
    ) if removed else "暂无"

    consolidation = {
        "最近整理时间": _now_iso(now),
        "新学到的知识": knowledge,
        "遗忘的琐事": removed_text,
        "整合的经验": integrated_text,
    }
    consolidation_path = memory_path(instance_dir) / "consolidation.md"
    text = (
        "# 记忆整理记录\n\n"
        + _format_record(consolidation, CONSOLIDATION_FIELDS)
        + "\n"
    )
    consolidation_path.write_text(text, encoding="utf-8")

    return {
        "dream_path": str(dream_path) if dream_path else None,
        "scanned": len(scanned),
        "integrated_clusters": len(integrated),
        "decayed": len(decayed),
        "cleaned": len(removed),
        "dream_generated": dream_path is not None,
    }


def _consolidation_records(instance_dir):
    """Return all consolidation records."""
    return _read_records(memory_path(instance_dir) / "consolidation.md")


def compress_context(
    instance_dir, now=None, older_than_days=7, max_records=50
):
    """Fold older unanchored episodes into consolidation.md and mark them."""
    if now is None:
        now = datetime.datetime.now().astimezone()
    anchors = _semantic_anchors(instance_dir)
    records = load_episodes(instance_dir)
    candidates = [
        record for record in records
        if (
            not _is_anchored(record, anchors)
            and record.get("上下文压缩") != "是"
            and _age_days(record.get("时间戳"), now=now) >= older_than_days
        )
    ]
    candidates.sort(key=lambda record: record.get("时间戳", ""))
    chosen = candidates[:max_records]
    if not chosen:
        return {
            "compressed": 0,
            "marked": 0,
            "consolidation_path": str(
                memory_path(instance_dir) / "consolidation.md"
            ),
            "summary": "",
        }

    for record in chosen:
        record["上下文压缩"] = "是"

    source_text = "；".join(
        f"{record.get('时间戳', '')} {record.get('事件描述', '')}"
        + (
            f"（{record.get('我的感受', '')}）"
            if record.get("我的感受")
            and record.get("我的感受") != "未记录"
            else ""
        )
        for record in chosen
    )
    source_ids = "、".join(
        str(record.get("记忆编号") or record.get("时间戳"))
        for record in chosen
    )
    timestamps = [
        str(record.get("时间戳", "") or "")
        for record in chosen
        if record.get("时间戳")
    ]
    scope = (
        f"{min(timestamps)[:10]} 至 {max(timestamps)[:10]}"
        if timestamps
        else "未知"
    )
    entry = {
        "最近整理时间": _now_iso(now),
        "新学到的知识": (
            f"上下文压缩：将 {len(chosen)} 条旧情景折叠为一条摘要"
        ),
        "遗忘的琐事": "暂无（原情景保留在 episodes）",
        "整合的经验": f"已压缩 {len(chosen)} 条情景记忆",
        "压缩内容": source_text,
        "压缩来源": source_ids,
        "压缩范围": scope,
    }
    path = memory_path(instance_dir) / "consolidation.md"
    _append_record(
        path,
        "# 记忆整理记录",
        entry,
        CONSOLIDATION_FIELDS
        + ["压缩内容", "压缩来源", "压缩范围"],
    )
    save_episodes(instance_dir, records)
    return {
        "compressed": len(chosen),
        "marked": len(chosen),
        "consolidation_path": str(path),
        "summary": source_text,
    }


def build_context_summary(instance_dir, limit=5, max_length=500):
    """Build a compact memory summary for context injection."""
    all_episodes = load_episodes(instance_dir)
    episodes = [
        record for record in all_episodes
        if record.get("上下文压缩") != "是"
    ]
    episodes.sort(key=lambda record: record.get("时间戳", ""), reverse=True)
    episodes = episodes[:limit]
    consolidation = _consolidation_records(instance_dir)
    consolidation.sort(
        key=lambda record: record.get("最近整理时间", ""),
        reverse=True,
    )
    semantic = _read_records(memory_path(instance_dir) / "semantic.md")
    habits = get_procedural_habits(instance_dir)

    lines = []
    compression_records = [
        record for record in consolidation if record.get("压缩内容")
    ]
    latest_consolidation = (
        compression_records[0]
        if compression_records
        else (consolidation[0] if consolidation else {})
    )
    compressed = (
        latest_consolidation.get("压缩内容")
        or latest_consolidation.get("整合的经验")
        or ""
    )
    if compressed:
        lines.append("【记忆整理】")
        lines.append(f"- {compressed}")
    lines.append("【近期记忆】")
    for record in episodes:
        timestamp = record.get("时间戳", "")
        event = record.get("事件描述", "")
        feeling = record.get("我的感受", "")
        feeling_text = (
            f"（感受：{feeling}）"
            if feeling and feeling != "未记录"
            else ""
        )
        lines.append(f"- {timestamp} {event}{feeling_text}")
    lines.append("【长期认知】")
    for record in semantic[:5]:
        lines.append(f"- {record.get('内容', '')}")
    lines.append("【程序习惯】")
    for habit in habits[:5]:
        lines.append(
            f"- {habit.get('触发条件', '')}：{habit.get('行为模式', '')}"
        )

    summary = "\n".join(lines)
    if len(summary) > max_length:
        summary = summary[:max_length].rstrip() + "..."
    return {
        "summary": summary,
        "episode_count": len(episodes),
        "compressed_episode_count": sum(
            1 for record in all_episodes
            if record.get("上下文压缩") == "是"
        ),
        "consolidation_count": len(consolidation),
        "semantic_count": len(semantic),
        "procedural_count": len(habits),
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Aether memory layer interfaces")
    subparsers = parser.add_subparsers(dest="command", required=True)

    write_parser = subparsers.add_parser("write-episode", help="append an episodic memory")
    write_parser.add_argument("--instance", required=True)
    write_parser.add_argument("--timestamp", default=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
    write_parser.add_argument("--participants", default="无")
    write_parser.add_argument("--event", required=True)
    write_parser.add_argument("--feeling", default="未记录")
    write_parser.add_argument("--importance", type=int, default=50)

    list_parser = subparsers.add_parser("list-episodes", help="search episodic memories")
    list_parser.add_argument("--instance", required=True)
    list_parser.add_argument("--query", default=None)
    list_parser.add_argument("--limit", type=int, default=5)
    list_parser.add_argument(
        "--active-recall",
        action="store_true",
        help="allow emotion fields as retrieval terms",
    )
    list_parser.add_argument(
        "--vector",
        action="store_true",
        help="rank by semantic vector similarity",
    )

    recall_parser = subparsers.add_parser(
        "recall", help="judge and run active recall retrieval"
    )
    recall_parser.add_argument("--instance", required=True)
    recall_parser.add_argument("--query", required=True)
    recall_parser.add_argument("--limit", type=int, default=5)

    judge_parser = subparsers.add_parser(
        "should-recall", help="judge whether a query is active recall"
    )
    judge_parser.add_argument("--query", required=True)

    habits_parser = subparsers.add_parser("habits", help="list procedural habits")
    habits_parser.add_argument("--instance", required=True)

    semantic_parser = subparsers.add_parser("update-semantic", help="upsert a semantic memory")
    semantic_parser.add_argument("--instance", required=True)
    semantic_parser.add_argument("--content", required=True)
    semantic_parser.add_argument("--importance", type=int, default=50)
    semantic_parser.add_argument(
        "--anchor",
        default=None,
        help="episode ids or timestamps anchored by this semantic memory",
    )

    dream_parser = subparsers.add_parser("consolidate-dreams", help="generate a dream and refresh consolidation")
    dream_parser.add_argument("--instance", required=True)
    dream_parser.add_argument("--seed", type=int, default=None)

    context_parser = subparsers.add_parser(
        "context", help="generate a memory summary for context injection"
    )
    context_parser.add_argument("--instance", required=True)
    context_parser.add_argument("--limit", type=int, default=5)
    context_parser.add_argument("--max-length", type=int, default=500)

    compress_parser = subparsers.add_parser(
        "compress-context",
        help="fold older episodes into consolidation.md and mark them",
    )
    compress_parser.add_argument("--instance", required=True)
    compress_parser.add_argument("--older-than-days", type=int, default=7)
    compress_parser.add_argument("--max-records", type=int, default=50)

    args = parser.parse_args()

    if args.command == "write-episode":
        path = write_episode(args.instance, args.timestamp, args.participants, args.event, args.feeling, args.importance)
        print(f"written: {path}")
    elif args.command == "list-episodes":
        records = get_relevant_episodes(
            args.instance,
            query=args.query,
            limit=args.limit,
            active_recall=args.active_recall,
            vector=args.vector,
        )
        print(json.dumps(records, ensure_ascii=False, indent=2))
    elif args.command == "recall":
        judge = should_active_recall(args.query)
        records = semantic_search(
            args.instance,
            args.query,
            limit=args.limit,
            active_recall=judge["active_recall"],
        )
        print(json.dumps({"judge": judge, "results": records}, ensure_ascii=False, indent=2))
    elif args.command == "should-recall":
        print(json.dumps(should_active_recall(args.query), ensure_ascii=False, indent=2))
    elif args.command == "habits":
        print(json.dumps(get_procedural_habits(args.instance), ensure_ascii=False, indent=2))
    elif args.command == "update-semantic":
        path = update_semantic(
            args.instance,
            args.content,
            args.importance,
            anchors=args.anchor,
        )
        print(f"updated: {path}")
    elif args.command == "consolidate-dreams":
        report = consolidate_dreams(args.instance, args.seed)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.command == "context":
        print(
            json.dumps(
                build_context_summary(
                    args.instance,
                    limit=args.limit,
                    max_length=args.max_length,
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "compress-context":
        print(
            json.dumps(
                compress_context(
                    args.instance,
                    older_than_days=args.older_than_days,
                    max_records=args.max_records,
                ),
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
