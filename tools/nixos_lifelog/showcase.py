#!/usr/bin/env python3
"""Build Nix derivations and generate a static, opt-in encounter showcase."""

import argparse
import html
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "badge" / "apps" / "nixos_lifelog"))
import lifelog


STYLE = """
:root{color-scheme:dark;font-family:system-ui,sans-serif;background:#121e2b;color:#e9f1fa}
body{margin:0}
main{max-width:38rem;margin:auto;padding:2rem 1.4rem}
h1{font-size:clamp(2.4rem,11vw,4rem);line-height:1.05;margin:.6rem 0}
h2{color:#7ebae4}.eyebrow{color:#7ebae4;font-size:.8rem;text-transform:uppercase;letter-spacing:.14em}
.card{background:#203648;border:1px solid #5277c3;border-radius:1.2rem;padding:1.4rem;margin:1.5rem 0}
.mark{width:72px;height:auto;aspect-ratio:1;float:right;margin-left:12px}
.button{display:inline-block;background:#5277c3;color:white;padding:.8rem 1rem;border:0;border-radius:.7rem;text-decoration:none;margin:.5rem .5rem 0 0;font:inherit;cursor:pointer}
textarea{box-sizing:border-box;display:block;width:100%;margin-top:.6rem;padding:.8rem;border:1px solid #7ebae4;border-radius:.5rem;background:#121e2b;color:#e9f1fa;font:inherit;line-height:1.5;resize:vertical}
a{color:#9dcdf0}code{overflow-wrap:anywhere;color:#b9daf2}
.meta{color:#abbecf}.current{color:#3fb950}.branch{color:#f0883e}
.graph{overflow-x:auto}.graph svg{display:block}
.page-header{display:flex;justify-content:flex-end;margin-bottom:1.5rem}
.credit{display:inline-flex;align-items:center;gap:.75rem;color:#e9f1fa;text-decoration:none}
.credit-copy{display:flex;flex-direction:column;align-items:flex-end;gap:.15rem}
.credit-copy span{color:#abbecf;font-size:.8rem;letter-spacing:.08em;text-transform:uppercase}
.credit-copy strong{font-size:1.15rem}
.credit img{width:52px;height:52px;background:white;border-radius:50%}
.site-nav{display:flex;flex-wrap:wrap;gap:0 1.5rem;border-bottom:1px solid #375069;margin-bottom:2rem}
.site-nav a{color:#abbecf;text-decoration:none;padding:.7rem 0;border-bottom:2px solid transparent}
.site-nav a[aria-current="page"]{color:#e9f1fa;border-color:#7ebae4}
.site-nav a:hover{color:white}a:focus-visible{outline:2px solid #9dcdf0;outline-offset:3px}
.back-link{display:inline-block;margin-bottom:1rem;text-decoration:none}
"""

MARK = '''<svg class="mark" viewBox="-250 -250 500 500" aria-hidden="true">
<defs><path id="arm" d="M -97.8 5.4 24.4 217.1 -31.7 217.6 -64.3 160.7
-97.2 217.3 -125.1 217.3 -139.4 192.6 -92.6 112.1 -125.8 54.3 Z"/></defs>
<g fill="#7ebae4"><use href="#arm" transform="rotate(60)"/>
<use href="#arm" transform="rotate(-60)"/><use href="#arm" transform="rotate(180)"/></g>
<g fill="#5277c3"><use href="#arm"/><use href="#arm" transform="rotate(120)"/>
<use href="#arm" transform="rotate(-120)"/></g></svg>'''


def page(title, body, canonical, description):
    esc = html.escape
    return """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="description" content="{description}">
<meta property="og:type" content="website"><meta property="og:title" content="{title}">
<meta property="og:description" content="{description}"><meta property="og:url" content="{url}">
<style>{style}</style></head><body><main>{body}</main>
<script>for(const link of document.querySelectorAll("[data-keep-encounter]")) {{
if(location.hash) {{ const url = new URL(link.getAttribute("href"), location.href);
url.hash = location.hash; link.setAttribute("href", url.href); }}
}}</script><script src="share.js" defer></script></body></html>""".format(
        title=esc(title, quote=True), description=esc(description, quote=True),
        url=esc(canonical, quote=True), style=STYLE, body=body)


def filename(entry):
    return "generation-%d-%s.html" % (entry["gen"], entry["hash"])


def navigation(number=None):
    current = ' aria-current="page"' if number is None else ""
    back = ('<a class="back-link" href="./" data-keep-encounter>← All generations</a>'
            if number is not None else "")
    return (
        '<header class="page-header"><a class="credit" href="https://github.com/" '
        'aria-label="GitHub, maker of the Universe badge"><span class="credit-copy">'
        '<span>Made with</span><strong>GitHub Universe</strong></span>'
        '<img src="github-logo.png" alt="" width="52" height="52"></a></header>'
        '<nav class="site-nav" aria-label="Site">'
        '<a href="../" data-keep-encounter>Keepsake</a>'
        '<a href="./" data-keep-encounter%s>Generation graph</a>'
        '<a href="../learn.html" data-keep-encounter>Nix + AI</a></nav>%s'
        % (current, back))


def render_graph(state):
    entries = state["generations"]
    if not entries:
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="300" height="70" '
                'viewBox="0 0 300 70" role="img" aria-label="No generations yet.">'
                '<rect width="300" height="70" rx="12" fill="#162231"/>'
                '<text x="20" y="40" fill="#eaf4ff" font-family="sans-serif" '
                'font-size="15">No generations yet.</text></svg>')

    positions = {}
    child_counts = {}
    next_lane = 0
    for row, entry in enumerate(entries):
        parent = entry["parent"]
        if parent is None or child_counts.get(parent, 0):
            lane = next_lane
            next_lane += 1
        else:
            lane = positions[parent][0]
        if parent is not None:
            child_counts[parent] = child_counts.get(parent, 0) + 1
        positions[entry["gen"]] = (lane, 28 + row * 50)

    labels = {
        entry["gen"]: "Generation %d · %s: %s%s" % (
            entry["gen"], lifelog.CATEGORY_LABELS[entry["prefix"]], entry["tag"],
            " (current)" if entry["gen"] == state["current"] else "")
        for entry in entries
    }
    label_x = 45 + next_lane * 36
    width = label_x + max(260, max(len(label) for label in labels.values()) * 10)
    height = 28 + len(entries) * 50
    edges = []
    nodes = []
    for entry in entries:
        number = entry["gen"]
        lane, y = positions[number]
        x = 28 + lane * 36
        if entry["parent"] is not None:
            parent_lane, parent_y = positions[entry["parent"]]
            parent_x = 28 + parent_lane * 36
            midpoint = (y + parent_y) // 2
            edges.append(
                '<path d="M %d %d V %d H %d V %d" fill="none" stroke="#7ebae4" '
                'stroke-width="2" marker-end="url(#arrow)">'
                '<title>Generation %d depends on generation %d</title></path>'
                % (x, y - 8, midpoint, parent_x, parent_y + 9,
                   number, entry["parent"]))
        label = labels[number]
        nodes.append('<a href="%s" data-keep-encounter=""><circle cx="%d" cy="%d" r="7" fill="#5277c3" '
                     'stroke="#b9daf2" stroke-width="2"/>'
                     '<text x="%d" y="%d" fill="#eaf4ff" font-family="sans-serif" '
                     'font-size="15">%s</text></a>'
                     % (filename(entry), x, y, label_x, y + 5, html.escape(label)))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" '
        'role="img" aria-label="Generation dependencies. Arrows point to the previous generation.">'
        '<rect width="%d" height="%d" rx="12" fill="#162231"/>'
        '<defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="5" refY="3" '
        'orient="auto"><path d="M 0 0 L 6 3 L 0 6 Z" style="fill:#7ebae4;stroke:none"/></marker></defs>'
        '%s%s</svg>'
        % (width, height, width, height, width, height, "".join(edges), "".join(nodes)))


def render_site(state, paths, base_url, destination, synthetic=False):
    base = base_url.rstrip("/") + "/"
    parsed = urlsplit(base)
    if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
        raise ValueError("Base URL must be an HTTPS URL without a query or fragment")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Output directory must be empty to avoid publishing stale pages")
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "tools" / "nixos_lifelog" / "keepsake" / "github-logo.png",
                    destination / "github-logo.png")
    shutil.copyfile(ROOT / "tools" / "nixos_lifelog" / "keepsake" / "share.js",
                    destination / "share.js")
    graph = render_graph(state)
    (destination / "graph.svg").write_text(graph, encoding="utf-8")
    encounters = [
        {"id": entry["id"], "generation": entry["gen"], "category": entry["prefix"],
         "tag": entry["tag"], "page": filename(entry)}
        for entry in state["generations"] if entry.get("id") is not None
    ] if not synthetic else []
    (destination / "encounters.json").write_text(
        json.dumps({"version": 1, "encounters": encounters}, separators=(",", ":")) + "\n",
        encoding="utf-8")
    notice = ('<p class="meta">Synthetic test data; these are not real encounters.</p>'
              if synthetic else "")
    by_number = {entry["gen"]: entry for entry in state["generations"]}
    cards = []
    for entry in state["generations"]:
        number = entry["gen"]
        tag = html.escape(lifelog.CATEGORY_LABELS[entry["prefix"]] + ": " + entry["tag"])
        store_path = html.escape(paths[number])
        url = base + filename(entry)
        share_url = "https://www.linkedin.com/sharing/share-offsite/?url=" + quote(url, safe="")
        draft = (
            "Met someone who was just as excited to turn a hello into an “immutable” keepsake. ❄️\n\n"
            "We gave our meeting a Nix-inspired generation, because apparently even introductions deserve a little version history.\n\n"
            "#GitHubUniverse #NixOS"
            if entry["prefix"] == "MET" else
            "A little moment from GitHub Universe, now a Nix-inspired generation. ❄️\n\n"
            "Because apparently even a good memory deserves a little version history.\n\n"
            "#GitHubUniverse #NixOS"
        )
        parent = ("none" if entry["parent"] is None else
                  '<a href="%s" data-keep-encounter>Generation %d</a>' %
                  (filename(by_number[entry["parent"]]), entry["parent"]))
        status = "current" if number == state["current"] else ("profile root" if entry["root"] else "referenced ancestor")
        body = (
            '%s%s%s<p class="eyebrow">A little encounter, preserved</p>'
            '<h1>A moment, kept. ✨</h1><div class="card">'
            '<h2>Generation %d · %s</h2>'
            '<p>This Nix-inspired generation was made on a GitHub Universe badge. '
            'This page is its digital keepsake.</p>'
            '<p>Stay connected: <a href="https://www.linkedin.com/in/chantal-shirley-dartmouth14">'
            'Chantal on LinkedIn</a>.</p>'
            '<p class="meta">Profile state: %s · Previous generation: %s</p>'
            '<p>Built by Nix as <code>%s</code></p>'
            '<label for="share-draft">A little LinkedIn draft, if you\'d like to share:</label>'
            '<textarea id="share-draft" rows="7">%s</textarea>'
            '<button class="button" id="copy-draft" type="button">Copy draft</button>'
            '<a class="button" href="%s">Open LinkedIn</a>'
            '<p class="meta" id="copy-status" aria-live="polite">Copy the draft, then paste it into LinkedIn.</p>'
            '<a class="button" href="https://github.com/cShirley14/badge-gh">View the project</a>'
            '</div><p class="meta">Sharing is optional. This path was built by a host; '
            'it may no longer be present in that host’s Nix store.</p>'
            '<p class="meta">Snowflake adapted from the <a href="https://github.com/NixOS/nixos-artwork/tree/master/logo">NixOS logo</a> by Simon Frankau '
            'and Tim Cuthbertson, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>'
        ) % (navigation(number), MARK, notice, number, tag, status, parent,
             store_path, html.escape(draft), html.escape(share_url, quote=True))
        (destination / filename(entry)).write_text(page(
            "NixOS Lifelog · Generation %d" % number, body, url,
            "A Nix-inspired badge generation, kept to share."), encoding="utf-8")
        cards.append('<div class="card"><a href="%s" data-keep-encounter>Generation %d · %s</a>'
                     '<p class="meta">%s · previous: %s</p><code>%s</code></div>'
                     % (filename(entry), number, tag, status, parent, store_path))
    body = (navigation() + MARK + notice + '<p class="eyebrow">NixOS Lifelog</p><h1>Encounters, connected.</h1>'
            '<p>Explore the generations made with a GitHub Universe badge.</p>'
            '<p class="meta">Previous-generation references form the dependency graph; '
            'they are not persistent host GC roots. Arrows point to dependencies.</p>' +
            '<div class="graph">' + graph + '</div>' + "".join(cards) +
            '<p class="meta">Snowflake adapted from the <a href="https://github.com/NixOS/nixos-artwork/tree/master/logo">NixOS logo</a> by Simon Frankau '
            'and Tim Cuthbertson, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>')
    (destination / "index.html").write_text(page(
        "NixOS Lifelog", body, base, "A little graph of badge encounters."), encoding="utf-8")


def build(state):
    if shutil.which("nix") is None:
        raise RuntimeError("Nix is required to build the showcase")
    with tempfile.TemporaryDirectory(prefix="nixos-lifelog-") as directory:
        temp = Path(directory)
        shutil.copy2(ROOT / "flake.nix", temp / "flake.nix")
        shutil.copytree(ROOT / "badge" / "apps" / "nixos_lifelog",
                        temp / "badge" / "apps" / "nixos_lifelog",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (temp / "nixos-lifelog-generations.json").write_text(json.dumps(state), encoding="utf-8")
        paths = {}
        for entry in state["generations"]:
            ref = "path:%s#gen-%d" % (temp, entry["gen"])
            result = subprocess.run(
                ["nix", "build", "--no-link", "--print-out-paths", ref],
                check=True, text=True, stdout=subprocess.PIPE)
            path = result.stdout.strip()
            if not path.startswith("/nix/store/") or "\n" in path:
                raise RuntimeError("Nix did not return one store path")
            paths[entry["gen"]] = path
            if entry["parent"] is not None:
                references = subprocess.run(
                    ["nix-store", "--query", "--references", path],
                    check=True, text=True, stdout=subprocess.PIPE).stdout.splitlines()
                if paths[entry["parent"]] not in references:
                    raise RuntimeError(
                        "Generation %d does not reference its parent store path" % entry["gen"])
        return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path, help="Exported badge state JSON")
    parser.add_argument("--base-url", required=True, help="Public HTTPS site URL")
    parser.add_argument("--output", required=True, type=Path, help="Directory for generated pages")
    parser.add_argument("--confirm-public", action="store_true", help="Confirm tags may be published")
    parser.add_argument("--synthetic", action="store_true", help="Label the pages as example data")
    args = parser.parse_args()
    if not args.confirm_public:
        parser.error("--confirm-public is required: generated pages contain encounter tags")
    try:
        state = lifelog.validate(json.loads(args.state.read_text(encoding="utf-8")))
        paths = build(state)
        render_site(state, paths, args.base_url, args.output, synthetic=args.synthetic)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print("Showcase generation failed:", exc, file=sys.stderr)
        return 1
    print("Generated %d encounter pages in %s" % (len(paths), args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
