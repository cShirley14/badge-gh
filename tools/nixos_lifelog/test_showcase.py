import re
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import showcase
import assemble_site


class ShowcaseTests(unittest.TestCase):
    def test_encounter_page_and_share_link(self):
        state = showcase.lifelog.initial_state()
        entry = showcase.lifelog.add_generation(state, "MET", "GH")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "site"
            showcase.render_site(state, {1: "/nix/store/example-lifelog-gen-1"},
                                 "https://example.com/lifelog/", target)
            content = (target / showcase.filename(entry)).read_text()
            self.assertIn("Generation 1", (target / "graph.svg").read_text())
            self.assertIn("/nix/store/example-lifelog-gen-1", content)
            self.assertIn("linkedin.com/sharing/share-offsite/", content)
            self.assertIn('href="https://www.linkedin.com/in/chantal-shirley-dartmouth14"', content)
            self.assertIn("immutable", content)
            self.assertIn('id="copy-draft"', content)
            self.assertIn('src="share.js"', content)
            self.assertTrue((target / "share.js").is_file())
            self.assertIn("https%3A%2F%2Fexample.com%2Flifelog%2Fgeneration-1-", content)
            self.assertIn("Sharing is optional", content)
            self.assertIn('aria-label="Site"', content)
            self.assertIn('>← All generations</a>', content)
            index = (target / "index.html").read_text()
            self.assertIn('aria-current="page">Generation graph</a>', index)
            self.assertIn('href="../" data-keep-encounter', index)
            self.assertIn('href="../learn.html" data-keep-encounter', index)
            with self.assertRaises(ValueError):
                showcase.render_site(state, {1: "/nix/store/example"}, "https://example.com", target)

    def test_requires_https(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                showcase.render_site(showcase.lifelog.initial_state(), {}, "http://example.com", Path(directory))

    def test_graph_shows_branch_dependencies(self):
        state = showcase.lifelog.initial_state()
        showcase.lifelog.add_generation(state, "MET", "CI")
        showcase.lifelog.add_generation(state, "SES", "NIX")
        showcase.lifelog.switch_generation(state, 1)
        third = showcase.lifelog.add_generation(state, "ORG", "GH")
        graph = showcase.render_graph(state)
        self.assertIn("Generation 2 depends on generation 1", graph)
        self.assertIn("Generation 3 depends on generation 1", graph)
        self.assertIn('href="%s"' % showcase.filename(third), graph)
        self.assertIn("Generation 3 · Organization: GH (current)", graph)

    def test_latest_card_and_tree_show_newest_first(self):
        state = showcase.lifelog.initial_state()
        for tag in ("AA", "BB", "CC", "DD"):
            showcase.lifelog.add_generation(state, "MET", tag)
        paths = {n: "/nix/store/%s-lifelog-gen-%d" % (str(n) * 32, n) for n in range(1, 5)}
        latest = showcase.render_latest(state, paths)
        self.assertLess(latest.index("Generation 4"), latest.index("Generation 3"))
        self.assertLess(latest.index("Generation 3"), latest.index("Generation 2"))
        self.assertNotIn("Generation 1 ·", latest)
        self.assertIn("+ 1 older generation", latest)
        self.assertIn("current · built on Generation 3", latest)
        tree = showcase.render_tree(state, paths)
        self.assertIn("nix-store --query --tree", tree)
        self.assertLess(tree.index("gen-4"), tree.index("└───" + paths[3]))
        graph = showcase.render_graph(state)
        y = {int(n): int(v) for v, n in re.findall(r'y="(\d+)"[^>]*>Generation (\d) ·', graph)}
        self.assertLess(y[4], y[1])  # newest drawn on top
        self.assertIn("No generations yet", showcase.render_latest(showcase.lifelog.initial_state(), {}))
    def test_empty_graph(self):
        self.assertIn("No generations yet", showcase.render_graph(showcase.lifelog.initial_state()))

    def test_synthetic_notice_on_all_pages(self):
        state = showcase.lifelog.initial_state()
        entry = showcase.lifelog.add_generation(state, "MET", "CI", "0123456789abcdef")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "site"
            showcase.render_site(state, {1: "/nix/store/example"}, "https://example.com/",
                                 target, synthetic=True)
            for name in ("index.html", showcase.filename(entry)):
                self.assertIn("Synthetic test data", (target / name).read_text())
            self.assertEqual(json.loads((target / "encounters.json").read_text()),
                             {"version": 1, "encounters": []})

    def test_published_encounter_index_excludes_legacy_entries(self):
        state = showcase.lifelog.initial_state()
        showcase.lifelog.add_generation(state, "MET", "CI")
        entry = showcase.lifelog.add_generation(state, "SES", "NIX", "0123456789abcdef")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "site"
            showcase.render_site(state, {1: "/nix/store/first", 2: "/nix/store/second"},
                                 "https://example.com/", target)
            self.assertEqual(json.loads((target / "encounters.json").read_text()), {
                "version": 1,
                "encounters": [{
                    "id": "0123456789abcdef", "generation": 2, "category": "SES",
                    "tag": "NIX", "page": showcase.filename(entry),
                }],
            })

    def test_assemble_complete_site_with_truthful_graph_label(self):
        state = showcase.lifelog.initial_state()
        showcase.lifelog.add_generation(state, "MET", "CI", "0123456789abcdef")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for synthetic in (False, True):
                preview = root / ("fixture-preview" if synthetic else "real-preview")
                output = root / ("fixture-site" if synthetic else "real-site")
                showcase.render_site(state, {1: "/nix/store/example"}, "https://example.com/",
                                     preview, synthetic=synthetic)
                assemble_site.assemble(preview, output, synthetic)
                homepage = (output / "index.html").read_text()
                self.assertEqual("synthetic test data" in homepage, synthetic)
                self.assertEqual("Nix-built graph of published generations" in homepage, not synthetic)
                self.assertTrue((output / "learn.html").is_file())
                self.assertFalse((output / "github-logo.png").exists())  # logo asset removed
                self.assertTrue((output / "share.js").is_file())
                self.assertTrue((output / "preview" / "encounters.json").is_file())
                with self.assertRaises(ValueError):
                    assemble_site.assemble(preview, output, synthetic)

    def test_assemble_rejects_incomplete_showcase(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "complete built showcase"):
                assemble_site.assemble(directory, Path(directory) / "site")

    def test_child_page_links_to_its_parent(self):
        state = showcase.lifelog.initial_state()
        parent = showcase.lifelog.add_generation(state, "MET", "CI")
        child = showcase.lifelog.add_generation(state, "SES", "NIX")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "site"
            showcase.render_site(state, {1: "/nix/store/first", 2: "/nix/store/second"},
                                 "https://example.com/", target)
            content = (target / showcase.filename(child)).read_text()
            self.assertIn('href="%s" data-keep-encounter>Generation 1</a>' %
                          showcase.filename(parent), content)

    def test_build_rejects_missing_parent_reference(self):
        state = showcase.lifelog.initial_state()
        showcase.lifelog.add_generation(state, "MET", "CI")
        showcase.lifelog.add_generation(state, "SES", "NIX")
        outputs = ["/nix/store/first\n", "/nix/store/second\n", ""]
        results = [SimpleNamespace(stdout=output) for output in outputs]
        with patch.object(showcase.shutil, "which", return_value="/usr/bin/nix"), \
             patch.object(showcase.subprocess, "run", side_effect=results):
            with self.assertRaisesRegex(RuntimeError, "does not reference its parent"):
                showcase.build(state)


if __name__ == "__main__":
    unittest.main()
