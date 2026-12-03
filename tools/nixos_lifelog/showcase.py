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
.flake{float:right;width:120px;height:auto;margin:0 0 12px 12px}
.button{display:inline-block;background:#5277c3;color:white;padding:.8rem 1rem;border:0;border-radius:.7rem;text-decoration:none;margin:.5rem .5rem 0 0;font:inherit;cursor:pointer}
textarea{box-sizing:border-box;display:block;width:100%;margin-top:.6rem;padding:.8rem;border:1px solid #7ebae4;border-radius:.5rem;background:#121e2b;color:#e9f1fa;font:inherit;line-height:1.5;resize:vertical}
a{color:#9dcdf0}code{overflow-wrap:anywhere;color:#b9daf2}
.meta{color:#abbecf}.current{color:#3fb950}.branch{color:#f0883e}
.graph{overflow-x:auto}.graph svg{display:block}
.views{margin-top:1.5rem}.views input{position:absolute;opacity:0;pointer-events:none}
.views label{display:inline-block;padding:.55rem 1rem;margin-right:.4rem;border:1px solid #375069;border-radius:999px;color:#abbecf;cursor:pointer}
.views input:checked+label{background:#5277c3;border-color:#5277c3;color:white}
.views input:focus-visible+label{outline:2px solid #9dcdf0;outline-offset:3px}
.view{display:none;margin-top:1.2rem}
#view-timeline:checked~.view-timeline,#view-nix:checked~.view-nix{display:block}
.timeline{list-style:none;margin:0;padding:0 0 0 1.4rem;border-left:2px solid #375069}
.step{position:relative;margin:0 0 .9rem;padding:.8rem 1rem;background:#1d3044;border-radius:.8rem}
.step::before{content:"";position:absolute;left:-1.95rem;top:1.05rem;width:.8rem;height:.8rem;border-radius:50%;background:#5277c3;border:2px solid #b9daf2}
.step.now{background:#24405a}.step.now::before{background:#7ebae4}
.step a{display:block;font-weight:600;text-decoration:none}.step a:hover{text-decoration:underline}
.step .meta{display:block;margin-top:.25rem;font-size:.9rem}
.tree{overflow-x:auto;background:#0d1620;border-radius:.6rem;padding:1rem;font:.85rem/1.6 ui-monospace,monospace;color:#b9daf2}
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

MARK = '<img class="flake" src="nixos-logomark.svg" alt="" width="120" height="111">'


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
        '<header class="page-header"><a class="credit" href="https://github.com/badger/home" '
        'aria-label="GitHub Universe badge project (badger/home)"><span class="credit-copy">'
        '<span>Made with</span><strong>GitHub Universe</strong></span></a></header>'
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
        # Newest generation on top; the graph grows downward into history.
        positions[entry["gen"]] = (lane, 28 + (len(entries) - 1 - row) * 50)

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
                % (x, y + 8, midpoint, parent_x, parent_y - 9,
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


def current_chain(state):
    """Current generation first, then each parent back to the first generation."""
    by_number = {entry["gen"]: entry for entry in state["generations"]}
    chain, number = [], state["current"]
    while number is not None and number in by_number:
        chain.append(by_number[number])
        number = by_number[number]["parent"]
    return chain


def short_hash(path):
    name = path.rsplit("/", 1)[-1]
    return name.split("-", 1)[0][:8]


def render_latest(state, paths, limit=3):
    """A small, friendly card of the latest generations for the README."""
    chain = current_chain(state)
    width = 520
    if not chain:
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="70" viewBox="0 0 %d 70" '
                'role="img" aria-label="No generations yet."><rect width="%d" height="70" rx="14" '
                'fill="#162231"/><text x="24" y="42" fill="#eaf4ff" font-family="sans-serif" '
                'font-size="16">No generations yet.</text></svg>' % (width, width, width))
    shown = chain[:limit]
    older = len(chain) - len(shown)
    row_h, top = 64, 52
    height = top + len(shown) * row_h + (34 if older else 14)
    parts = ['<rect width="%d" height="%d" rx="14" fill="#162231"/>' % (width, height),
             '<text x="24" y="32" fill="#7ebae4" font-family="sans-serif" font-size="14" '
             'font-weight="bold" letter-spacing="1">NIXOS LIFELOG · LATEST GENERATIONS</text>']
    for index, entry in enumerate(shown):
        y = top + index * row_h
        if index:
            parts.append('<path d="M 44 %d V %d" stroke="#5277c3" stroke-width="3"/>' % (y - 22, y + 4))
        current = entry["gen"] == state["current"]
        parts.append('<rect x="16" y="%d" width="%d" height="50" rx="10" fill="%s"/>'
                     % (y, width - 32, "#24405a" if current else "#1d3044"))
        parts.append('<circle cx="44" cy="%d" r="9" fill="%s" stroke="#b9daf2" stroke-width="2"/>'
                     % (y + 25, "#7ebae4" if current else "#5277c3"))
        title = "Generation %d · %s: %s" % (entry["gen"], lifelog.CATEGORY_LABELS[entry["prefix"]], entry["tag"])
        sub = ("built on Generation %d" % entry["parent"]) if entry["parent"] is not None else "the first generation"
        if current:
            sub = "current · " + sub
        parts.append('<text x="68" y="%d" fill="#eaf4ff" font-family="sans-serif" font-size="16">%s</text>'
                     % (y + 22, html.escape(title)))
        parts.append('<text x="68" y="%d" fill="#abbed0" font-family="sans-serif" font-size="13">%s</text>'
                     % (y + 40, html.escape(sub)))
        parts.append('<text x="%d" y="%d" fill="#7ebae4" font-family="monospace" font-size="13" '
                     'text-anchor="end">%s</text>' % (width - 30, y + 30, html.escape(short_hash(paths[entry["gen"]]))))
    if older:
        parts.append('<text x="24" y="%d" fill="#abbed0" font-family="sans-serif" font-size="13">'
                     '+ %d older generation%s · open the full graph</text>'
                     % (height - 14, older, "" if older == 1 else "s"))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
            'role="img" aria-label="Latest NixOS Lifelog generations, newest first.">%s</svg>'
            % (width, height, width, height, "".join(parts)))


def render_tree(state, paths):
    """The current chain as `nix-store --query --tree` output, for Nix folks."""
    chain = current_chain(state)
    if not chain:
        return '<pre class="tree">$ nix-store --query --tree result\n(no generations yet)</pre>'
    lines = ["$ nix-store --query --tree result", paths[chain[0]["gen"]]]
    for depth, entry in enumerate(chain[1:]):
        lines.append("    " * depth + "└───" + paths[entry["gen"]])
    return '<pre class="tree">' + html.escape("\n".join(lines)) + "</pre>"


def render_site(state, paths, base_url, destination, synthetic=False):
    base = base_url.rstrip("/") + "/"
    parsed = urlsplit(base)
    if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
        raise ValueError("Base URL must be an HTTPS URL without a query or fragment")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Output directory must be empty to avoid publishing stale pages")
    destination.mkdir(parents=True, exist_ok=True)
    for asset in ("share.js", "nixos-logomark.svg"):
        shutil.copyfile(ROOT / "tools" / "nixos_lifelog" / "keepsake" / asset, destination / asset)
    graph = render_graph(state)
    (destination / "graph.svg").write_text(graph, encoding="utf-8")
    (destination / "latest.svg").write_text(render_latest(state, paths), encoding="utf-8")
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
            '<p class="meta">NixOS logomark from the <a href="https://nixos.org/branding/">NixOS brand assets</a>, originally designed by Simon Frankau and revised by Tim Cuthbertson, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. This project is not affiliated with or endorsed by the NixOS project.</p>'
        ) % (navigation(number), MARK, notice, number, tag, status, parent,
             store_path, html.escape(draft), html.escape(share_url, quote=True))
        (destination / filename(entry)).write_text(page(
            "NixOS Lifelog · Generation %d" % number, body, url,
            "A Nix-inspired badge generation, kept to share."), encoding="utf-8")
        built_on = ("built on Generation %d" % entry["parent"]) if entry["parent"] is not None else "the first generation"
        cards.append('<li class="step%s"><a href="%s" data-keep-encounter>Generation %d · %s</a>'
                     '<span class="meta">%s%s · <code>%s</code></span></li>'
                     % (" now" if number == state["current"] else "", filename(entry), number, tag,
                        "current · " if number == state["current"] else "", built_on,
                        html.escape(short_hash(paths[number]))))
    body = (navigation() + MARK + notice + '<p class="eyebrow">NixOS Lifelog</p><h1>Encounters, connected.</h1>'
            '<p>Every encounter on the badge becomes a new generation, built on the one before. '
            'Newest first.</p>'
            '<div class="views">'
            '<input type="radio" name="view" id="view-timeline" checked>'
            '<label for="view-timeline">Timeline</label>'
            '<input type="radio" name="view" id="view-nix">'
            '<label for="view-nix">Nix view</label>'
            '<section class="view view-timeline" aria-label="Timeline">'
            '<ol class="timeline">' + "".join(reversed(cards)) + '</ol></section>'
            '<section class="view view-nix" aria-label="Nix view">'
            '<p class="meta">Each generation is a real Nix build whose output references the '
            'previous one, so the store dependency tree is the timeline. Arrows point to '
            'dependencies. These paths are not persistent host GC roots.</p>'
            + render_tree(state, paths) + '<div class="graph">' + graph + '</div></section></div>' +
            '<p class="meta">NixOS logomark from the <a href="https://nixos.org/branding/">NixOS brand assets</a>, originally designed by Simon Frankau and revised by Tim Cuthbertson, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. This project is not affiliated with or endorsed by the NixOS project.</p>')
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
