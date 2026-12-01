# Project history and archives

Keep current behavior in the root README and design documents. This directory
holds selected evidence and pointers to older material, not a second set of setup
instructions. Git preserves code history; the external archive preserves bulky
design iterations and private recovery material.

See the [2026-12-01 cleanup record](repository-cleanup-2026-12-01.md) for changes
and validation.

## Selected references

- [Original timber cellar](../../assets/design/mockups/lab10-auction-cellars-20261201/01-timber-cellar.png)
  and [shadowy cellar direction](../../assets/design/mockups/lab10-auction-cellars-20261201/05-shadowy-cellar-no-ui.png).
- [Selected audience composition, mockup 19](../../assets/design/mockups/lab10-auction-cellars-20261201/19-fuller-row-subtle.png).
- [Lantern and brazier placement study, mockup 22](../../assets/design/mockups/lab10-auction-cellars-20261201/22-lighting-source-study.png).
- [Entrance storyboard](../../assets/design/mockups/lab10-entry-20261201/04-entry-transition.png),
  [centered dialogue](../../assets/design/mockups/lab10-entry-20261201/10-centered-dialogue-choices.png)
  and [toolbar concept](../../assets/design/mockups/lab10-entry-20261201/12-toolbar-chat-product-area.png).
- [Name-entry browser screenshot](screenshots/auction-name-1366.png) and
  [aligned shutter browser screenshot](screenshots/shutter-aligned-bands.png).
- [Clean ear source](../../assets/design/references/elf-ear.png) and
  [crossed-axe emblem reference](../../assets/design/references/gruk-crossed-axes-reference.png).

The screenshots show historical interface states. Concept art is not proof of
implemented behavior. See [Lab 10](../auction-plan.md) for current scope
and validation, and the asset prompt logs for generation details.

## External archive

The user-selected archive root is `Z:\backup\grukdemo`. The cleanup collection is
`2026-12-01-repo-cleanup/`, organized as follows:

| Subfolder | Contents |
| --- | --- |
| `artwork/` | Superseded signs, shutter hardware, lanterns and cellar concepts |
| `design/lab10-entry-concepts/` | Earlier entry concepts, prompts and review galleries |
| `diagnostics/` | Retired screenshots and a historical design-document snapshot |
| `deployment/` | The old deployment archive; not the current release source |
| `private/backups/` | Two retained SQL backup files |
| `private/config-and-snapshots/` | Private diagnostic environment/data files and host record |
| `private/retired-operations/` | One-off provisioning/check scripts and the old test log |
| `cleanup-tools/` | Cleanup helpers and a separate validation receipt |

All 100 transferred files were checked with SHA-256 before their workspace copies
were removed. The archive's `manifest.json` records every source, destination, size
and checksum. [The public artifact map](artifact-locations-2026-12-01.json) records
artwork locations without copying private-file checksums or contents into Git.
Copy verification is not a fresh SQL restore test; historical recovery checks are
described in [hosting](../hosting.md). Old operation scripts are retained as history,
not supported commands to run against the live system.

Do not copy the private archive into Git, `static/`, a deployment image or the
submission ZIP. The running app does not require the Z: drive. When recovering a
design file, use the manifest to locate it and compare its SHA-256 before use.

## Retention rules

- Retain original assignment instructions and rubrics when supplied; keep them distinct from project notes.
- Retain selected final screenshots, major design alternatives, prompts and reasons
  for decisions. Archive routine iterations externally.
- Keep runtime artwork in `static/`; put reusable design sources in `assets/design/references/`.
- Keep `tmp/` disposable. Promote useful evidence or archive private material before
  clearing it; never treat temporary-file age alone as permission to delete backups.
- Promote a diagnostic script to `scripts/` only after reviewing credentials,
  configuration and destructive behavior. Existing test coverage supersedes the
  archived one-off checks; none were promoted during this cleanup.
