# English localization

## Coverage

The 2026-11-30 English pass covers first-party documentation, source comments,
CLI messages, configuration comments, web labels and page-language declarations
across the main project, training workbench, hardware tools and Cubie A7Z port.
It also renames 124 files, including files beneath renamed directories, and
updates their local references. The former translated-language root documents
are now `README.reference.md`, `BOM.reference.md` and `BUILD-LOG.reference.md`;
the primary English documents remain the entry points.

Upstream project names, authors, licenses, technical identifiers, register values,
model identifiers and external download locations are not replaced with invented
alternatives. External URLs containing non-English identifiers use equivalent
UTF-8 percent encoding so they continue to address the original resources.
Three pre-existing links to unavailable local/private notes were converted to
plain citations explicitly marked as not included in this repository.

Bulk historical prose and comments are **draft, machine-assisted translations**,
not a line-by-line technical certification. Attribution and the root licensing
summary were edited separately for clarity without changing their license
boundaries. Check historical hardware instructions against their source revision
and the current English setup guides before using them on a physical robot.

## Deliberately preserved originals

This is not a claim that every binary or every supported input language is now
English. These exceptions preserve compatibility, provenance and original data:

| Material | Why it is preserved |
|---|---|
| Chinese speech-input phrases, recognition patterns, upstream refusal-message matches and related fixtures in `software/duck-echo/` | The installed speech model and robot runtime still use these inputs/contracts. Replacing them would disable recognition or alter safety decisions. The 316 reviewed string tokens in ten files are allowlisted by exact token hash, not by a blanket file exclusion. Comments and docstrings are translated. |
| `software/studio/deps/` and `software/studio/web/vendor/` | Original third-party distributions, including Unicode/IDNA tables and package metadata. Unicode characters in a lookup table are functional data, not UI prose. |
| `docs/upstream-status.json` | Captured upstream source data. The check pins the original content hash rather than silently rewriting source records. |
| Context and removed lines in `.patch` files | They must continue to match the original upstream source. Added text is checked normally. |
| Original PDF manuals, spreadsheets, CAD/binary files, archives, images and videos | Filenames and links are localized, but embedded text and visuals are not reauthored. Original binary bytes are unchanged. Some of these resources remain in Chinese. |

An English voice-recognition model migration, translation of spreadsheet cells
and PDF content, and replacement of text embedded in screenshots/diagrams are
**not included** in this pass. These require separate content or runtime work;
renaming those assets does not translate their contents.

## Site media cleanup

The main and reference READMEs no longer contain upstream community invitations,
payment QRs, creator-profile QRs or Chinese-language tutorial listings. The ten
associated QR image assets were deleted, and documentation links to the removed
sections were removed. Creator attribution and licensing remain in place.
Demonstration GIFs and MP4s are unchanged. No downloaded replacement videos,
English subtitles or dubbing are supplied by this cleanup.

This removes promotional media, not functional language support or hardware
resources: the compatibility exceptions above and original technical manuals,
CAD files and spreadsheets still apply. The earlier binary-preservation statement
describes the translation pass; the ten QR deletions are a subsequent cleanup.

## Preventing regressions

Run from the repository root:

```sh
python3 scripts/check_localization.py
python3 -m unittest discover -s scripts/tests
```

The guard checks tracked and non-ignored new files, including filenames and
Chinese page-language declarations. It rejects new untranslated Han text outside
reviewed exceptions. `scripts/localization-exceptions.json` records the exact
speech tokens and source snapshot hash. Review compatibility before updating
that policy; do not add broad first-party directory exclusions.

## Validation

- Localization guard and its ten regression tests pass.
- All 1,164 previously valid local file links checked during the migration
  still resolve. Existing unavailable external/local records are not presented
  as newly supplied files.
- Changed Python, JavaScript, shell sources and executable inline scripts were
  syntax-checked. Register/model numeric data and binary originals were checked
  separately for unintended changes.
- Training Studio: 93 tests (3 skipped); JavaScript state: 26 tests;
  updater: 35 tests (11 skipped); A7Z installation: 43 tests;
  A7Z provisioning: 18 tests. These suites pass.
- Across all nine compared suites, no new failures were introduced relative to
  the original revision. The guard's ten additional regression tests also pass.
- Image-builder, servo-tool, audio and A7Z browser-contract suites already have
  host/dependency or fixture failures in the original revision. These are not
  evidence of a successful Linux image build, browser session or hardware test.
  No physical robot validation was performed for this text-only migration.
