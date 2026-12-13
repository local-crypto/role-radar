"""Restore and persist runtime state through a separately checked-out private repository."""
import argparse
import json
import shutil
from pathlib import Path

DATA_FILES = (
    "crawled_jobs.json",
    "linkedin_jobs.json",
    "seen_jobs.json",
    "practice_seen.json",
    "candidate_profile.json",
    "score_cache.json",
    "score_notes.json",
    "daily_sent.json",
    "crawl_cache.json",
    "description_cache.json",
)
EMPTY_VALUES = {
    "crawled_jobs.json": [],
    "linkedin_jobs.json": [],
    "seen_jobs.json": {},
    "practice_seen.json": {},
    "candidate_profile.json": {"profile": ""},
    "score_cache.json": {},
    "score_notes.json": {},
    "daily_sent.json": {},
    "crawl_cache.json": {},
    "description_cache.json": {},
}


def restore(source, destination):
    source, destination = Path(source), Path(destination)
    if not source.is_dir():
        raise FileNotFoundError(f"private data checkout is missing: {source}")
    restored = []
    for name in DATA_FILES:
        src, dst = source / name, destination / name
        if src.is_file():
            shutil.copy2(src, dst)
            restored.append(name)
        else:
            dst.write_text(json.dumps(EMPTY_VALUES[name], indent=2) + "\n", encoding="utf-8")
    return restored


def save(source, target):
    source, target = Path(source), Path(target)
    if not source.is_dir():
        raise FileNotFoundError(f"private data checkout is missing: {source}")
    saved = []
    for name in DATA_FILES:
        src = source / name
        if src.is_file():
            shutil.copy2(src, target / name)
            saved.append(name)
    return saved


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("restore", "save"))
    parser.add_argument("--source", required=True, help="working directory containing runtime JSON state")
    parser.add_argument("--target", help="private data checkout used by save")
    args = parser.parse_args()
    if args.action == "restore":
        files = restore(args.source, Path(__file__).resolve().parent)
    else:
        if not args.target:
            parser.error("--target is required for save")
        files = save(Path(__file__).resolve().parent, args.target)
    print(f"{args.action}: {len(files)} data files")
    for name in files:
        print(f"  {name}")


if __name__ == "__main__":
    main()
