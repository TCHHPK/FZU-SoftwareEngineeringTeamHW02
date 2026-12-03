"""B04 前端：出处标签按材料类型显示「第 N 张幻灯片」或「第 N 页」。

改三个页面：
    SelfTestView  答题时与逐题对照的出处
    WrongBookView 错题详情出处
    ResultView    笔记出处角标（结果页用的是 evidence 数组里的 page_num/slide_index）
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend" / "src" / "views"

HELPER = '''
// B04：PPTX 的出处是幻灯片序号，统一显示「第 N 页」会被当成 PDF 页码，学生找不到位置
function locText(item) {
  if (!item) return '出处见原文'
  if (item.evidence_slide || item.slide_index) {
    return `第 ${item.evidence_slide || item.slide_index} 张幻灯片`
  }
  if (item.evidence_page || item.page_num) {
    return `第 ${item.evidence_page || item.page_num} 页`
  }
  return '出处见原文'
}
'''

PATCHES = {
    "SelfTestView.vue": [
        ("出处：第 {{ currentItem.evidence_page }} 页", "出处：{{ locText(currentItem) }}"),
    ],
    "WrongBookView.vue": [
        ("出处：第 {{ detail.evidence_page }} 页 · 查看原文",
         "出处：{{ locText(detail) }} · 查看原文"),
    ],
}


def add_helper(text: str) -> tuple[str, bool]:
    if "function locText(" in text:
        return text, True
    anchor = "<script setup>"
    if anchor in text:
        return text.replace(anchor, anchor + HELPER, 1), True
    return text, False


def main() -> int:
    ok, total = 0, 0
    for name, pairs in PATCHES.items():
        path = ROOT / name
        text = path.read_text(encoding="utf-8")
        text, added = add_helper(text)
        total += 1
        ok += 1 if added else 0
        for old, new in pairs:
            total += 1
            if old in text:
                text = text.replace(old, new, 1)
                ok += 1
            else:
                print(f"  [未匹配] {name}: {old[:40]}")
        path.write_text(text, encoding="utf-8")
    print(f"应用 {ok}/{total} 处")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
