"""修正 conn.py 的导入顺序：logger 必须在 import logging 之后定义。"""

from __future__ import annotations

from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "app" / "db" / "conn.py"

OLD = """from __future__ import annotations

logger = logging.getLogger(__name__)

import os
import logging
import sqlite3"""

NEW = """from __future__ import annotations

import logging
import os
import sqlite3

logger = logging.getLogger(__name__)"""


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    if OLD not in text:
        # 兼容行序不同的情况：先删掉错位的 logger 行，再补 import
        text = text.replace("logger = logging.getLogger(__name__)\n\n", "", 1)
        text = text.replace("from __future__ import annotations\n",
                            "from __future__ import annotations\n\nimport logging\n", 1)
        text = text.replace("from __future__ import annotations\n\nimport logging\n",
                            "from __future__ import annotations\n\nimport logging\n", 1)
        text = text.replace("\nimport os\nimport sqlite3\n",
                            "\nimport os\nimport sqlite3\n\nlogger = logging.getLogger(__name__)\n", 1)
        print("  已按容错路径修正")
    else:
        text = text.replace(OLD, NEW, 1)
        print("  已按标准路径修正")
    TARGET.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
