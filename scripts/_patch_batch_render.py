"""把渲染阶段从「整篇一次调用 + 截断」改成「按章节分批」：不丢章节，成本可控。"""

from __future__ import annotations

import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "app" / "agents" / "pipeline.py"

OLD = '''def _render_outputs(llm, course_name: str, outline: list[OutlineNode]) -> dict:
    compact = {
        "course_name": course_name,
        "chapters": [{
            "title": node.title,
            "items": [{"name": it.name, "definition": it.definition,
                       "key_points": it.key_points, "importance": it.importance}
                      for it in node.items],
        } for node in outline],
    }
    raw = llm.json_call(_load_prompt("render_note.txt"),
                        _clip_json(compact, _PROMPT_CHARS), default={})
    return raw if isinstance(raw, dict) else {}
'''

NEW = '''def _render_outputs(llm, course_name: str, outline: list[OutlineNode]) -> dict:
    """渲染笔记、重点清单与文本导图。

    分两档：
        整篇在预算内 → 一次调用（保持原行为）；
        超预算      → 按章节分批调用再合并。
    以前的写法是「整篇序列化后截断」，章节一多，后面的章节会被整段砍掉，
    学生看到的就是「笔记少了几章」，而且钱已经花了。分批既不丢章节，
    单次请求也被预算约束住。
    """
    chapters = [{
        "title": node.title,
        "items": [{"name": it.name, "definition": it.definition,
                   "key_points": it.key_points, "importance": it.importance}
                  for it in node.items],
    } for node in outline]
    compact = {"course_name": course_name, "chapters": chapters}
    full_text = json.dumps(compact, ensure_ascii=False)

    if len(full_text) <= _PROMPT_CHARS:
        raw = llm.json_call(_load_prompt("render_note.txt"), full_text, default={})
        return raw if isinstance(raw, dict) else {}

    # 按章节切批：每批序列化后不超过预算的 90%，留出 prompt 与模型输出的余量
    batches: list[list[dict]] = []
    current: list[dict] = []
    for chapter in chapters:
        candidate = json.dumps({"course_name": course_name, "chapters": current + [chapter]},
                               ensure_ascii=False)
        if current and len(candidate) > _PROMPT_CHARS * 0.9:
            batches.append(current)
            current = [chapter]
        else:
            current.append(chapter)
    if current:
        batches.append(current)

    logger.warning("渲染输入 %d 字符超过预算 %d，改为按章节分 %d 批调用",
                   len(full_text), _PROMPT_CHARS, len(batches))

    merged: dict = {}
    for index, batch in enumerate(batches, start=1):
        payload = json.dumps({"course_name": course_name, "chapters": batch,
                              "batch": f"{index}/{len(batches)}"}, ensure_ascii=False)
        try:
            part = llm.json_call(_load_prompt("render_note.txt"), payload, default={})
        except LLMError as exc:
            # 单批失败不拖垮整体：记警告，其他批次的章节仍然产出
            logger.warning("渲染第 %d/%d 批失败：%s", index, len(batches), exc)
            continue
        if not isinstance(part, dict):
            continue
        for key, value in part.items():
            if isinstance(value, list):
                merged.setdefault(key, [])
                if isinstance(merged[key], list):
                    merged[key].extend(value)
            elif value and not merged.get(key):
                merged[key] = value
    return merged
'''


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    if OLD not in text:
        print("[失败] 未找到 _render_outputs 原实现")
        return 1
    text = text.replace(OLD, NEW, 1)
    TARGET.write_text(text, encoding="utf-8")
    print("已改为按章节分批渲染")
    return 0


if __name__ == "__main__":
    sys.exit(main())
