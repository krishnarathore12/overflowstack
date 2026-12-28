from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

from refactor_rules import BRANCH

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
RESULTS = FRONTEND / "test-results"
TAKEN_AGAIN = {"again", "froze"}
PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>{title}</title>
<style>
  body {{ font: 16px/1.5 system-ui, sans-serif; margin: 2rem; color: #1a1a1a; background: #fff }}
  section {{ margin-top: 3rem }}
  .pair {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; align-items: start }}
  figure {{ margin: 0 }}
  img {{ max-width: 100%; border: 1px solid #ccc }}
</style>
<h1>{title}</h1>
<p>{summary}</p>
{pairs}
</html>
"""


def current_branch() -> str:
    done = subprocess.run(["git", "branch", "--show-current"], cwd=ROOT, capture_output=True, text=True, check=False)
    return done.stdout.strip()


def taken_pictures() -> dict[str, Path]:
    found = {}
    for path in sorted(RESULTS.glob("*/*.png")):
        if path.parent.name not in TAKEN_AGAIN and re.search(r"-(\d+|full)\.png$", path.name) and not path.name.startswith("test-failed"):
            found[f"{path.parent.name.removesuffix('-chromium')}--{path.name}"] = path
    return found


def figure(folder: Path, side: str, name: str) -> str:
    if not (folder / side / name).is_file():
        return f"<figure><figcaption>{side.capitalize()}</figcaption><p>There is no such picture.</p></figure>"
    return f'<figure><figcaption>{side.capitalize()}</figcaption><img src="{side}/{html.escape(name)}" alt="{side.capitalize()}: {html.escape(name)}"></figure>'


def title(name: str, feature: str) -> str:
    test, _, picture = name.removesuffix(".png").rpartition("--")
    kind, _, width = picture.rpartition("-")
    words = test.removeprefix(f"{feature}-").replace("-", " ")
    shown = "" if kind == "screen" else f", {kind}"
    return html.escape(f"{words[:1].upper()}{words[1:]}{shown}, {width} pixels wide")


def compare(folder: Path, feature: str) -> tuple[int, int, list[str]]:
    sides = [{path.name for path in (folder / side).glob("*.png")} for side in ("before", "after")]
    names = sorted(sides[0] | sides[1])
    unpaired = sorted(sides[0] ^ sides[1])
    same = {name for name in sides[0] & sides[1] if (folder / "before" / name).read_bytes() == (folder / "after" / name).read_bytes()}
    different = [name for name in names if name not in same]
    pairs = "\n".join(
        f'<section><h2>{title(name, feature)}</h2><div class="pair">{figure(folder, "before", name)}{figure(folder, "after", name)}</div></section>'
        for name in different
    )
    summary = f"{len(different)} of {len(names)} pictures differ. Only those are shown."
    (folder / "compare.html").write_text(PAGE.format(title=html.escape(f"{feature}: before and after"), summary=summary, pairs=pairs))
    return len(different), len(names), unpaired


def main() -> int:
    parser = argparse.ArgumentParser(description="Keep pictures of a feature from its browser test, before and after a refactor.")
    parser.add_argument("name")
    parser.add_argument("save", choices=["before", "after"])
    args = parser.parse_args()
    spec = FRONTEND / "e2e" / f"{args.name}.spec.ts"
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", args.name) or not spec.is_file():
        known = ", ".join(sorted(path.name.removesuffix(".spec.ts") for path in spec.parent.glob("*.spec.ts")))
        print(f"There is no browser test frontend/e2e/{args.name}.spec.ts. There are: {known}")
        return 2
    if args.save == "before" and current_branch().startswith(BRANCH):
        print(f"The pictures from before are taken before the refactor, not on a {BRANCH} branch.")
        return 2
    folder = ROOT / "design" / args.name
    if args.save == "after" and not list((folder / "before").glob("*.png")):
        print(f"There are no pictures from before in design/{args.name}/before, so there is nothing to compare with.")
        return 2
    tests = subprocess.run(["uv", "run", "--locked", "python", "../scripts/e2e.py", f"e2e/{spec.name}"], cwd=ROOT / "backend", check=False)
    if tests.returncode != 0:
        print("\nNo picture was saved, because the browser test failed.")
        return 1
    pictures = taken_pictures()
    if not pictures:
        print(f"\nThe test took no pictures. Call `await keepPicture(page)` from '../design-scan.ts' in frontend/e2e/{spec.name}, in each state and at both widths.")
        return 1
    target = folder / args.save
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for name, path in pictures.items():
        shutil.copyfile(path, target / name)
    print(f"\nSaved {len(pictures)} pictures in {target.relative_to(ROOT)}.")
    if args.save == "after":
        different, total, unpaired = compare(folder, args.name)
        print(f"{different} of {total} differ. Show the user design/{args.name}/compare.html.")
        for name in unpaired:
            print(f"  only on one side: {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
