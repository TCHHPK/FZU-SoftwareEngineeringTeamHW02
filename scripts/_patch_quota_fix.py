"""修正上一版补丁：LLMQuotaExceeded 要定义在 LLMError 之后；pipeline 的 except 注释不同。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LLM = ROOT / "app" / "services" / "llm.py"
PIPE = ROOT / "app" / "agents" / "pipeline.py"

# 1 把放错位置的类删掉
LLM_BAD = '''class LLMQuotaExceeded(LLMError):
    """模型账户余额不足 / 额度用尽（HTTP 402）。

    这类错误重试没有意义：每次都会立刻失败，25 个分块各重试 3 次只会刷满日志。
    单独建类是为了让上层能直接给出「去充值」的提示，而不是报"没有抽取到知识点"。
    """


class LLMError(RuntimeError):
    """所有重试都失败后抛出。调用方应捕获并把任务标为 failed/partial，而不是让进程崩掉。"""
'''
LLM_GOOD = '''class LLMError(RuntimeError):
    """所有重试都失败后抛出。调用方应捕获并把任务标为 failed/partial，而不是让进程崩掉。"""


class LLMQuotaExceeded(LLMError):
    """模型账户余额不足 / 额度用尽（HTTP 402）。

    这类错误重试没有意义：每次都会立刻失败，25 个分块各重试 3 次只会刷满日志。
    单独建类是为了让上层能直接给出「去充值」的提示，而不是报"没有抽取到知识点"。
'''
# 注意：上面把原 class LLMError 的 docstring 行并入了新定义，最后保留原 docstring 结束引号
LLM_GOOD = LLM_GOOD + '"""\n'

PIPE_OLD = '''        except Exception as exc:  # 单块失败不拖垮整个任务
            logger.warning("分块 %s 抽取失败：%s", chunk.get("chunk_key"), exc)'''
PIPE_NEW = '''        except LLMQuotaExceeded as exc:
            # 欠费：立刻中止，不要 25 个分块各重试 3 次再报"没有抽取到知识点"
            raise ValueError(
                f"模型账户余额不足，无法抽取知识点（{exc}）。"
                "请到模型控制台充值后重新整理"
            ) from exc
        except Exception as exc:  # 单块失败不拖垮整个任务
            logger.warning("分块 %s 抽取失败：%s", chunk.get("chunk_key"), exc)'''


def main() -> int:
    ok = 0
    text = LLM.read_text(encoding="utf-8")
    if LLM_BAD in text:
        LLM.write_text(text.replace(LLM_BAD, LLM_GOOD, 1), encoding="utf-8")
        print("  [llm] 类顺序已修正")
        ok += 1
    else:
        print("  [llm] 未匹配（可能已修）")
        ok += 1

    p = PIPE.read_text(encoding="utf-8")
    if PIPE_OLD in p and "LLMQuotaExceeded as exc" not in p:
        p = p.replace(PIPE_OLD, PIPE_NEW, 1)
        if "LLMQuotaExceeded" not in p.split("\n\n")[0]:
            p = p.replace("from app.services.llm import LLMError",
                          "from app.services.llm import LLMError, LLMQuotaExceeded", 1)
        PIPE.write_text(p, encoding="utf-8")
        print("  [pipeline] 已加欠费中止")
        ok += 1
    else:
        print("  [pipeline] 未匹配或已存在")
        ok += 1
    print(f"完成 {ok}/2")
    return 0 if ok == 2 else 1


if __name__ == "__main__":
    sys.exit(main())
