from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "frontend" / "src"


def main() -> int:
    left = sorted(path for name in ("sample.ts", "sample.tsx") for path in SOURCE.rglob(name))
    for path in left:
        print(f"{path.relative_to(ROOT)} still feeds made-up data to a screen. Use api.ts in hooks.ts instead, then delete it.")
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
