"""收尾：更新 CHANGELOG 记录 B01–B04 与 token 优化，并打一个不含依赖的源码包。"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_DIR = ROOT / "1.3版本"
ZIP = VERSION_DIR / "course-note-agent-v1.3.0-src.zip"

CHANGELOG_ADD = """
### 修复（测试报告 B01–B04）
- B01 计划静默缺日：排不出任务的日期不再丢弃，改为保留并注明「材料知识点不足」，
  排期时逐级放宽 48 小时间隔与末期约束，计划级新增 `degraded_days`
- B02 计划无完成勾选：任务前增加勾选框，状态存 localStorage（键含 session 与日期）
- B03 自测出处缺失：取卷即下发 `evidence_chunk_key` / `evidence_page`，答题时抽屉可打开
- B04 PPTX 定位：取卷与错题详情补 `evidence_slide`，前端按「第 N 张幻灯片 / 第 N 页」自动切换

### 性能（token 消耗）
- 抽取阶段单块原文上限 `LLM_CHUNK_CHARS`（默认 1500 字），PPT 整页塞入导致成本翻倍的根因
- 渲染与自评整篇上限 `LLM_PROMPT_CHARS`（默认 12000 字）
- 渲染改为按章节分批调用后合并，超预算不再截断丢章节
- 实测（60 页 180 知识点）：抽取输入 −50%，渲染单次请求 −76%，章节零丢失
"""


def update_changelog() -> None:
    path = ROOT / "CHANGELOG.md"
    text = path.read_text(encoding="utf-8")
    if "B01" in text and "LLM_CHUNK_CHARS" in text:
        print("  CHANGELOG 已包含本轮记录，跳过")
        return
    anchor = "## [1.3.0] - 2026-11-30"
    if anchor in text:
        head, _, tail = text.partition(anchor)
        # 插到该版本段落的末尾（下一个 ## 之前）
        next_heading = tail.find("\n## [")
        body = tail if next_heading < 0 else tail[:next_heading]
        rest = "" if next_heading < 0 else tail[next_heading:]
        text = head + anchor + body.rstrip() + "\n" + CHANGELOG_ADD + rest
        path.write_text(text, encoding="utf-8")
        print("  CHANGELOG 已补 B01–B04 与 token 优化")
    else:
        print("  [未匹配] CHANGELOG 版本标题")


def build_zip() -> None:
    VERSION_DIR.mkdir(exist_ok=True)
    skip_dirs = {"node_modules", "__pycache__", ".venv", ".git", "dist",
                 ".pytest_cache", "_incoming_v13", "storage", "logs"}
    include = ["app", "frontend/src", "frontend/tests", "tests", "scripts", "docs",
               "requirements.txt", "conftest.py", "pytest.ini", "deploy.sh",
               "CHANGELOG.md", "VERSION", "readme.md"]
    count = 0
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for item in include:
            base = ROOT / item
            if not base.exists():
                continue
            if base.is_file():
                z.write(base, item)
                count += 1
                continue
            for p in base.rglob("*"):
                if not p.is_file():
                    continue
                rel = p.relative_to(ROOT)
                if any(part in skip_dirs for part in rel.parts):
                    continue
                if p.suffix in {".pyc", ".log"}:
                    continue
                z.write(p, rel.as_posix())
                count += 1
    print(f"  源码包 {ZIP.name}：{count} 个文件，{ZIP.stat().st_size / 1024 / 1024:.1f} MB")


def main() -> int:
    print("[1/2] CHANGELOG")
    update_changelog()
    print("[2/2] 源码包")
    build_zip()
    return 0


if __name__ == "__main__":
    sys.exit(main())
