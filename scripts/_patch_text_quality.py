"""文本质量预检：乱码/过少的 PDF 文字层，不要烧 25 次模型调用才报错。

真实案例：22.pdf 由幻灯片导出，字体缺少 ToUnicode 映射，抽出的是
`!"#$什么会出问题?` 这类乱码，每页仅 11–43 字。模型返回 0 条知识点是
正确反应，但系统：
    1 把 25 个分块全部调用一遍（白花钱）；
    2 最后报「没有抽取到可核验的知识点，请检查课件文本或模型配置」，指向模糊。

改为在管线入口先检查文本质量，直接给出可执行的建议。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "app" / "agents" / "pipeline.py"

CHECK = '''

# 文本质量预检：低于下列阈值时直接失败，避免白烧模型调用
MIN_TOTAL_CHARS = 50          # 全文少于此字符数，基本不可能出笔记
MIN_CHARS_PER_PAGE = 25       # 平均每页少于此字符数，通常是扫描件或坏文字层
MAX_GARBAGE_RATIO = 0.35      # 非文字符号占比过高 = 字体映射损坏


def _text_quality_problem(chunks: list[dict]) -> str | None:
    """返回问题描述；文本质量可接受时返回 None。"""
    total = sum(len(str(c.get("text") or "")) for c in chunks)
    if not chunks:
        return "没有解析出任何文本"
    if total < MIN_TOTAL_CHARS:
        return (f"可提取文本过少（全文仅 {total} 字）")

    per_page = total / max(1, len(chunks))
    if per_page < MIN_CHARS_PER_PAGE:
        return (f"平均每页仅 {per_page:.0f} 字，疑似扫描件或 PDF 文字层缺失")

    sample = "".join(str(c.get("text") or "") for c in chunks)[:4000]
    letters = len(re.findall(r"[\\u4e00-\\u9fffA-Za-z0-9]", sample))
    if sample and letters / len(sample) < (1 - MAX_GARBAGE_RATIO):
        return "抽取文本中乱码/符号占比过高（字体映射损坏）"
    return None

'''

CALL_OLD = '''    if not llm_available():
        raise PipelineNotConfigured("未配置模型密钥，无法运行真实 Agent 管线")'''
CALL_NEW = '''    if not llm_available():
        raise PipelineNotConfigured("未配置模型密钥，无法运行真实 Agent 管线")

    # 先看文本质量：坏文字层的 PDF 花 25 次调用也抽不出东西，直接说清楚
    problem = _text_quality_problem(chunks)
    if problem:
        raise ValueError(
            f"{problem}。建议：①上传可复制文字的 PPT/Word/PDF 原件；"
            f"②若只有扫描件，在 .env 配置 OCR_ACCESS_KEY / OCR_ACCESS_SECRET 后重新上传；"
            f"③确认课件不是图片截图"
        )'''
INDEX_OLD = '''def run_note_pipeline('''
INDEX_NEW = CHECK.lstrip("\n") + "\ndef run_note_pipeline("


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    ok = 0
    if "_text_quality_problem" in text:
        print("  已存在，跳过")
        return 0
    if INDEX_OLD in text:
        text = text.replace(INDEX_OLD, INDEX_NEW, 1)
        ok += 1
    else:
        print("  [未匹配] run_note_pipeline")
    if CALL_OLD in text:
        text = text.replace(CALL_OLD, CALL_NEW, 1)
        ok += 1
    else:
        print("  [未匹配] 入口检查位置")
    TARGET.write_text(text, encoding="utf-8")
    print(f"应用 {ok}/2 处")
    return 0 if ok == 2 else 1


if __name__ == "__main__":
    sys.exit(main())
