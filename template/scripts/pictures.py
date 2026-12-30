from __future__ import annotations

import argparse
import html
import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

from refactor_rules import BRANCH

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
FEATURES = FRONTEND / "src" / "features"
SPECS = FRONTEND / "e2e"
RESULTS = FRONTEND / "test-results"
TAKEN = RESULTS / "pages"
DRAFTS = RESULTS / "screens"
DESIGN = ROOT / "design"
LOOKS_BAR = FRONTEND / ".looks" / "bar"
PLAYWRIGHT = FRONTEND / "node_modules" / "@playwright" / "test" / "package.json"
TAKEN_AGAIN = {"again", "froze"}
LOOKS_RIGHT = "looks right"
STATES = 3
PHONE, DESKTOP = 480, 1000
APPROVED, NOW = "approved", "now"
MADE_WITH = "made-with.txt"
OLDER = re.compile(r"(data|empty|error)-(desktop|phone)\.png")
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


class Refusal(Exception):
    pass


def current_branch() -> str:
    done = subprocess.run(["git", "branch", "--show-current"], cwd=ROOT, capture_output=True, text=True, check=False)
    return done.stdout.strip()


def taken_pictures() -> dict[str, Path]:
    found = {}
    for path in sorted(TAKEN.glob("*/*.png")):
        if path.parent.name not in TAKEN_AGAIN and re.search(r"-(\d+|full)\.png$", path.name) and not path.name.startswith("test-failed"):
            found[f"{path.parent.name.removesuffix('-chromium')}--{path.name}"] = path
    return found


def width_of(name: str) -> int:
    width = re.search(r"-(\d+)\.png$", name)
    return int(width[1]) if width else 0


def figure(folder: Path, side: str, name: str) -> str:
    if not (folder / side / name).is_file():
        return f"<figure><figcaption>{side.capitalize()}</figcaption><p>There is no such picture.</p></figure>"
    return f'<figure><figcaption>{side.capitalize()}</figcaption><img src="{side}/{html.escape(name)}" alt="{side.capitalize()}: {html.escape(name)}"></figure>'


def title(name: str, feature: str) -> str:
    test, _, picture = name.removesuffix(".png").rpartition("--")
    kind, _, width = picture.rpartition("-")
    words = test.removeprefix(f"{feature.replace('_', '-')}-").replace("-", " ")
    shown = "" if kind == "screen" else f", {kind}"
    return html.escape(f"{words[:1].upper()}{words[1:]}{shown}, {width} pixels wide")


def look_the_same(pairs: list[tuple[Path, Path]]) -> list[bool]:
    unsure = [pair for pair in pairs if pair[0].read_bytes() != pair[1].read_bytes()]
    if not unsure:
        return [True] * len(pairs)
    paths = [str(path) for pair in unsure for path in pair]
    done = subprocess.run(["node", "same-picture.ts", *paths], cwd=FRONTEND, capture_output=True, text=True, check=False)
    seen = dict(zip(unsure, json.loads(done.stdout), strict=True)) if done.returncode == 0 else {}
    return [seen.get(pair, pair not in unsure) for pair in pairs]


def compare(folder: Path, feature: str, old: str, new: str) -> tuple[int, int, list[str]]:
    sides = [{path.name for path in (folder / side).glob("*.png")} for side in (old, new)]
    names = sorted(sides[0] | sides[1])
    unpaired = sorted(sides[0] ^ sides[1])
    both = sorted(sides[0] & sides[1])
    alike = look_the_same([(folder / old / name, folder / new / name) for name in both])
    same = {name for name, is_same in zip(both, alike, strict=True) if is_same}
    different = [name for name in names if name not in same]
    pairs = "\n".join(
        f'<section><h2>{title(name, feature)}</h2><div class="pair">{figure(folder, old, name)}{figure(folder, new, name)}</div></section>'
        for name in different
    )
    summary = f"{len(different)} of {len(names)} pictures differ. Only those are shown."
    (folder / "compare.html").write_text(PAGE.format(title=html.escape(f"{feature}: {old} and {new}"), summary=summary, pairs=pairs))
    return len(different), len(names), unpaired


def report_differences(folder: Path, feature: str, old: str, new: str) -> None:
    different, total, unpaired = compare(folder, feature, old, new)
    print(f"{different} of {total} differ. Show the user {(folder / 'compare.html').relative_to(ROOT)}.")
    for name in unpaired:
        print(f"  only on one side: {name}")


def made_with() -> str:
    version = json.loads(PLAYWRIGHT.read_text())["version"] if PLAYWRIGHT.is_file() else "unknown"
    return f"{sys.platform} {platform.machine()}, Playwright {version}"


def replace_folder(target: Path, pictures: dict[str, Path]) -> None:
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for name, path in pictures.items():
        shutil.copyfile(path, target / name)


def uses_made_up_data(feature: str) -> bool:
    return any((FEATURES / feature / name).is_file() for name in ("sample.ts", "sample.tsx"))


def run_the_test(feature: str) -> int:
    test = ["uv", "run", "--locked", "python", "../scripts/e2e.py", f"e2e/{feature}.spec.ts"]
    if uses_made_up_data(feature):
        return subprocess.run([*test, "--without-api", "--grep", LOOKS_RIGHT], cwd=ROOT / "backend", check=False).returncode
    ready = subprocess.run(["uv", "run", "--locked", "python", "../scripts/db.py", "ensure"], cwd=ROOT / "backend", check=False)
    return ready.returncode or subprocess.run(test, cwd=ROOT / "backend", check=False).returncode


def take(feature: str) -> dict[str, Path]:
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", feature) or not (SPECS / f"{feature}.spec.ts").is_file():
        known = ", ".join(sorted(path.name.removesuffix(".spec.ts") for path in SPECS.glob("*.spec.ts")))
        message = f"There is no browser test frontend/e2e/{feature}.spec.ts. There are: {known}"
        raise Refusal(message)
    if run_the_test(feature) != 0:
        message = "\nNo picture was saved, because the browser test failed."
        raise Refusal(message)
    pictures = taken_pictures()
    if not pictures:
        message = (
            f"\nThe test took no pictures. Call `await expectCleanDesign(page)`, or `await keepPicture(page)` for an old page, "
            f"from '../design-scan.ts' in frontend/e2e/{feature}.spec.ts, in each state and at both widths."
        )
        raise Refusal(message)
    return pictures


def require_every_state(feature: str, pictures: dict[str, Path]) -> None:
    widths = {width_of(name) for name in pictures}
    if not any(0 < width <= PHONE for width in widths) or not any(width >= DESKTOP for width in widths):
        shown = ", ".join(str(width) for width in sorted(widths))
        message = f"\nNo picture was saved. The page is shown at {shown} pixels wide. Show it on a desktop, 1280, and on a phone, 390."
        raise Refusal(message)
    tests = {name.partition("--")[0] for name in pictures}
    if uses_made_up_data(feature) and len(tests) < STATES:
        message = (
            f"\nNo picture was saved. Only {len(tests)} tests named '... {LOOKS_RIGHT}' took pictures. "
            f"Show the page with data, at /{feature.replace('_', '-')}#empty and at #error, one test for each."
        )
        raise Refusal(message)


def require_a_chosen_look() -> None:
    if LOOKS_BAR.exists():
        message = (
            "A look is still being chosen, so the page has colours and a font that may not stay. "
            'Finish it with make looks pick="...", or keep the look as it is with make looks pick=none.\nNo picture was saved.'
        )
        raise Refusal(message)


def draft(feature: str) -> None:
    require_a_chosen_look()
    pictures = take(feature)
    require_every_state(feature, pictures)
    folder = DRAFTS / feature
    shutil.rmtree(folder, ignore_errors=True)
    replace_folder(folder / NOW, pictures)
    print()
    for name in pictures:
        print((folder / NOW / name).relative_to(ROOT))
    kept = DESIGN / feature / APPROVED
    print("\nOpen each picture and fix what looks wrong. Then ask the user to look at the page.")
    if not kept.is_dir():
        return
    shutil.copytree(kept, folder / APPROVED)
    print("\nCompared with the pictures that the user approved:")
    report_differences(folder, feature, APPROVED, NOW)
    if not is_comparable(kept):
        print("The approved ones were taken on another computer or browser, so small differences in the letters mean nothing.")


def approve(feature: str) -> None:
    require_a_chosen_look()
    pictures = take(feature)
    require_every_state(feature, pictures)
    folder = DESIGN / feature
    replace_folder(folder / APPROVED, pictures)
    (folder / APPROVED / MADE_WITH).write_text(made_with() + "\n")
    for path in folder.glob("*.png"):
        if OLDER.fullmatch(path.name):
            path.unlink()
    print(f"\nSaved {len(pictures)} pictures of the approved screen in {(folder / APPROVED).relative_to(ROOT)}.")
    if uses_made_up_data(feature):
        print(
            f"Next: build the database and API, use api.ts in hooks.ts, and delete frontend/src/features/{feature}/sample.ts. "
            f"Keep the same data in the browser test, then `make screen name={feature}` shows what is different."
        )


def keep_side(feature: str, side: str) -> None:
    folder = DESIGN / feature
    if side == "before" and current_branch().startswith(BRANCH):
        message = f"The pictures from before are taken before the refactor, not on a {BRANCH} branch."
        raise Refusal(message)
    if side == "after" and not list((folder / "before").glob("*.png")):
        message = f"There are no pictures from before in design/{feature}/before, so there is nothing to compare with."
        raise Refusal(message)
    pictures = take(feature)
    replace_folder(folder / side, pictures)
    print(f"\nSaved {len(pictures)} pictures in {(folder / side).relative_to(ROOT)}.")
    if side == "after":
        report_differences(folder, feature, "before", "after")


def is_comparable(approved: Path) -> bool:
    note = approved / MADE_WITH
    return note.is_file() and note.read_text().strip() == made_with()


def since_approved() -> tuple[list[str], list[str]]:
    now = taken_pictures()
    changed, elsewhere = [], []
    for folder in sorted(DESIGN.glob(f"*/{APPROVED}")):
        if not is_comparable(folder):
            elsewhere.append(folder.parent.name)
            continue
        kept = sorted(folder.glob("*.png"))
        if any(path.name not in now for path in kept) or not all(look_the_same([(path, now[path.name]) for path in kept])):
            changed.append(folder.parent.name)
    return changed, elsewhere


def main() -> int:
    parser = argparse.ArgumentParser(description="Pictures of a page from its browser test: to look at, to approve, or before and after a refactor.")
    parser.add_argument("name")
    parser.add_argument("save", choices=["draft", "approved", "before", "after"])
    args = parser.parse_args()
    try:
        if args.save == "draft":
            draft(args.name)
        elif args.save == "approved":
            approve(args.name)
        else:
            keep_side(args.name, args.save)
    except Refusal as problem:
        print(problem)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
