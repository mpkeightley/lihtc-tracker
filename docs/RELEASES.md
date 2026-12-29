# Releasing LIHTC Tracker

Ask Codex to prepare the next version, for example “Prepare v1.2.0 for review.” Choose a new middle number for a feature, a new last number for a fix, or a new first number for a change that breaks existing uses. An ordinary website update or data refresh can go live without a new software version.

## What to review

1. Open the release pull request. Check the number, the proposed release date and the summary of changes since the previous tag. The tag identifies the exact code for a version.
2. Check that the notes describe what users can do and any changes to saved links, exports or data definitions. The first draft uses change titles. Edit the entry in [CHANGELOG.md](../CHANGELOG.md) before merging if needed. If more work has landed on the main branch, include it in the review.
3. Only the repository owner should merge the proposal. Merging authorizes publication. Closing it without merging leaves the release unpublished.
4. Check [GitHub Releases](https://github.com/mpkeightley/lihtc-tracker/releases) and [Data Notes](https://lihtc-tracker.mpk-insights.workers.dev/data-notes.html#software-version). Cloudflare updates the website independently and may finish before GitHub publishes. The date in the citation is the proposed release date. GitHub records the actual publication time separately.

## Preparing the proposal

From the project folder on an up-to-date `main` branch, use Python 3.12, Git and the signed-in GitHub CLI. For a Codex-assisted proposal, run this command with the desired version.

```text
python release.py prepare 1.2.0 --open-pr --codex
```

Omit `--codex` for work prepared without Codex. The command checks the last published version, creates a branch named `release/v1.2.0`, prepares the change list and updates the citation and Data Notes. It commits those three files and opens a pull request. Without `--open-pr` it only edits those files locally. The software date is independent of the years covered by HUD and credit authority data.

## Publication and recovery

The [tracker checks](https://github.com/mpkeightley/lihtc-tracker/actions/workflows/checks.yml) run on the merged code. After they pass, the publication step looks for the owner’s merge of the matching release branch from this repository into `main`. It uses that exact revision and the newest changelog entry. Ordinary merges, direct edits and manual workflow runs do not authorize a release.

If the website version changes but the release is missing, open the **push** run for that merge and inspect the failed step. For a temporary failure, the owner can rerun the failed jobs on that same run. An already published version at the same revision is safe to retry. If a tag already exists elsewhere or the preceding release differs, investigate before proceeding. Do not move an existing public tag.
