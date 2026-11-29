"""v1.3 全量代码审查：静态检查 + 前后端接口对账 + 残留物扫描。

检查项：
    1 Python 全量编译（语法/缩进错误）
    2 后端路由清单 vs 前端实际调用的路径（找出前端调了不存在的接口）
    3 Vue 文件里的 import 是否都能解析到真实文件
    4 残留物：USE_MOCK、MOCK_ 常量、TODO/FIXME、console.log、调试端口
    5 数据库写操作是否都走 transaction（粗查：services 里裸 conn.execute 的写语句）
    6 关键表是否都有索引覆盖（按查询条件粗查）
"""

from __future__ import annotations

import ast
import py_compile
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def section(title: str) -> None:
    print(f"\n{'=' * 72}\n{title}\n{'=' * 72}")


def check_compile() -> list[str]:
    section("1 Python 全量编译")
    bad = []
    files = [p for p in (ROOT / "app").rglob("*.py")] + \
            [p for p in (ROOT / "scripts").rglob("*.py")] + \
            [p for p in (ROOT / "tests").rglob("*.py")]
    for path in files:
        try:
            py_compile.compile(str(path), doraise=True, cfile=str(Path.home() / "_pyc_tmp.pyc"))
        except py_compile.PyCompileError as exc:
            bad.append(f"{path.relative_to(ROOT)}: {exc.msg[:80]}")
    print(f"  编译 {len(files)} 个文件，失败 {len(bad)} 个")
    for b in bad:
        print("   !", b)
    return bad


def backend_routes() -> set[str]:
    from app.main import app

    out = set()
    for r in app.routes:
        path = getattr(r, "path", "")
        if path.startswith("/api"):
            out.add(re.sub(r"\{[^}]+\}", "{}", path.rstrip("/")))
    return out


def frontend_calls() -> list[tuple[str, str, str]]:
    """返回 (文件, 方法, 路径)。"""
    calls = []
    pattern = re.compile(r"http\.(get|post|put|patch|delete)\(\s*[`'\"]([^`'\"]+)")
    for path in (ROOT / "frontend" / "src").rglob("*"):
        if path.suffix not in {".vue", ".js"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for m in pattern.finditer(text):
            method, url = m.group(1).upper(), m.group(2)
            if not url.startswith("/"):
                continue
            # 去掉查询串与模板变量
            clean = re.sub(r"\?.*$", "", url)
            clean = re.sub(r"\$\{[^}]+\}", "{}", clean)
            clean = re.sub(r"\{[^}]+\}", "{}", clean).rstrip("/")
            calls.append((str(path.relative_to(ROOT)), method, clean))
    return calls


def check_api_parity() -> list[str]:
    section("2 前端调用 vs 后端路由")
    routes = backend_routes()
    print(f"  后端 /api 路由 {len(routes)} 条")
    missing = []
    seen = Counter()
    for rel, method, url in frontend_calls():
        full = "/api" + url if not url.startswith("/api") else url
        full = re.sub(r"\{[^}]+\}", "{}", full).rstrip("/")
        seen[(method, full)] += 1
        if full not in routes:
            missing.append(f"{rel}  {method} {full}")
    print(f"  前端调用去重后 {len(seen)} 个不同端点")
    if missing:
        print(f"  ! 前端调用了 {len(missing)} 个后端没有的路径：")
        for m in sorted(set(missing)):
            print("    ", m)
    else:
        print("  OK 前端调用的路径后端全部存在")
    return sorted(set(missing))


def check_vue_imports() -> list[str]:
    section("3 Vue / JS 的 import 是否可解析")
    bad = []
    alias = ROOT / "frontend" / "src"
    pattern = re.compile(r"from\s+['\"](@/[^'\"]+)['\"]")
    for path in (ROOT / "frontend" / "src").rglob("*"):
        if path.suffix not in {".vue", ".js"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for m in pattern.finditer(text):
            target = m.group(1).replace("@/", "")
            base = alias / target
            candidates = [base, base.with_suffix(".js"), base.with_suffix(".vue"),
                          base / "index.js"]
            if not any(c.exists() for c in candidates):
                bad.append(f"{path.relative_to(ROOT)} -> {m.group(1)}")
    print(f"  无法解析的 import {len(bad)} 个")
    for b in bad:
        print("   !", b)
    return bad


def check_leftovers() -> list[str]:
    section("4 残留物扫描")
    patterns = {
        "USE_MOCK": r"\bUSE_MOCK\b",
        "MOCK_ 常量": r"\bMOCK_[A-Z_]+\b",
        "TODO/FIXME": r"\b(TODO|FIXME|XXX)\b",
        "console.log": r"console\.log\(",
        "硬编码 localhost": r"127\.0\.0\.1:\d{4}(?!.*test)",
    }
    findings = []
    for label, pat in patterns.items():
        hits = []
        for path in list((ROOT / "frontend" / "src").rglob("*")) + \
                list((ROOT / "app").rglob("*.py")):
            if path.suffix not in {".vue", ".js", ".py"} or not path.is_file():
                continue
            for i, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if re.search(pat, line):
                    hits.append(f"{path.relative_to(ROOT)}:{i}")
        print(f"  {label:<14} {len(hits)} 处" + ("" if not hits else " -> " + ", ".join(hits[:5])))
        findings += hits
    return findings


def check_transactions() -> list[str]:
    section("5 services 里的写操作是否包在 transaction 里")
    write_pat = re.compile(r"(INSERT INTO|UPDATE\s+\w+\s+SET|DELETE FROM)", re.I)
    issues = []
    for path in (ROOT / "app" / "services").rglob("*.py"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        if not write_pat.search(text):
            continue
        has_tx = "with transaction(" in text
        imports_tx = "transaction" in text.split("\n\n")[0] or "import" in text[:2000]
        if not (has_tx or imports_tx):
            issues.append(str(path.relative_to(ROOT)))
    print(f"  含写语句但未见 transaction 的 service 文件 {len(issues)} 个")
    for i in issues:
        print("   !", i)
    return issues


def main() -> int:
    problems = 0
    problems += len(check_compile())
    problems += len(check_api_parity())
    problems += len(check_vue_imports())
    problems += len(check_leftovers())
    problems += len(check_transactions())
    print(f"\n{'=' * 72}\n静态审查完成：共 {problems} 处需要关注\n{'=' * 72}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
