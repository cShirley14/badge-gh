# NixOS Lifelog host showcase

This tool turns an explicitly exported badge state into real Nix derivations
and static, shareable encounter pages. It does not upload data or authenticate
to GitHub. All tags in the output are public if you publish the output.

The root `flake.nix` pins Nixpkgs to a Git revision and exports `gen-N` for
each recorded generation, `default` for the current generation, `badge-app`,
and a Python development shell. Each generation's output embeds its parent's
store path, so `nix-store -q --tree <path>` can show the dependency chain.
Before generating the graph, the tool checks every child output's actual Nix
store references for its parent's output and fails if a reference is missing.
These outputs are not Nix profile generations or durable GC roots. Their
paths may disappear when the build host collects its store.

To build a showcase on a machine with Nix and flakes enabled:

1. Export `/state/nixos_lifelog.json` from the badge. A phone-assisted export
   and GitHub publishing flow has not been implemented.
2. Obtain consent before making encounter tags public.
3. Run:

   ```sh
   python3 tools/nixos_lifelog/showcase.py \
     --state /path/to/nixos_lifelog.json \
     --base-url https://example.com/lifelog/ \
     --output /path/to/empty-site-directory --confirm-public
   ```

The output directory must be empty, preventing old encounter pages from
accidentally being republished. Deploy its contents to an HTTPS static host.
The encounter page links to LinkedIn's share dialog and the project; the
visitor chooses whether to post. LinkedIn determines the final link preview.
The output also includes `encounters.json`, a public index of built generations
with encounter IDs, intended for a future QR-to-build lookup. Entries without an
ID are omitted, and synthetic builds produce an empty index. The index is not
proof of identity or authorization. The keepsake page checks this index for an
exact match and links to the Nix-built page when one is present. It reports an
unavailable lookup rather than assuming a build occurred.

`keepsake/index.html` is the generic immediate-scan page, separate from the
Nix-built showcase; `keepsake/learn.html` is its linked Nix and AI explainer.
The badge encodes a generation number, tag, and encounter
ID in the QR link's fragment; the page displays those values in the browser.
Anyone holding the link can read them. Scanning does not publish a tag to
GitHub, and the page does not claim that a real Nix build or sync has occurred.
Deploy both pages and `keepsake/nixos-logomark.svg` to the root of
`cshirley14/badge-gh` with GitHub Pages enabled before using the badge's
keepsake links. Generation IDs are identifiers, not secrets
or proof of authenticity.

`nixos-lifelog-generations.json` at the repository root is an empty example
for direct flake evaluation. The showcase command stages the exported state
in a temporary flake instead, without editing that example. The command uses
`nix build --no-link`; it does not run garbage collection or create GC roots.
Nix may need network access to fetch the pinned input on its first run.

`nix-build.yml` is the source for the public showcase repository's
`.github/workflows/nix-build.yml`. It builds only the synthetic `ci-state.json`
fixture, checks that the second store path references the first, and uploads a
short-lived preview artifact with a generation dependency graph. The public
README and keepsake page can show a separately published copy of that synthetic
graph. The workflow does not publish encounter data or connect badge sync to
GitHub Pages.

`nix-public-build.yml` is the source for the public repository's
`.github/workflows/nix-public-build.yml`. A push to `published/lifelog.json`
builds that already-public state and assembles the full website as a workflow
artifact. It also attempts to deploy that site to GitHub Pages; a repository
administrator must first change the Pages publishing source to GitHub Actions.
Only commit that file after obtaining consent to publish every included tag;
committing it makes the state public before the build runs. The workflow does
not upload badge state. For a safe check, run it manually with `test_fixture`
enabled: it builds a synthetic site artifact and skips deployment entirely.
After the administrator enables GitHub Actions as the Pages source, selecting
both `test_fixture` and `deploy_fixture` tests deployment with synthetic data.
`deploy_fixture` alone is rejected.
The repository README still shows the separately committed synthetic graph and
must be updated when a real graph is published. Removing a tag from a later
site does not erase it from public Git history, caches, or previous artifacts.
