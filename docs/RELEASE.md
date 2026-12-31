# Native release lifecycle

<!-- Moved verbatim from AGENTS.md; AGENTS.md links here. -->

Source of truth: [`.github/workflows/release.yml`](../.github/workflows/release.yml) + [`scripts/semver.py`](../scripts/semver.py). Do not invent a second process.

Run **Release binaries** manually on `main` for an authorized native release.
An ordinary `main` push starts CI and the [hosted delivery path](HOSTED/operations.md#automatic-delivery-and-recovery),
not a version bump. Commit subjects do not select a deployment path.

Do not dispatch a native release during a hosted rollout. The version job pushes
a new commit, and KCD accepts an image only for the current `main` tip. The
release bot's own push is not a new hosted release. A subsequent ordinary push
runs the hosted checks again.

| Step | Job | What happens |
|------|-----|----------------|
| 1 | `test` | `pip install -e .` then `PYTHONPATH=src python -m unittest discover -s tests -v` |
| 2 | `version` | `python scripts/semver.py next` then `apply` (writes `__version__` **and** skill frontmatter `version:`); commit `chore: release vX.Y.Z`; `git tag vX.Y.Z`; push tag + commit |
| 3 | `zipapp` + `freeze` (parallel) | Checkout **the tag**, not the triggering SHA. Zipapp + PyInstaller onefile. Pip cache keyed by `requirements-freeze.txt` |
| 4 | `publish` | `gh release create "$TAG" artifacts --verify-tag --latest`. Tag already exists; do **not** pass `--target $TAG` (GitHub 422: `target_commitish` must be a branch or SHA) |

**Version**

| Fact | Value |
|------|--------|
| Single source | `src/research_cli/__init__.py` `__version__` |
| Package metadata | `pyproject.toml` `dynamic = ["version"]` → `attr = research_cli.__version__` |
| Tags | `vMAJOR.MINOR.PATCH` only (`r-*` leftovers are not SemVer) |
| `feat:` | minor |
| `fix:` / `chore:` / `docs:` / other | patch |
| `type!:` or `BREAKING CHANGE:` | major; on 0.x that is still a minor |
| No `v*` tag yet | inspect HEAD only; base is the file version |
| HEAD already at `vX.Y.Z` | no bump |
| Preview | `python scripts/semver.py next` |

**Artifacts** (self-update `asset_name()` must match): `research-cli-Darwin-arm64`, `research-cli-Linux-x86_64`, `research-cli-Linux-aarch64`, `research-cli-Windows-x86_64.exe`, `research-cli.pyz`. No Intel Mac binary (macos-13 retired; zipapp). macOS arm64 freezes on `macos-15` (macos-14 retired). Frozen/zipapp clients check `/releases/latest` after each ordinary command and install only newer versions in the background. Local feedback previews never launch an updater.

CI ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)) tests 3.11/3.12 and does **not** bump or publish.
