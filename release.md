# Release Guide

This guide describes steps to publish a new version and create a GitHub release.

## Prepare
- Ensure tests and basic manual checks pass across Windows and Ubuntu.
- Update `README.md` and docs to reflect changes.

## Version Bump
- Edit `pyproject.toml` and increment `version` (semantic versioning).

## Changelog
- Summarize notable changes since the last release: features, fixes, docs.

## Tag & GitHub Release
- Commit all changes.
- Create an annotated tag: `git tag -a vX.Y.Z -m "Release vX.Y.Z"`
- Push tags: `git push --tags`
- Create a GitHub Release for `vX.Y.Z` and attach notes.

## (Optional) PyPI
- Build: `python -m build`
- Upload: `python -m twine upload dist/*`

## Post-Release
- Verify installation via `pip install aws-whisper` (if published).
- Announce changes and update issues/PRs.

