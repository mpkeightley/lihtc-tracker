"""Exercise release preparation and publication without writing to GitHub."""

import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import release


class PreparationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for name in ("LOG", "CITATION", "PAGE"):
            path = Path(temp.name) / getattr(release, name).name
            self.enterContext(patch.object(release, name, path))
        release.LOG.write_text("# Release history\n\n## v1.0.0 — December 26, 2026\n\nFirst.\n", encoding="utf-8")
        release.CITATION.write_text('cff-version: 1.2.0\nversion: "1.0.0"\ndate-released: 2026-12-26\n')
        release.PAGE.write_text('<p>Version 1.0.0 · <time datetime="2026-12">December 2026</time></p>\nHUD 2027',
                                encoding="utf-8")

    @patch("release.run")
    def test_prepare(self, run):
        run.return_value = "Merge pull request #1 from owner/branch\0New map\n\0\nFix tabs\0\0"
        release.prepare("1.1.0", False, False)
        run.assert_called_once()
        self.assertEqual(release.check("release/v1.1.0"),
                         ("1.1.0", date.today(), "- New map\n- Fix tabs", "1.0.0"))
        self.assertIn("HUD 2027", release.PAGE.read_text(encoding="utf-8"))
        self.assertIn("cff-version: 1.2.0", release.CITATION.read_text())
        self.assertIn("First.", release.LOG.read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            release.check("release/v1.2.0")

    def test_stale_files(self):
        for file in (release.CITATION, release.PAGE):
            old = file.read_text(encoding="utf-8")
            file.write_text(old.replace("1.0.0", "1.0.1"), encoding="utf-8")
            with self.assertRaises(ValueError):
                release.check()
            file.write_text(old, encoding="utf-8")

    def test_invalid_or_older_versions(self):
        for version in ("1.0.0", "0.9.9", "1.0", "1.2.0-rc", "1.01.0"):
            with self.assertRaises(ValueError):
                release.prepare(version, False, False)

    @patch("release.run")
    @patch("release.api")
    def test_proposal_stops_at_pull_request(self, api, run):
        api.return_value = {"tag_name": "v1.0.0"}
        run.side_effect = [f"https://github.com/{release.REPO}.git",
                           "", "main", "abc", "abc", "", "New map\0\0", "", "", "",
                           "Title\n\nCo-authored-by: Codex <codex@openai.com>", "", "URL"]
        release.prepare("1.1.0", True, True)
        self.assertIn("release/v1.1.0", run.call_args.args)
        self.assertEqual(run.call_args.args[:3], ("gh", "pr", "create"))
        self.assertIn("Codex", run.call_args.kwargs["stdin"])
        api.assert_called_once_with("releases/latest")


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, GITHUB_REPOSITORY=release.REPO,
                                     GITHUB_EVENT_NAME="push", GITHUB_REF="refs/heads/main",
                                     GITHUB_ACTOR="mpkeightley", GITHUB_TRIGGERING_ACTOR="mpkeightley",
                                     GITHUB_SHA="merged"))
        self.enterContext(patch("release.run", return_value="merged"))
        self.enterContext(patch("release.check", return_value=(
            "1.1.0", date(2026, 12, 29), "New map", "1.0.0")))
        self.pr = {"number": 4, "merge_commit_sha": "merged", "merged_at": "today",
                   "merged_by": {"login": "mpkeightley"}, "base": {"ref": "main"},
                   "head": {"ref": "release/v1.1.0", "repo": {"full_name": release.REPO}}}
        self.responses = {
            "commits/merged/pulls": [self.pr], "pulls/4": self.pr,
            "releases/latest": {"tag_name": "v1.0.0"}, "git/matching-refs/tags/v1.1.0": [],
            "releases": {"draft": False, "html_url": "URL"}, "commits/v1.1.0": {"sha": "merged"},
        }
        self.api = self.enterContext(patch("release.api", side_effect=lambda key, *args: self.responses[key]))

    def writes(self):
        return [call.args for call in self.api.call_args_list if call.args[0] == "releases"]

    def test_owner_merge_publishes_exact_revision_once(self):
        release.publish()
        self.responses["releases/latest"]["tag_name"] = "v1.1.0"
        release.publish()
        self.assertEqual(self.writes(), [("releases", "-f", "tag_name=v1.1.0", "-f",
                         "target_commitish=merged", "-f", "name=Release 1.1.0 (2026-12-29)",
                         "-f", "body=New map")])

    def test_unrelated_push_or_unapproved_proposal(self):
        for change in ({"merged_at": None}, {"merge_commit_sha": "elsewhere"},
                       {"head": {"ref": "ordinary"}}, {"head": {"ref": "release/v1.1.0", "repo": None}}):
            with patch.dict(self.pr, change):
                release.publish()
        self.responses["commits/merged/pulls"] = []
        release.publish()
        self.assertEqual(self.writes(), [])

    def test_wrong_event_or_actor(self):
        for key in ("GITHUB_ACTOR", "GITHUB_TRIGGERING_ACTOR", "GITHUB_REPOSITORY",
                    "GITHUB_EVENT_NAME", "GITHUB_REF"):
            with patch.dict(os.environ, {key: "other"}), self.assertRaises(ValueError):
                release.publish()
        self.api.assert_not_called()

    def test_conflict_or_other_merger(self):
        for target, change in ((self.pr, {"merged_by": {"login": "other"}}),
                               (self.responses, {"releases/latest": {"tag_name": "v1.0.1"}}),
                               (self.responses, {"git/matching-refs/tags/v1.1.0": [{"ref": "refs/tags/v1.1.0"}]})):
            with patch.dict(target, change), self.assertRaises(ValueError):
                release.publish()
        self.assertEqual(self.writes(), [])
