# NixOS Lifelog

An encounter timeline for the GitHub Universe badge, inspired by Nix generations.

## Nix dependency graph

![Synthetic test graph: generation 2 depends on generation 1](preview/graph.svg)

This graph contains synthetic test data, not badge encounters. Its generations were built by Nix;
the arrow points from the child output to the previous output it references.
[Explore the graph and its store paths](https://cshirley14.github.io/badge-gh/preview/).
Store paths are not durable GC roots and may be collected on the build host.

The [keepsake page](https://cshirley14.github.io/badge-gh/) shows an encounter
from a badge QR immediately. Badge-to-GitHub sync and real builds of personal
encounters are not connected yet. Encounter tags must not be published without
consent.
