#!/usr/bin/env python3
"""Preview the GitHub Pages site locally from the merged published history.

Uses placeholder store paths instead of a Nix build, so it runs in seconds.
Everything else (pages, graph, latest card, keepsake) matches the deployed site.

  python3 tools/nixos_lifelog/preview_site.py [--state FILE] [--port 8766]
  then open http://127.0.0.1:8766/badge-gh/
"""
import argparse
import functools
import http.server
import json
import shutil
import tempfile
from pathlib import Path

import assemble_site
import merge_published
import showcase

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://cshirley14.github.io/badge-gh/preview/"


def build(state_file, out):
    if state_file:
        state = json.loads(Path(state_file).read_text(encoding="utf-8"))
        showcase.lifelog.validate(state)
    else:  # same additive merge as the Pages workflow
        state = merge_published.merge([(f.name, json.loads(f.read_text(encoding="utf-8")))
                                       for f in merge_published.snapshot_files(ROOT)])
    paths = {entry["gen"]: "/nix/store/%s-nixos-lifelog-gen-%d" % ("0" * 32, entry["gen"])
             for entry in state["generations"]}
    preview = Path(tempfile.mkdtemp(prefix="lifelog-preview-"))
    try:
        shutil.rmtree(preview)
        showcase.render_site(state, paths, BASE, preview)
        site = out / "badge-gh"
        assemble_site.assemble(preview, site)
    finally:
        shutil.rmtree(preview, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--state", help="one state file instead of the merged history")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    out = Path(tempfile.mkdtemp(prefix="lifelog-site-"))
    build(args.state, out)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out))
    print("Preview (placeholder store paths): http://127.0.0.1:%d/badge-gh/" % args.port, flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler).serve_forever()


if __name__ == "__main__":
    main()
