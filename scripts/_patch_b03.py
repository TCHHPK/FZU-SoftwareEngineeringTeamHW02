"""修 B03：未判分的取卷也要带出处，否则答题时点页码抽屉打不开（提示缺少证据编号）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUIZ = ROOT / "app" / "services" / "quiz.py"
TEST = ROOT / "tests" / "test_self_test.py"

OLD = '''            "options": json.loads(row["options_json"] or "[]"),
            "knowledge_name": row["knowledge_name"],
        }'''
NEW = '''            "options": json.loads(row["options_json"] or "[]"),
            "knowledge_name": row["knowledge_name"],
            # B03：出处要随题一起下发——答题时学生点页码就想看原文，
            # 过去只在 graded 分支里给，导致抽屉提示「缺少证据编号」。
            # 出处不是答案，提前给不会泄题。
            "evidence_chunk_key": row["evidence_chunk_key"] or "",
            "evidence_page": row["evidence_page"],
        }'''

GRADED = '''                "is_correct": bool(row["is_correct"]),
                "evidence_page": row["evidence_page"],
            })'''
GRADED_NEW = '''                "is_correct": bool(row["is_correct"]),
            })'''

TEST_ADD = '''

def test_ready_paper_exposes_evidence(tmp_path) -> None:
    """B03：未判分的卷子也要带出处，否则答题时抽屉打不开。"""
    pdf = _make_pdf(tmp_path / "quiz_evidence.pdf")
    with TestClient(app) as client:
        _register(client, "quiz_evidence")
        session_id = _prepare_session(client, pdf)
        test_id = client.post("/api/self-tests",
                              json={"session_id": session_id, "question_count": 2}
                              ).json()["data"]["test_id"]
        paper = client.get(f"/api/self-tests/{test_id}").json()["data"]
        assert paper["status"] == "ready"
        items = paper["items"]
        assert items, "应至少出一道题"
        for item in items:
            assert "evidence_chunk_key" in item, "取卷必须带出处编号"
            assert "evidence_page" in item, "取卷必须带出处页码"
        assert any(i["evidence_chunk_key"] for i in items), "至少一题应有真实出处编号"
        # 仍然不下发答案
        assert all("answer" not in i and "correct_answer" not in i for i in items)
'''


def main() -> int:
    text = QUIZ.read_text(encoding="utf-8")
    ok = 0
    if OLD in text:
        text = text.replace(OLD, NEW, 1)
        ok += 1
    else:
        print("  [未匹配] 基础 item")
    if GRADED in text:
        text = text.replace(GRADED, GRADED_NEW, 1)
        ok += 1
    else:
        print("  [未匹配] graded 分支")
    QUIZ.write_text(text, encoding="utf-8")

    t = TEST.read_text(encoding="utf-8")
    if "def test_ready_paper_exposes_evidence" not in t:
        anchor = '\n\nif __name__ == "__main__":'
        t = t.replace(anchor, TEST_ADD + anchor, 1)
        TEST.write_text(t, encoding="utf-8")
        print("  已加回归用例")
    print(f"应用 {ok}/2 处")
    return 0 if ok == 2 else 1


if __name__ == "__main__":
    sys.exit(main())
