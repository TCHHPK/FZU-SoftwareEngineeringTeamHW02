"""给章玲打包：契约 + 两份交接文档 + 最新源码快照 + 说明。

背景：她手上是 11.20 打的 v1.2.0 包，契约 11.23 才冻结，所以包里没有该文件。
"""

from __future__ import annotations

import zipfile
from pathlib import Path

WORK = Path(__file__).resolve().parents[1]          # _push_repo（等于 main 内容）
DESKTOP = WORK.parent
OUT = DESKTOP / "给章玲-契约与交接材料.zip"

CONTRACT = WORK / "docs" / "契约-v1.3.md"
DOCS = [
    DESKTOP / "交接文件-徐张睿-v1.3.docx",
    DESKTOP / "交接文件-徐张睿-v1.3.md",
    WORK.parent / "course-note-agent-merged" / "v1.3契约分工交接汇总.docx",
    WORK.parent / "course-note-agent-merged" / "v1.3契约分工交接汇总.md",
]
SOURCE_DIRS = ["app", "frontend/src", "tests", "scripts", "docs"]
SOURCE_FILES = ["requirements.txt", "CHANGELOG.md", "VERSION", "readme.md",
                "conftest.py", "pytest.ini"]
SKIP = {"node_modules", "__pycache__", ".venv", "dist", ".pytest_cache", "storage"}

NOTE = """# 给章玲：v1.3 契约与交接材料

## 一、为什么你手上的 v1.2.0 包里有不到这个文件

| 时间 | 发生了什么 |
| --- | --- |
| 11.20 | 打了 v1.2.0 发布包（那时契约还不存在） |
| 11.23 | 契约 `docs/契约-v1.3.md` 冻结（六个端点、两张表） |
| 11.24 | 地基与工具脚本合入 main（PR #4、PR #5） |

所以不是漏发，是版本先后顺序的问题。v1.2.0 包里**不应该**有 v1.3 的契约。

## 二、最新代码在哪

- 仓库 main 分支，最新提交 `99ea0cc`（merge: v1.3 集成工具并入主线）
- 拉取：`git clone https://github.com/TCHHPK/FZU-SoftwareEngineeringTeamHW02.git`
  或 `git pull`（已 clone 的话）

本包里的 `源码快照-99ea0cc/` 是同一份内容（不含 node_modules / storage / dist），
方便你离线搜字段名，不必装依赖。

## 三、本包内容

```
docs/契约-v1.3.md                 ← 你要的主文件（10412 字节，含路由顺序坑的补充）
交接文件-徐张睿-v1.3.docx / .md    ← 交接单五项、12.02/12.03 操作手册
v1.3契约分工交接汇总.docx / .md    ← 契约 + 分工 + 逐人交接（四篇）
源码快照-99ea0cc/                 ← app/、frontend/src、tests/、scripts/、docs/
```

## 四、校对时建议重点看的四处

1. **六个端点的字段名与错误码**：越权是否统一 404、状态冲突是否 409；
2. **`wrong_questions` 六个字段的默认值**（state='new'、stability=0、due_at 可空）；
3. **`session_traces` 九个字段**与「detail_json 不放模型原文」的约定；
4. **第 1.6 节对外口径**：测试条数 58 → 61（不是 95）、管线别写死「六段」、
   依赖变更是新增 fsrs==6.3.3。

## 五、两个已经踩过的坑（写进契约了，别当笔误改掉）

1. `GET /api/wrong-questions/due` 必须声明在 `/{wrong_id}` **之前**，
   否则 `due` 会被当成 wrong_id 解析，登录后直接 422。
2. `question_count` 现在是「用户要的题量（target）」，实际题数看 `actual_count`，
   少给时 `shortfall=true`——这不是笔误，是 A32 的修复口径。

## 六、还没实现的端点

契约里的六个端点**目前都是待交付状态**（沈文驰 11.28–11.30、陈瑀涵 11.29）。
`scripts/check_contract.py` 会把它们列成待办，这是预期结果，不是文档写错。

## 七、给我反馈的方式

直接在群里 @ 我，或者提 PR 到 `docs/契约-v1.3.md`（`docs/` 归你，我不动正文）。
需要我补字段说明或画表，说一声。
"""


def main() -> int:
    if not CONTRACT.exists():
        print(f"[失败] 缺少契约文件：{CONTRACT}")
        return 1

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(CONTRACT, "docs/契约-v1.3.md")
        for doc in DOCS:
            if doc.exists():
                z.write(doc, doc.name)
            else:
                print(f"  [跳过] 不存在：{doc.name}")

        count = 0
        for d in SOURCE_DIRS:
            base = WORK / d
            if not base.exists():
                continue
            for p in base.rglob("*"):
                if not p.is_file():
                    continue
                rel = p.relative_to(WORK)
                if any(part in SKIP for part in rel.parts) or p.suffix in {".pyc", ".log"}:
                    continue
                z.write(p, f"源码快照-99ea0cc/{rel.as_posix()}")
                count += 1
        for f in SOURCE_FILES:
            p = WORK / f
            if p.is_file():
                z.write(p, f"源码快照-99ea0cc/{f}")
                count += 1
        z.writestr("说明.md", NOTE)

    size = OUT.stat().st_size / 1024 / 1024
    print(f"[ok] {OUT}（{size:.1f} MB，源码 {count} 个文件 + 契约 + 3 份文档 + 说明）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
