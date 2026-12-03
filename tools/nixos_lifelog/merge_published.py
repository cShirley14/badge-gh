#!/usr/bin/env python3
"""Merge every published badge snapshot into one additive Lifelog history.

The badge keeps at most lifelog.CAPACITY encounters and drops old ones after
they are published, so no single snapshot holds the whole history. Each
publish adds `published/batches/batch-<UTC>.json`; the legacy
`published/lifelog.json` is the oldest snapshot. Snapshots are applied in time
order: generations are added by number and never removed, and the newest
snapshot decides the current generation and the root flags of the entries it
contains. A generation number that reappears with a different tag is a
conflict and fails the build instead of rewriting history.

  python3 tools/nixos_lifelog/merge_published.py [--repo .] --output merged.json
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "badge" / "apps" / "nixos_lifelog"))
import lifelog  # noqa: E402  (same validation the badge uses)

KEYS = ("gen", "parent", "prefix", "tag", "hash", "root", "id")


def snapshot_files(repo):
    published = Path(repo) / "published"
    files = [published / "lifelog.json"] if (published / "lifelog.json").is_file() else []
    return files + sorted((published / "batches").glob("batch-*.json"))


def merge(snapshots):
    by_gen, current, next_gen = {}, None, 1
    for name, snapshot in snapshots:
        try:
            lifelog.validate(snapshot)
        except ValueError as exc:
            raise ValueError("%s: %s" % (name, exc))
        for entry in snapshot["generations"]:
            entry = {key: entry[key] for key in KEYS if key in entry}
            old = by_gen.get(entry["gen"])
            if old is not None and (old["hash"], old.get("id")) != (entry["hash"], entry.get("id")):
                raise ValueError("%s: generation %d conflicts with an earlier publish"
                                 % (name, entry["gen"]))
            by_gen[entry["gen"]] = entry  # newest snapshot wins for root flags
        if snapshot["current"] is not None:
            current = snapshot["current"]
        next_gen = max(next_gen, snapshot["next_gen"])
    entries = [by_gen[number] for number in sorted(by_gen)]
    for entry in entries:
        if entry["gen"] == current:
            entry["root"] = True
    merged = {"version": 1, "next_gen": next_gen, "current": current, "generations": entries}
    if len(entries) > lifelog.MAX_GENERATIONS:
        # The site build has no badge storage limit.
        lifelog_max, lifelog.MAX_GENERATIONS = lifelog.MAX_GENERATIONS, len(entries)
        try:
            lifelog.validate(merged)
        finally:
            lifelog.MAX_GENERATIONS = lifelog_max
    else:
        lifelog.validate(merged)  # every parent must now be present
    return merged


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--repo", default=str(ROOT))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    files = snapshot_files(args.repo)
    if not files:
        parser.exit(1, "No published snapshots. Publish encounter data only with consent.\n")
    try:
        merged = merge([(f.name, json.loads(f.read_text(encoding="utf-8"))) for f in files])
    except (OSError, ValueError) as exc:
        parser.exit(1, "Merge failed: %s\n" % exc)
    Path(args.output).write_text(json.dumps(merged), encoding="utf-8")
    print("Merged %d snapshots: %d generations, current %s"
          % (len(files), len(merged["generations"]), merged["current"]))


if __name__ == "__main__":
    main()
