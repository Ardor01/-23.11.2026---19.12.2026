"""Rebuild app.py from the numbered source chunks stored alongside this file."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent


def main() -> int:
    chunks = sorted(ROOT.glob("app_source_[0-9][0-9][0-9].txt"))
    expected = [f"app_source_{i:03d}.txt" for i in range(12)]
    actual = [p.name for p in chunks]
    if actual != expected:
        print("Не найдены все 12 частей app.py.", file=sys.stderr)
        print("Найдены: " + ", ".join(actual), file=sys.stderr)
        return 2

    source = "".join(p.read_text(encoding="utf-8") for p in chunks)
    try:
        compile(source, str(ROOT / "app.py"), "exec")
    except SyntaxError as exc:
        print(f"Ошибка при сборке app.py: строка {exc.lineno}: {exc.msg}", file=sys.stderr)
        return 3

    target = ROOT / "app.py"
    target.write_text(source, encoding="utf-8", newline="\n")
    print(f"app.py восстановлен ({len(source)} символов).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
