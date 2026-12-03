"""Exercise multi-account attribution without credentials or network access."""

import json
from unittest import TestCase
from unittest.mock import patch

from wrapped.collect import collect


class CollectionTest(TestCase):
    def test_shared_repository_fork_and_author_local_year(self):
        def run(args, env, hint):
            if args[:3] == ["gh", "auth", "status"]:
                return json.dumps(
                    {"hosts": {"github.com": [{"login": "a"}, {"login": "b"}]}}
                )
            if args[:3] == ["gh", "auth", "token"]:
                return args[-1]
            if "rev-list" in args:
                return (
                    "shared\thidden@example.org\t2026-01-01T00:01:00+07:00\n"
                    "old\thidden@example.org\t2025-12-31T23:59:00+07:00\n"
                    "foreign\tother@example.org\t2026-02-10T00:00:00Z"
                )
            self.assertIn("--bare", args)
            return ""

        def api(host, env, path, paged=False):
            login = env["GH_TOKEN"]
            if path == "user":
                return {"id": ord(login), "login": login}
            if path.startswith("user/repos"):
                repos = [{"id": 1, "private": True, "full_name": "org/project"}]
                if login == "a":
                    repos.append({"id": 2, "private": False, "full_name": "a/fork"})
                return repos
            if path.endswith("/languages"):
                return {"Python": 100}
            return {"author": {"login": "b"} if path.endswith("/shared") else None}

        with patch("wrapped.collect.run", run), patch("wrapped.collect.api", api):
            result = collect(2026, [])
        self.assertEqual(result["scanned"], 2)
        self.assertEqual([c["sha"] for c in result["commits"]], ["shared"])
        self.assertEqual(len(result["commits"][0]["repositories"]), 2)
