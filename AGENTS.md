# Project Instructions

## Design References

- Read [Lab 10 Design Decisions](docs/lab10-design-decisions.md) for the current milestones and scope. Its explicit changes supersede historical Lab 7/8 restrictions.
- Read [Lab 8 Design Decisions](docs/lab8-design-decisions.md) before implementing project changes. Follow its scope, architecture and selected visual direction.
- Use [Lab 7 Design Decisions](docs/lab7-design-decisions.md) for the existing database access, cart and order-handling conventions carried forward into Lab 8. Where Lab 8 explicitly updates a decision, use the Lab 8 version.
- Use [Lab 8 Shop Content](docs/lab8-shop-content.md) for character details, quotes, catalogue ideas and asset notes. Respect items marked as drafts.

## README Style and Scope

- Keep the root README a concise guide to the project's current state: setup, demo credentials, available features, a short walkthrough, useful commands and links to supporting documentation.
- Write in the present tense. Revise existing descriptions when behavior changes instead of appending a running history.
- Do not put changelog entries, migration-by-migration narratives, commit hashes, retired commands, legacy recovery instructions or implementation chronology in the README. Keep relevant history and technical rationale in the design documents or Git history.
- Preserve the information a TA needs to run and test the project without changing code. State current limitations briefly and link to design documents for future plans.

## Image Asset Provenance

- The `static/images/` entry in `docs/PROVENANCE.md` covers AI-generated artwork in that folder and its subfolders.
- Keep the website image provenance entry as a general statement about the AI tool, purpose and validation. Do not list every asset or expand the entry whenever an image is added.
- Record individual asset filenames, prompts and any asset-specific validation notes in `docs/lab8-asset-prompts.json` or equivalent lab file. Update the general provenance entry only when the source, tool or overall process changes.
- Record any externally sourced or manually created images separately rather than including them under the AI-generated credit.
