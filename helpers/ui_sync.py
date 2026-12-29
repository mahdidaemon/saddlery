#!/usr/bin/env python3
"""Sync or check Harness Design System v2 fonts and token conformity across standalone repos.

Each tool stays 100% standalone (no runtime shared package). This helper copies the
canonical Geist Sans + Geist Mono variable woff2 files into a target directory and
checks that CSS files declare the v2 monochrome palette (#09090b / #050505 / Geist).
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS_SRC = ROOT / "template" / "ui" / "fonts"
FONT_FILES = ("Geist.woff2", "GeistMono.woff2")
LEGACY_MARKERS = ("#141414", "#0a84ff", "#0071e3", "#2f8fff", "InterVar")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_fonts(dest_dir: Path) -> list[str]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    updated: list[str] = []
    for name in FONT_FILES:
        src = FONTS_SRC / name
        dst = dest_dir / name
        if not dst.exists() or sha256(dst) != sha256(src):
            shutil.copy2(src, dst)
            updated.append(str(dst))
    return updated


def check_repo(repo_dir: Path) -> tuple[bool, list[str]]:
    issues: list[str] = []
    found_fonts = {p.name: p for p in repo_dir.rglob("*.woff2") if ".git" not in p.parts}
    for name in FONT_FILES:
        src = FONTS_SRC / name
        if name not in found_fonts:
            issues.append(f"missing {name}")
        elif sha256(found_fonts[name]) != sha256(src):
            issues.append(f"outdated {name} ({found_fonts[name].relative_to(repo_dir)})")

    css_files = [
        p
        for p in list(repo_dir.rglob("*.css")) + list(repo_dir.rglob("*.html"))
        if not any(part in p.parts for part in (".git", "vendor", "node_modules", "profiles", "tests", "instance"))
    ]
    has_v2_canvas = False
    legacy_hits: set[str] = set()
    for p in css_files:
        text = p.read_text(encoding="utf-8", errors="ignore")
        if "#09090b" in text.lower():
            has_v2_canvas = True
        for marker in LEGACY_MARKERS:
            if marker in text:
                legacy_hits.add(f"{marker} in {p.relative_to(repo_dir)}")
    if not has_v2_canvas:
        issues.append("missing v2 dark canvas #09090b")
    for hit in sorted(legacy_hits)[:6]:
        issues.append(f"legacy token: {hit}")
    return (len(issues) == 0, issues)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync or check Harness UI v2 fonts and tokens.")
    parser.add_argument("--apply", type=Path, help="Copy Geist.woff2 and GeistMono.woff2 into this fonts directory")
    parser.add_argument("--check", type=Path, nargs="+", help="Check one or more repo directories for v2 conformity")
    args = parser.parse_args(argv)

    if args.apply:
        updated = copy_fonts(args.apply)
        print(f"synced {len(updated)} font file(s) -> {args.apply}" if updated else f"already up to date: {args.apply}")
        return 0

    if args.check:
        failed = 0
        for repo in args.check:
            ok, issues = check_repo(repo)
            status = "OK" if ok else "DRIFT"
            print(f"[{status}] {repo.name}" + ("" if ok else " — " + "; ".join(issues)))
            if not ok:
                failed += 1
        return 1 if failed else 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
