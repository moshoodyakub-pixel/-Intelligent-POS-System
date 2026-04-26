#!/usr/bin/env python3
"""
organize_files.py — Content-based file organizer
=================================================
Organizes files in a target directory into sub-folders based on their
detected content type (MIME type / file extension category).

Usage:
    python organize_files.py [TARGET_DIR] [--dry-run] [--by {type,date,both}]

Arguments:
    TARGET_DIR          Directory to organize (default: current directory)
    --dry-run           Preview changes without moving any files
    --by {type,date,both}
                        Organize by content type, creation/modification date,
                        or both (nested: type → date).  Default: type

Category mapping (content-based):
    Images      → jpg, jpeg, png, gif, bmp, tiff, svg, webp, ico, heic, raw
    Videos      → mp4, mkv, avi, mov, wmv, flv, webm, m4v, 3gp
    Audio       → mp3, wav, flac, aac, ogg, m4a, wma, opus
    Documents   → pdf, doc, docx, xls, xlsx, ppt, pptx, odt, ods, odp, rtf, tex
    Text        → txt, md, rst, log, csv, tsv, ini, cfg, conf
    Code        → py, js, ts, java, c, cpp, h, cs, go, rs, rb, php, swift,
                  kt, sh, bash, ps1, r, m, sql, html, css, scss, sass, json,
                  xml, yaml, yml, toml
    Archives    → zip, tar, gz, bz2, xz, 7z, rar, iso
    Executables → exe, msi, dmg, pkg, deb, rpm, appimage
    Fonts       → ttf, otf, woff, woff2, eot
    Data        → db, sqlite, sqlite3, parquet, h5, hdf5, npy, npz, pkl, pickle
    Others      → everything else

Requirements: Python 3.6+  (no third-party packages needed)
"""

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Category definitions  (extension → folder name)
# ---------------------------------------------------------------------------
EXTENSION_MAP: dict[str, str] = {}

CATEGORIES: dict[str, list[str]] = {
    "Images":      ["jpg", "jpeg", "png", "gif", "bmp", "tiff", "tif",
                    "svg", "webp", "ico", "heic", "heif", "raw", "cr2",
                    "nef", "arw", "dng"],
    "Videos":      ["mp4", "mkv", "avi", "mov", "wmv", "flv", "webm",
                    "m4v", "3gp", "ogv", "ts"],
    "Audio":       ["mp3", "wav", "flac", "aac", "ogg", "m4a", "wma",
                    "opus", "aiff", "mid", "midi"],
    "Documents":   ["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx",
                    "odt", "ods", "odp", "rtf", "tex", "pages", "numbers",
                    "key", "epub", "mobi"],
    "Text":        ["txt", "md", "rst", "log", "csv", "tsv", "ini",
                    "cfg", "conf", "env"],
    "Code":        ["py", "js", "ts", "jsx", "tsx", "java", "c", "cpp",
                    "cc", "cxx", "h", "hpp", "cs", "go", "rs", "rb",
                    "php", "swift", "kt", "kts", "sh", "bash", "zsh",
                    "fish", "ps1", "psm1", "r", "m", "sql", "html",
                    "htm", "css", "scss", "sass", "less", "json", "xml",
                    "yaml", "yml", "toml", "tf", "hcl", "dockerfile",
                    "makefile", "cmake", "gradle", "groovy", "lua",
                    "perl", "pl", "clj", "cljs", "ex", "exs", "erl",
                    "hs", "elm", "dart", "vue", "svelte"],
    "Archives":    ["zip", "tar", "gz", "tgz", "bz2", "xz", "7z",
                    "rar", "iso", "img", "dmg"],
    "Executables": ["exe", "msi", "dmg", "pkg", "deb", "rpm",
                    "appimage", "run", "bin", "out"],
    "Fonts":       ["ttf", "otf", "woff", "woff2", "eot"],
    "Data":        ["db", "sqlite", "sqlite3", "parquet", "h5", "hdf5",
                    "npy", "npz", "pkl", "pickle", "jsonl", "ndjson",
                    "feather", "arrow"],
}

for _folder, _exts in CATEGORIES.items():
    for _ext in _exts:
        EXTENSION_MAP[_ext.lower()] = _folder


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_category(path: Path) -> str:
    """Return the category folder name for *path* based on its extension."""
    return EXTENSION_MAP.get(path.suffix.lstrip(".").lower(), "Others")


def get_date_folder(path: Path) -> str:
    """Return a YYYY-MM string derived from the file's modification time."""
    mtime = path.stat().st_mtime
    return datetime.fromtimestamp(mtime).strftime("%Y-%m")


def unique_dest(dest: Path) -> Path:
    """
    If *dest* already exists, append _1, _2, … until we find a free name.
    This avoids silently overwriting existing files.
    """
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    counter = 1
    while True:
        candidate = dest.with_name(f"{stem}_{counter}{suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def build_destination(src: Path, root: Path, by: str) -> Path:
    """
    Compute the destination path for *src* under *root* according to *by*.

    by='type'  → root/Category/filename
    by='date'  → root/YYYY-MM/filename
    by='both'  → root/Category/YYYY-MM/filename
    """
    category = get_category(src)
    date_folder = get_date_folder(src)

    if by == "type":
        dest_dir = root / category
    elif by == "date":
        dest_dir = root / date_folder
    else:  # both
        dest_dir = root / category / date_folder

    return unique_dest(dest_dir / src.name)


# ---------------------------------------------------------------------------
# Core organizer
# ---------------------------------------------------------------------------

def organize(target_dir: Path, dry_run: bool, by: str) -> None:
    if not target_dir.is_dir():
        print(f"[ERROR] '{target_dir}' is not a valid directory.", file=sys.stderr)
        sys.exit(1)

    files = [p for p in target_dir.iterdir() if p.is_file()]
    if not files:
        print("No files found in the target directory.")
        return

    moved = 0
    skipped = 0
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Organizing {len(files)} file(s) "
          f"in '{target_dir}' (by={by})\n")
    print(f"{'SOURCE':<50}  →  DESTINATION")
    print("-" * 100)

    for src in sorted(files):
        dest = build_destination(src, target_dir, by)
        rel_src = src.name
        rel_dest = str(dest.relative_to(target_dir))

        if src == dest:
            print(f"  {rel_src:<50}  →  [already in place, skipped]")
            skipped += 1
            continue

        print(f"  {rel_src:<50}  →  {rel_dest}")
        if not dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
        moved += 1

    print("-" * 100)
    action = "Would move" if dry_run else "Moved"
    print(f"\n{action} {moved} file(s).  Skipped {skipped} file(s) already in place.")
    if dry_run:
        print("\n[DRY RUN] No files were actually moved. "
              "Remove --dry-run to apply changes.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Organize files in a directory based on content type / date.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        default=".",
        help="Directory to organize (default: current directory)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview moves without making any changes",
    )
    parser.add_argument(
        "--by",
        choices=["type", "date", "both"],
        default="type",
        help="Organize by content type, modification date, or both (default: type)",
    )

    args = parser.parse_args()
    organize(Path(args.target_dir).resolve(), args.dry_run, args.by)


if __name__ == "__main__":
    main()
