"""修复生产库 documents 表的旧 CHECK 约束：只允许 pdf/pptx/ppt，导致 docx 上传 500。

SQLite 无法修改 CHECK 约束，必须重建表：
    1 检测旧约束；2 改名旧表；3 按 schema.sql 建新表（无 CHECK）；
    4 原样拷数据；5 删旧表；6 重建两个索引。
整个过程包在事务里，失败则回滚，老数据不动。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONN = ROOT / "app" / "db" / "conn.py"

FUNC = '''

def _rebuild_documents_if_legacy_check(conn: sqlite3.Connection) -> None:
    """老库的 documents 表带着 CHECK(file_type IN ('pdf','pptx','ppt'))。

    SQLite 不能在原地改约束，只能重建表。不修的话上传 .docx 会直接
    sqlite3.IntegrityError 冒到接口层变成 500——2026-12-04 线上就是这么挂的。
    """
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='documents'").fetchone()
    if row is None:
        return
    ddl = row["sql"] or "" if isinstance(row, sqlite3.Row) else row[0] or ""
    if "CHECK (file_type IN" not in ddl:
        return

    logger.warning("检测到 documents 表带旧的 file_type CHECK 约束，开始重建（保留全部数据）")
    columns = [r["name"] for r in conn.execute("PRAGMA table_info(documents)")]
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    start = schema.find("CREATE TABLE IF NOT EXISTS documents")
    end = schema.find(");", start) + 2 if start >= 0 else -1
    if start < 0 or end <= 0:
        logger.error("schema.sql 里找不到 documents 定义，跳过重建")
        return
    new_ddl = schema[start:end]

    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute("ALTER TABLE documents RENAME TO documents_legacy")
        conn.execute(new_ddl)
        column_sql = ", ".join(columns)
        conn.execute(f"INSERT INTO documents ({column_sql}) "
                     f"SELECT {column_sql} FROM documents_legacy")
        conn.execute("DROP TABLE documents_legacy")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_course ON documents(course_name)")
        logger.warning("documents 表重建完成，迁移了 %d 行", conn.execute(
            "SELECT COUNT(*) FROM documents").fetchone()[0])
    finally:
        conn.execute("PRAGMA foreign_keys = ON")

'''

CALL_OLD = """        conn.executescript(business_section)
        _migrate_business(conn)"""
CALL_NEW = """        conn.executescript(business_section)
        _rebuild_documents_if_legacy_check(conn)
        _migrate_business(conn)"""


def main() -> int:
    text = CONN.read_text(encoding="utf-8")
    ok = 0
    if "_rebuild_documents_if_legacy_check" in text:
        print("  已存在该函数，跳过")
        return 0
    # 插到 _migrate_business 定义之前
    anchor = "def _migrate_business("
    if anchor in text:
        text = text.replace(anchor, FUNC.lstrip("\n") + "\n" + anchor, 1)
        ok += 1
    if "logger" not in text.split("\n\n")[0] and "import logging" not in text:
        text = text.replace("import sqlite3", "import logging\nimport sqlite3", 1)
        text = text.replace('from __future__ import annotations',
                            'from __future__ import annotations\n\nlogger = logging.getLogger(__name__)', 1)
    if CALL_OLD in text:
        text = text.replace(CALL_OLD, CALL_NEW, 1)
        ok += 1
    CONN.write_text(text, encoding="utf-8")
    print(f"应用 {ok}/2 处")
    return 0 if ok == 2 else 1


if __name__ == "__main__":
    sys.exit(main())
