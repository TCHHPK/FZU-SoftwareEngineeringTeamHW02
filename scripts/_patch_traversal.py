"""安全修复：SPA 回退存在路径穿越，可读取静态目录之外的任意文件。

原实现：
    candidate = static_dir / full_path
    if candidate.is_file(): return FileResponse(candidate)
`full_path` 里的 `..` 会让路径逃出 static 目录，实测 `/../../../../etc/passwd`
能读到真实内容；同理 `/../.env` 能读到仓库根目录的环境变量文件。

修复：
    1 含 `..` 段、以点开头的路径一律 404；
    2 解析后的绝对路径必须仍在 static 目录内（resolve + relative_to 校验）；
    3 其余未命中文件的前端路由继续回退 index.html（history 模式不受影响）。
"""

from __future__ import annotations

import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "app" / "main.py"

OLD = '''    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str) -> FileResponse:
        """前端路由（history 模式）回退到 index.html；API 路径不在此列。"""
        candidate = static_dir / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(index))'''

NEW = '''    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str) -> FileResponse:
        """前端路由（history 模式）回退到 index.html；API 路径不在此列。

        安全：必须挡住路径穿越。曾经这里直接 `static_dir / full_path`，
        请求 `/../../../../etc/passwd` 就能读到系统文件，`/../.env` 能读到密钥文件。
        现在：含 `..`、以点开头的路径直接 404；解析后的真实路径必须仍在静态目录内。
        """
        if full_path:
            parts = [p for p in full_path.replace("\\\\", "/").split("/") if p]
            if any(p == ".." for p in parts) or any(p.startswith(".") for p in parts):
                raise StarletteHTTPException(status_code=404)
            root = static_dir.resolve()
            candidate = (root / full_path).resolve()
            try:
                candidate.relative_to(root)
            except ValueError:
                raise StarletteHTTPException(status_code=404) from None
            if candidate.is_file():
                return FileResponse(str(candidate))
        return FileResponse(str(index))'''


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    if "StarletteHTTPException(status_code=404)" in text:
        print("  已修复，跳过")
        return 0
    if OLD not in text:
        print("  [未匹配] spa_fallback 原实现")
        return 1
    TARGET.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
    print("  已加固 spa_fallback")
    return 0


if __name__ == "__main__":
    sys.exit(main())
