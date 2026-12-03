# NixOS Lifelog

[![Latest NixOS Lifelog generations, newest first](https://cshirley14.github.io/badge-gh/preview/latest.svg)](https://cshirley14.github.io/badge-gh/preview/)

An encounter timeline for the GitHub Universe badge, inspired by Nix generations.
Every encounter becomes a new generation, built by Nix on top of the one before.
**[See the full generation graph](https://cshirley14.github.io/badge-gh/preview/)**,
newest first, with a Nix view (`nix-store --query --tree`) for the curious.

## What it does

- **Record:** Save a person, organization, session, or swag/coffee tag and share an immediate QR keepsake.
- **Explore:** Browse the timeline, roll back to an earlier generation, and branch from it.
- **Collect and delete:** Garbage-collect unused generations, or delete the current one, after confirming.
- **Publish:** Send consented encounters to this repository over Wi-Fi (or USB-C with a laptop).
  Each publish triggers a real Nix build and updates the graph above.
- **Share:** Open an optional LinkedIn share dialog from a built generation page.

## How publishing works

The badge signs in with GitHub's device flow, shows every encounter for review,
and publishes only after you hold Confirm. Each publish adds a new file under
`published/batches/`, so history only grows: the badge keeps its latest 30
encounters, and GitHub keeps them all. The
[Build published Lifelog](.github/workflows/nix-public-build.yml) workflow
merges every batch, builds each generation with Nix (each output references its
parent's store path), and deploys the site. The profile operations on the badge itself (rollback,
garbage collection) are simulations of Nix's, not store operations.

Encounter tags are public once published. Publish only with each person's consent.
Removing a tag later does not erase it from Git history or caches.

The [keepsake page](https://cshirley14.github.io/badge-gh/) shows an encounter
from a badge QR immediately. Store paths are not durable GC roots and may be
collected on the build host. App details: [badge/apps/nixos_lifelog](badge/apps/nixos_lifelog/README.md).
