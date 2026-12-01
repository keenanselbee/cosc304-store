# Repository cleanup — 2026-12-01

The existing work was checkpointed before reorganization, separating account and
hosting changes, generated artwork, room implementation, and validation notes.
The cleanup preserves runtime behavior, schema migrations, security controls and
the separate local/production Compose configurations.

## Organization

- Selected design stages, original prompt records and two historical browser
  captures remain in the repository. Design sources now live outside `static/`.
- Superseded artwork, diagnostic files, old deployment material and both SQL
  backups moved to `Z:\backup\grukdemo\2026-12-01-repo-cleanup`. The initial
  transfer contains 100 files (approximately 215 MB); each copy was SHA-256
  verified before removing its workspace source. The collection also retains
  the cleanup helpers and validation receipt separately in `cleanup-tools/`.
- [History](README.md) explains the archive groups and retention rules.
  [Course references](../course/README.md) reserves a clear home for original
  instructions and rubrics; no original handouts were found in `tmp/`.
- The [public location map](artifact-locations-2026-12-01.json) connects historical
  artwork filenames to their current locations. Asset logs retain original
  prompts and filenames, with archive/current-location annotations.
- `.dockerignore` excludes history, design sources, tests and development tools.
  Setup code, SQL schema, templates and active assets remain packaged.
- `tests/test_theme.py` is now `tests/test_catalogue.py`; its checks are unchanged.

Current documentation distinguishes the locally implemented atmospheric room
from the recorded public release. Previously successful HTTPS endpoint checks
used a resolved address with hostname/TLS verification; ordinary DNS access and
an audiovisual browser review remain separate follow-up checks.

## Validation

- The full 100-test suite completed successfully in a new `test_cleanup_*`
  database. Docker recorded exit code 0 for the runner, including its cleanup;
  a follow-up query confirmed no cleanup-test database remained. The working
  store was not reset.
- `gruk-cleanup-check:20261201` built successfully. An isolated container, with
  no checkout mount, verified exclusions, required runtime/setup/schema files,
  all 16 product pictures, the auction entrance guard, accepted room rendering
  and active image/CSS/JavaScript responses.
- Browser checks loaded the current room and shop assets after archival.
- JSON parsing, repository whitespace checks and staged private-value checks
  were completed before committing.

Checksum verification establishes that archive copies match their sources. It
does not constitute a new SQL restore test; prior recovery testing is described
in [hosting](../hosting.md). No public push or deployment was performed.
