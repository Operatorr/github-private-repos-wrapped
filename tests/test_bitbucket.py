from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from wrapped.bitbucket import collect_bitbucket, merge


class BitbucketTest(TestCase):
    def test_shared_repo_matches_both_accounts_and_merges_mirrored_sha(self):
        def pages(path, auth, fields):
            if path == "user/workspaces":
                return [{"workspace": {"slug": "team"}}]
            if path == "repositories/team":
                return [
                    {"uuid": "repo-id", "full_name": "team/project", "is_private": True}
                ]
            return [
                {
                    "hash": sha,
                    "date": "2026-03-02",
                    "author": {"user": {"uuid": uuid}, "raw": email},
                }
                for sha, uuid, email in [
                    ("shared", "first", ""),
                    ("work", "second", ""),
                    ("alias", "", "A <alias@example.org>"),
                    ("unrelated", "third", ""),
                ]
            ]

        with TemporaryDirectory() as tmp:
            env = Path(tmp) / "accounts.env"
            env.write_text(
                "BITBUCKET_A_EMAIL=a@example.org\nBITBUCKET_A_TOKEN=test\nBITBUCKET_B_EMAIL=b@example.org\nBITBUCKET_B_TOKEN=test\n"
            )
            with (
                patch("wrapped.bitbucket.pages", pages),
                patch(
                    "wrapped.bitbucket.request",
                    side_effect=[{"uuid": "first"}, {"uuid": "second"}],
                ),
            ):
                part = collect_bitbucket(2026, env, ["alias@example.org"])
        self.assertEqual(part["scanned"], 1)
        snapshot = {
            "commits": [
                {
                    "sha": "shared",
                    "date": "2026-03-02",
                    "repositories": ["github.com/a/project"],
                }
            ],
            "accounts": [],
            "repositories": [],
            "scanned": 1,
        }
        merge(snapshot, part)
        self.assertEqual(
            {c["sha"] for c in snapshot["commits"]}, {"shared", "work", "alias"}
        )
        shared = next(c for c in snapshot["commits"] if c["sha"] == "shared")
        self.assertEqual(len(shared["repositories"]), 2)
