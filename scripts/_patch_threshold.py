"""放宽文本预检阈值，并把"零知识点"的报错写清楚（含段数与字数）。"""

from pathlib import Path

P = Path(__file__).resolve().parents[1] / "app" / "agents" / "pipeline.py"

OLD_MSG = '    if not items:\n        raise ValueError("没有抽取到可核验的知识点，请检查课件文本或模型配置")'
NEW_MSG = '''    if not items:
        total = sum(len(str(c.get("text") or "")) for c in chunks)
        avg = total / max(1, len(chunks))
        raise ValueError(
            f"没有抽取到可核验的知识点（共 {len(chunks)} 段、{total} 字，平均每段 {avg:.0f} 字）。"
            "常见原因：①PDF 文字层损坏或扫描件，抽出的是乱码或极少文字，请上传可复制文字的 "
            "PPT/Word/PDF 原件，或配置 OCR 后重传；②材料本身没有可提取的知识点；"
            "③模型余额不足或密钥失效（执行轨迹里的分块失败原因会写明）"
        )'''


def main() -> int:
    t = P.read_text(encoding="utf-8")
    if "MIN_TOTAL_CHARS = 20" not in t:
        t = t.replace("MIN_TOTAL_CHARS = 50", "MIN_TOTAL_CHARS = 20", 1)
    if OLD_MSG in t:
        t = t.replace(OLD_MSG, NEW_MSG, 1)
    P.write_text(t, encoding="utf-8")
    print("已调整")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
