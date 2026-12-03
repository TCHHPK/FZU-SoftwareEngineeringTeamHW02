"""给模型调用加输入预算：单块截断 + 渲染/自评整篇截断，避免大课件烧 token。"""

from __future__ import annotations

import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "app" / "agents" / "pipeline.py"

HELPERS = '''
# ---------------------------------------------------------------------------
# 模型输入预算（v1.3.1）
#   3 份 PPT 课件整理了 1 小时、花掉约 10 元还没成功，主要原因是：
#     · 抽取阶段把每块原文整段塞进请求；
#     · 渲染与自评阶段把「整篇笔记」再喂一遍模型，笔记越长越贵，且重复计费。
#   这里给三个闸门，默认值保守但够用，可用环境变量按需放大。
# ---------------------------------------------------------------------------
_CHUNK_CHARS = int(os.getenv("LLM_CHUNK_CHARS", "1500"))      # 单块原文上限
_PROMPT_CHARS = int(os.getenv("LLM_PROMPT_CHARS", "12000"))    # 渲染/自评整篇上限


def _clip(text: object, limit: int) -> str:
    """按字符上限截断，并在末尾留标记，便于事后核对是否被裁过。"""
    s = str(text or "")
    if len(s) <= limit:
        return s
    return s[:limit] + "…（超长已截断）"


def _clip_json(payload: object, limit: int) -> str:
    """序列化后仍在预算内就直接用；超了就按 JSON 文本截断。"""
    text = json.dumps(payload, ensure_ascii=False)
    if len(text) <= limit:
        return text
    logger.warning("模型输入超过预算 %d 字符（实际 %d），已截断", limit, len(text))
    return text[:limit]


'''

PATCHES = [
    # 1 注入 helper（放在 _load_prompt 之前）
    ("def _load_prompt(", HELPERS.lstrip("\n") + "def _load_prompt("),
    # 2 抽取阶段：单块原文截断
    ('            "text": text,',
     '            # 单块原文截断：PPT 一页上万字符的情况很常见，整段送会直接翻倍成本\n'
     '            "text": _clip(text, _CHUNK_CHARS),'),
    # 3 渲染阶段：整篇预算
    ('    raw = llm.json_call(_load_prompt("render_note.txt"),\n'
     '                        json.dumps(compact, ensure_ascii=False), default={})',
     '    raw = llm.json_call(_load_prompt("render_note.txt"),\n'
     '                        _clip_json(compact, _PROMPT_CHARS), default={})'),
    # 4 自评阶段：整篇预算
    ('        raw = llm.json_call(_load_prompt("self_eval.txt"),\n'
     '                            json.dumps(payload, ensure_ascii=False), default={})',
     '        raw = llm.json_call(_load_prompt("self_eval.txt"),\n'
     '                            _clip_json(payload, _PROMPT_CHARS), default={})'),
]


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    ok = 0
    for old, new in PATCHES:
        if old in text:
            text = text.replace(old, new, 1)
            ok += 1
        else:
            print("  [未匹配]", old.splitlines()[0][:60])
    TARGET.write_text(text, encoding="utf-8")
    # 确认 os 已导入
    if "\nimport os" not in text[:3000]:
        print("  [需补] os 未导入")
    print(f"应用 {ok}/{len(PATCHES)} 处")
    return 0 if ok == len(PATCHES) else 1


if __name__ == "__main__":
    sys.exit(main())
