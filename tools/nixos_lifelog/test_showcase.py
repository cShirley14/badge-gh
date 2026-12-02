import tempfile
import unittest
from pathlib import Path

import showcase


class ShowcaseTests(unittest.TestCase):
    def test_encounter_page_and_share_link(self):
        state = showcase.lifelog.initial_state()
        entry = showcase.lifelog.add_generation(state, "MET", "GH")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "site"
            showcase.render_site(state, {1: "/nix/store/example-lifelog-gen-1"},
                                 "https://example.com/lifelog/", target)
            content = (target / showcase.filename(entry)).read_text()
            self.assertIn("/nix/store/example-lifelog-gen-1", content)
            self.assertIn("linkedin.com/sharing/share-offsite/", content)
            self.assertIn("https%3A%2F%2Fexample.com%2Flifelog%2Fgeneration-1-", content)
            self.assertIn("Sharing is optional", content)
            with self.assertRaises(ValueError):
                showcase.render_site(state, {1: "/nix/store/example"}, "https://example.com", target)

    def test_requires_https(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                showcase.render_site(showcase.lifelog.initial_state(), {}, "http://example.com", Path(directory))


if __name__ == "__main__":
    unittest.main()
