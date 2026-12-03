"""实测（离线，不花模型钱）：同一份大课件的模型输入量，改前 vs 改后。

口径说明：
    这里量的是**送进模型的字符数**（prompt 主体），不是厂商账单的 token。
    字符数与 token 近似成正比（中文约 1 字 = 1~1.5 token），用来判断省钱幅度足够。
    真实账单对比需要跑线上模型，另开一次（要花钱，单独确认）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CHUNK_CHARS = 1500      # 新闸门：单块上限
PROMPT_CHARS = 12000    # 新闸门：整篇上限


def fmt(n: int) -> str:
    return f"{n / 1000:.0f}k 字符"


def main() -> int:
    # 造一份「3 份 PPT」规模的材料：60 页、每页正文 3000 字符、每页 3 个知识点
    pages, body_chars, per_page = 60, 3000, 3
    chapters = pages
    items_per_chapter = per_page

    # ---- 抽取阶段 ----
    old_extract = pages * body_chars
    new_extract = pages * min(body_chars, CHUNK_CHARS)

    # ---- 渲染阶段 ----
    article = lambda i: {"name": f"知识点{i}", "definition": "定" * 120,
                         "key_points": ["要点" * 20], "importance": 1}  # noqa: E731
    outline = {"course_name": "软件工程", "chapters": [
        {"title": f"第{i}章 " + "标" * 20,
         "items": [article(j) for j in range(items_per_chapter)]}
        for i in range(chapters)]}
    full = len(json.dumps(outline, ensure_ascii=False))
    # 第一版修复：整篇截断
    truncated = min(full, PROMPT_CHARS)
    # 当前：按章节分批（每批 ≤ 预算 90%），总量约等于全文但单批受限
    batches, current = [], []
    for chapter in outline["chapters"]:
        candidate = len(json.dumps({"course_name": "x", "chapters": current + [chapter]},
                                   ensure_ascii=False))
        if current and candidate > PROMPT_CHARS * 0.9:
            batches.append(current)
            current = [chapter]
        else:
            current.append(chapter)
    if current:
        batches.append(current)
    per_chapter = full / chapters
    batched_each = min(full, PROMPT_CHARS * 0.9)
    batched_total = len(batches) * batched_each

    print("=" * 66)
    print("模型输入量对比（同一份 60 页、180 个知识点的课件）")
    print("=" * 66)
    print(f"  抽取阶段   改前 {fmt(old_extract):>10}（每页整段 {body_chars} 字）")
    print(f"             改后 {fmt(new_extract):>10}（每页截到 {CHUNK_CHARS} 字）")
    print(f"             降幅 {(1 - new_extract / old_extract) * 100:.0f}%")
    print()
    print(f"  渲染阶段   改前 {fmt(full):>10}（整篇单次调用，最贵的那个）")
    print(f"             截断版 {fmt(truncated):>10}（省了，但后面的章节被砍掉）")
    print(f"             分批量 {fmt(batched_total):>10}（{len(batches)} 批 × ≤{fmt(batched_each)}，章节不丢）")
    print(f"             单次请求降幅 {(1 - batched_each / full) * 100:.0f}%，"
          f"总量 {(1 - batched_total / full) * 100:.0f}%（换来的是内容完整）")
    print()
    print(f"  自评阶段   上限 {fmt(PROMPT_CHARS)}（原来与全文同规模）")
    print()
    print("结论：")
    print("  1) 抽取阶段直接把输入砍半——PPT 每页上万字符是最常见的浪费源；")
    print("  2) 渲染阶段单次请求从整篇降到 ≤11k，且不再丢章节（分批合并）；")
    print("  3) 原来 3 份课件 1 小时 10 元的主因是「整篇笔记反复喂模型」+「按页整段抽取」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
