"""B04（自测侧）：取卷补发 evidence_slide，前端可显示「第 N 张幻灯片」。

不新增字段：PPTX 的 slide_index 存在 note_items.evidence_json 里，
按知识点名回查即可，老数据也能立即生效。
"""

from __future__ import annotations

import sys
from pathlib import Path

T = Path(__file__).resolve().parents[1] / "app" / "services" / "quiz.py"

OLD = """    items: list[dict] = []
    for row in rows:
        item = {"""
NEW = """    # B04：幻灯片序号按知识点名回查 note_items.evidence_json。
    # PPTX 的出处是 slide_index，一律显示「第 N 页」会被当成 PDF 页码，学生找不到位置。
    slide_map = _slide_by_knowledge(conn, int(test["session_id"]))

    items: list[dict] = []
    for row in rows:
        item = {"""

FIELD = """            "evidence_page": row["evidence_page"],
        }"""
FIELD_NEW = """            "evidence_page": row["evidence_page"],
            "evidence_slide": slide_map.get(row["knowledge_name"] or ""),
        }"""

HELPER = '''def _slide_by_knowledge(conn: sqlite3.Connection, session_id: int) -> dict[str, int]:
    """知识点名 -> 幻灯片序号；仅 PPTX 材料有值，PDF 返回空表。"""
    out: dict[str, int] = {}
    try:
        rows = conn.execute(
            """SELECT ni.name, ni.evidence_json FROM note_items ni
                 JOIN notes n ON n.note_id = ni.note_id
                WHERE n.session_id = ?""", (int(session_id),)).fetchall()
    except sqlite3.Error:
        return out
    for row in rows:
        try:
            evidence = json.loads(row["evidence_json"] or "[]")
        except (json.JSONDecodeError, TypeError):
            continue
        for one in evidence if isinstance(evidence, list) else []:
            if not isinstance(one, dict) or one.get("slide_index") is None:
                continue
            try:
                out[str(row["name"] or "")] = int(one["slide_index"])
            except (TypeError, ValueError):
                break
            break
    return out


'''


def main() -> int:
    text = T.read_text(encoding="utf-8")
    ok = 0
    for old, new in ((OLD, NEW), (FIELD, FIELD_NEW)):
        if old in text:
            text = text.replace(old, new, 1)
            ok += 1
        else:
            print("  [未匹配]", old.splitlines()[0][:50])
    if "def _slide_by_knowledge" not in text and "def _own_test(" in text:
        text = text.replace("def _own_test(", HELPER + "def _own_test(", 1)
        ok += 1
    T.write_text(text, encoding="utf-8")
    print(f"应用 {ok}/3 处")
    return 0 if ok == 3 else 1


if __name__ == "__main__":
    sys.exit(main())
