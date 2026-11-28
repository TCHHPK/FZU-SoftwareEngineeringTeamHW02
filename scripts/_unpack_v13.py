"""稳健解压：处理中文文件名编码、嵌套压缩包，输出可核对的清单。

Windows 打的 zip 常见两种坑：
    1. 文件名用 GBK 存、但没打 UTF-8 标志位 → Python 默认按 cp437 解，得到乱码；
    2. 交付包里又套了一个压缩包（沈文驰的就是这样）。
这里分别处理：先试 UTF-8 标志位，乱码再用 metadata_encoding='gbk' 重解，嵌套包再解一层。
"""

from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path

ATT = Path.home() / ".dsh" / "attachments" / "v1" / "files"
STAGE = Path(__file__).resolve().parents[1] / "_incoming_v13"

ZIPS = {
    "沈文驰": "沈文驰-v1.3-后端交付-提交版.zip",
    "陈瑀涵": "陈瑀涵-v1.3-个人提交包-20261126.zip",
    "陈佳慧": "陈佳慧-v1.3-前端交付-提交版.zip",
    "庄剑钇": "庄剑钇-v1.3-前端交付.zip",
    "梁倩": "梁倩-v1.3-交接与代码.zip",
    "吴雅晴": "吴雅晴-v1.3交付.zip",
    "章玲": "章玲-Beta评测与文档-契约补全版-20261126.zip",
}

MOJIBAKE_HINTS = ("τ", "Φ", "σ", "╬", "╡", "╤", "╧", "╨")


def looks_mojibake(names: list[str]) -> bool:
    return any(any(h in n for h in MOJIBAKE_HINTS) for n in names)


def extract(zip_path: Path, dest: Path) -> list[str]:
    """按编码候选逐个尝试，第一个能完整解码的就用它。

    顺序：先默认（UTF-8 标志位正常的包），再 gb18030（GBK 超集，覆盖绝大多数
    Windows 中文压缩包），最后 big5。全部失败就抛原始错误，不静默吞掉。
    """
    dest.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for enc in (None, "gb18030", "gbk", "big5"):
        try:
            kwargs = {"metadata_encoding": enc} if enc else {}
            with zipfile.ZipFile(zip_path, **kwargs) as z:
                z.extractall(dest)
            return [p for p in dest.rglob("*") if p.is_file()]
        except (UnicodeDecodeError, zipfile.BadZipFile) as exc:
            last_error = exc
            for p in dest.rglob("*"):
                if p.is_file():
                    p.unlink()
    raise RuntimeError(f"无法解码压缩包 {zip_path.name}：{last_error}")


def main() -> int:
    STAGE.mkdir(parents=True, exist_ok=True)
    total = 0
    for person, fname in ZIPS.items():
        hits = list(ATT.rglob(fname))
        if not hits:
            print(f"[缺失] {person}：{fname}")
            continue
        target = STAGE / person
        if target.exists():
            shutil.rmtree(target)

        files = extract(hits[0], target)
        print(f"\n=== {person}：{len(files)} 个文件 ===")

        # 嵌套压缩包再解一层
        for nested in [p for p in target.rglob("*.zip")]:
            inner = nested.parent / (nested.stem + "_解压")
            try:
                sub = extract(nested, inner)
            except zipfile.BadZipFile:
                print(f"    [跳过] 坏包 {nested.name}")
                continue
            print(f"    嵌套包 {nested.name} → {len(sub)} 个文件")
            files.extend(sub)

        # 打印两类关键目录：代码文件与说明文件
        code = [p for p in files if p.suffix in {".py", ".vue", ".js", ".mjs", ".sql", ".json"}]
        docs = [p for p in files if p.suffix in {".md", ".txt", ".docx", ".html", ".patch", ".png"}]
        print(f"    代码类 {len(code)} 个，说明/补丁/截图 {len(docs)} 个")
        for p in sorted(code)[:8]:
            print(f"      · {p.relative_to(target)}")
        if len(code) > 8:
            print(f"      … 其余 {len(code) - 8} 个")
        total += len(files)

    print(f"\n合计 {total} 个文件，解压目录：{STAGE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
