#!/usr/bin/env python3
"""Assemble the public site from a previously built showcase."""

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEEPSAKE = ROOT / "tools" / "nixos_lifelog" / "keepsake"


def assemble(preview, destination, synthetic=False):
    preview = Path(preview)
    destination = Path(destination)
    if not all((preview / name).is_file() for name in ("index.html", "graph.svg", "encounters.json")):
        raise ValueError("A complete built showcase is required")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Site directory must be empty")

    homepage = (KEEPSAKE / "index.html").read_text(encoding="utf-8")
    if not synthetic:
        for old, new in [
            ("Synthetic graph: generation 2 depends on generation 1",
             "Nix-built graph of published generations"),
            ("Nix-built graph using synthetic test data, not your encounter.",
             "Nix-built graph of published generations."),
        ]:
            if homepage.count(old) != 1:
                raise ValueError("Keepsake template has changed; update the site assembly")
            homepage = homepage.replace(old, new)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "index.html").write_text(homepage, encoding="utf-8")
    shutil.copyfile(KEEPSAKE / "learn.html", destination / "learn.html")
    shutil.copyfile(KEEPSAKE / "share.js", destination / "share.js")
    shutil.copyfile(KEEPSAKE / "nixos-logomark.svg", destination / "nixos-logomark.svg")
    shutil.copytree(preview, destination / "preview")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()
    try:
        assemble(args.preview, args.output, args.synthetic)
    except (OSError, ValueError) as exc:
        parser.exit(1, "Site assembly failed: %s\n" % exc)


if __name__ == "__main__":
    main()
