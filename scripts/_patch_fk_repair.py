"""修复 documents 重建留下的悬空外键（documents_legacy）。

背景：重建 documents 时用了 ALTER TABLE RENAME，SQLite 会把其他表里
`REFERENCES documents(...)` 一起改写成 `REFERENCES documents_legacy(...)`。
旧表删掉后，这些子表就指向了不存在的表 → 任何写入都报
`no such table: main.documents_legacy`（线上上传 500 的直接原因）。

修法：找出所有 DDL 里含 documents_legacy 的表，逐个重建成指向 documents：
    建新表（DDL 替换表名/引用）→ 拷数据 → 删旧表 → 改名 → 重建索引
全程 foreign_keys=OFF，失败回滚。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONN = ROOT / "app" / "db" / "conn.py"

FUNC = '''

def _repair_dangling_documents_fk(conn: sqlite3.Connection) -> None:
    """把指向 documents_legacy 的子表重建为指向 documents（幂等）。"""
    rows = conn.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='table' AND sql LIKE '%documents_legacy%'"
    ).fetchall()
    if not rows:
        return
    logger.warning("发现 %d 张表仍引用 documents_legacy，开始修复", len(rows))
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        for row in rows:
            table = row["name"] if isinstance(row, sqlite3.Row) else row[0]
            ddl = row["sql"] if isinstance(row, sqlite3.Row) else row[1]
            if table in {"documents", "documents_legacy"}:
                continue
            new_ddl = ddl.replace(f"CREATE TABLE {table}", f"CREATE TABLE {table}_fix", 1)
            new_ddl = new_ddl.replace(f"CREATE TABLE IF NOT EXISTS {table}",
                                      f"CREATE TABLE {table}_fix", 1)
            new_ddl = new_ddl.replace("documents_legacy", "documents")
            columns = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
            index_rows = conn.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name=? "
                "AND sql IS NOT NULL", (table,)).fetchall()
            conn.execute(new_ddl)
            column_sql = ", ".join(columns)
            conn.execute(f"INSERT INTO {table}_fix ({column_sql}) "
                         f"SELECT {column_sql} FROM {table}")
            conn.execute(f"DROP TABLE {table}")
            conn.execute(f"ALTER TABLE {table}_fix RENAME TO {table}")
            for idx in index_rows:
                idx_sql = idx["sql"] if isinstance(idx, sqlite3.Row) else idx[1]
                conn.execute(idx_sql.replace("documents_legacy", "documents"))
            logger.warning("  已修复表 %s（%d 行）", table, conn.execute(
                f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        # 兜底：残留的旧表若还存在就删掉
        conn.execute("DROP TABLE IF EXISTS documents_legacy")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")

'''

CALL_OLD = """        _rebuild_documents_if_legacy_check(conn)"""
CALL_NEW = """        _rebuild_documents_if_legacy_check(conn)
        _repair_dangling_documents_fk(conn)"""


def main() -> int:
    text = CONN.read_text(encoding="utf-8")
    ok = 0
    if "_repair_dangling_documents_fk" in text:
        print("  已存在，跳过")
        return 0
    anchor = "def _migrate_business("
    if anchor in text:
        text = text.replace(anchor, FUNC.lstrip("\n") + "\n" + anchor, 1)
        ok += 1
    if CALL_OLD in text:
        text = text.replace(CALL_OLD, CALL_NEW, 1)
        ok += 1
    CONN.write_text(text, encoding="utf-8")
    print(f"应用 {ok}/2 处")
    return 0 if ok == 2 else 1


if __name__ == "__main__":
    sys.exit(main())
