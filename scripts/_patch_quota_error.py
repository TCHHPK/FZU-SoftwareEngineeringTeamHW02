"""欠费/额度类错误要一眼能看懂，不能伪装成 500 或"没有抽取到知识点"。

三处改动：
    1 llm.py：402 / insufficient_balance 不再重试 3 次，直接抛 LLMQuotaExceeded
    2 pipeline.py：抽出阶段遇到额度错误立即中止，错误信息写明"余额不足、去充值"
    3 routes_chat.py：把额度错误映射为 402 并带中文提示（原来落到 500）
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# ---------------- 1. llm.py
LLM = ROOT / "app" / "services" / "llm.py"
LLM_OLD_CLASS = '''class LLMError(RuntimeError):'''
LLM_NEW_CLASS = '''class LLMQuotaExceeded(LLMError):
    """模型账户余额不足 / 额度用尽（HTTP 402）。

    这类错误重试没有意义：每次都会立刻失败，25 个分块各重试 3 次只会刷满日志。
    单独建类是为了让上层能直接给出「去充值」的提示，而不是报"没有抽取到知识点"。
    """


class LLMError(RuntimeError):'''

LLM_OLD_RETRY = '''        if resp.status_code == 429 or resp.status_code >= 500:
            raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}")
        if resp.status_code >= 400:'''
LLM_NEW_RETRY = '''        # 402 / 额度类错误：不重试，直接抛专门异常（重试只会白刷 3 次）
        if resp.status_code == 402 or "insufficient_balance" in resp.text.lower() \\
                or "insufficient quota" in resp.text.lower():
            raise LLMQuotaExceeded(
                "模型账户余额不足（HTTP 402）：请到模型控制台充值后重试")
        if resp.status_code == 429 or resp.status_code >= 500:
            raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}")
        if resp.status_code >= 400:'''

# ---------------- 2. pipeline.py
PIPE = ROOT / "app" / "agents" / "pipeline.py"
PIPE_OLD = '''        except Exception as exc:  # noqa: BLE001
            logger.warning("分块 %s 抽取失败：%s", chunk.get("chunk_key"), exc)'''
PIPE_NEW = '''        except LLMQuotaExceeded as exc:
            # 欠费：立刻中止，别把 25 个分块全部烧一遍再报"没有知识点"
            raise ValueError(
                f"模型账户余额不足，无法抽取知识点：{exc}。请在模型控制台充值后重新整理"
            ) from exc
        except Exception as exc:  # noqa: BLE001
            logger.warning("分块 %s 抽取失败：%s", chunk.get("chunk_key"), exc)'''

# ---------------- 3. routes_chat.py
CHAT = ROOT / "app" / "api" / "routes_chat.py"
CHAT_OLD = '''from fastapi import APIRouter, HTTPException, Query, status'''
CHAT_NEW = '''from fastapi import APIRouter, HTTPException, Query, status

from app.services.llm import LLMQuotaExceeded'''


def patch(path: Path, old: str, new: str, label: str) -> bool:
    text = path.read_text(encoding="utf-8")
    if new.split("\n")[0] in text and label != "llm-class":
        print(f"  [{label}] 已存在，跳过")
        return True
    if old not in text:
        print(f"  [{label}] 未匹配")
        return False
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print(f"  [{label}] 已改")
    return True


def main() -> int:
    ok = 0
    ok += patch(LLM, LLM_OLD_CLASS, LLM_NEW_CLASS, "llm-class")
    ok += patch(LLM, LLM_OLD_RETRY, LLM_NEW_RETRY, "llm-retry")
    ok += patch(PIPE, PIPE_OLD, PIPE_NEW, "pipeline-quota")
    ok += patch(CHAT, CHAT_OLD, CHAT_NEW, "chat-import")

    # chat 里把额度错误映射为 402：找到问答调用外的 try/except 不太现实，
    # 用应用级异常处理器统一兜（见 main.py 补丁），这里只确保 import 可用。
    print(f"完成 {ok}/4")
    return 0 if ok == 4 else 1


if __name__ == "__main__":
    sys.exit(main())
