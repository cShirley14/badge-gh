# NixOS Lifelog

![Synthetic test graph: generation 2 depends on generation 1](preview/graph.svg)

An encounter timeline for the GitHub Universe badge, inspired by Nix generations.

## What it does

- **Record:** Save a person, organization, session, or swag/coffee tag and share an immediate QR keepsake.
- **Explore:** Browse the timeline, switch generations, and branch from an earlier one.
- **Collect:** Preview simulated garbage collection, then confirm before removing entries.
- **Discover:** Explore a Nix-built dependency graph and learn how Nix relates to AI.
- **Share:** Open an optional LinkedIn share dialog from a built generation page.

The badge's profile operations are simulations. The current public graph uses
synthetic test data; phone-assisted sync and builds of real encounters are not
connected yet.

The graph contains synthetic test data, not badge encounters. Its generations were built by Nix;
the arrow points from the child output to the previous output it references.
[Explore the graph and its store paths](https://cshirley14.github.io/badge-gh/preview/).
Store paths are not durable GC roots and may be collected on the build host.

The [keepsake page](https://cshirley14.github.io/badge-gh/) shows an encounter
from a badge QR immediately. Badge-to-GitHub sync and real builds of personal
encounters are not connected yet. Encounter tags must not be published without
consent.
