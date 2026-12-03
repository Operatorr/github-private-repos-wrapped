"""Collect branch history without checking out source files."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def run(args, env, hint):
    proc = subprocess.run(args, env=env, capture_output=True, check=False)
    if proc.returncode:
        # Credentials and private remote URLs must never enter diagnostics.
        raise RuntimeError(hint)
    return proc.stdout.decode("utf-8", errors="replace").strip()


def api(host, env, endpoint, paged=False):
    args = ["gh", "api", "--hostname", host, endpoint]
    if paged:
        args.extend(["--paginate", "--slurp"])
    result = json.loads(
        run(
            args,
            env,
            f"GitHub request failed for {endpoint} on {host}. Check access and rate limits.",
        )
    )
    return [item for page in result for item in page] if paged else result


def collect(year, aliases, access_only=()):
    base = os.environ.copy()
    for key in (
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "GH_ENTERPRISE_TOKEN",
        "GITHUB_ENTERPRISE_TOKEN",
        "GH_DEBUG",
    ):
        base.pop(key, None)
    base.update(
        GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GIT_TERMINAL_PROMPT="0"
    )
    status = json.loads(
        run(
            ["gh", "auth", "status", "--json", "hosts"],
            base,
            "Install gh and run gh auth login.",
        )
    )
    access_only = {name.casefold() for name in access_only}
    accounts, repos, identities, logins = [], {}, {}, {}
    for host, entries in status["hosts"].items():
        for entry in entries:
            login = entry["login"]
            token = run(
                ["gh", "auth", "token", "--hostname", host, "--user", login],
                base,
                f"Refresh the gh login for {login} on {host}.",
            )
            env = dict(base, GH_TOKEN=token, GH_ENTERPRISE_TOKEN=token)
            user = api(host, env, "user")
            if user["login"].lower() != login.lower():
                raise RuntimeError(f"gh returned a different identity for {login}.")
            accounts.append(f"{host}/{login}")
            emails = identities.setdefault(host, set())
            emails.update(a.casefold() for a in aliases)
            if login.casefold() not in access_only:
                emails.update(
                    [
                        f"{login}@users.noreply.github.com".lower(),
                        f"{user['id']}+{login}@users.noreply.github.com".lower(),
                    ]
                )
                logins.setdefault(host, set()).add(login.casefold())
                if user.get("email"):
                    emails.add(user["email"].casefold())
            for repo in api(
                host,
                env,
                "user/repos?visibility=all&affiliation=owner,collaborator,organization_member&per_page=100",
                True,
            ):
                repos[(host, repo["id"])] = (repo, env)
    if not accounts:
        raise RuntimeError("Run gh auth login first.")
    commits, active, attribution = {}, [], {}
    for i, ((host, _), (repo, env)) in enumerate(repos.items(), 1):
        print(f"Reading repository {i}/{len(repos)}", file=sys.stderr, flush=True)
        key = host + "/" + repo["full_name"]
        matched = False
        with TemporaryDirectory() as temp:
            bare = str(Path(temp) / "history.git")
            args = [
                "git",
                "-c",
                "credential.helper=",
                "-c",
                "credential.helper=!gh auth git-credential",
                "clone",
                "--quiet",
                "--bare",
                "--no-tags",
                "--filter=tree:0",
                f"https://{key}.git",
                bare,
            ]
            # Bypass URL rewrites and credentials from unrelated Git accounts.
            git_env = dict(env, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
            run(
                args,
                git_env,
                f"Clone failed for {key}. Check repository access and organization SSO.",
            )
            rows = run(
                [
                    "git",
                    "--git-dir",
                    bare,
                    "rev-list",
                    "--branches",
                    "--no-commit-header",
                    "--format=%H%x09%ae%x09%aI",
                ],
                git_env,
                f"Could not read history for {key}.",
            )
            for row in rows.splitlines():
                sha, email, stamp = row.split("\t")
                if int(stamp[:4]) != year:
                    continue
                address = email.casefold()
                if address not in identities[host]:
                    identity = (host, address)
                    if identity not in attribution:
                        endpoint = f"repos/{repo['full_name']}/commits/{sha}"
                        author = api(host, env, endpoint)["author"] or {}
                        attribution[identity] = author.get(
                            "login", ""
                        ).casefold() in logins.get(host, set())
                    if not attribution[identity]:
                        continue
                matched = True
                record = commits.setdefault(
                    sha, {"sha": sha, "date": stamp, "repositories": []}
                )
                record["repositories"].append(key)
        if matched:
            langs = api(host, env, f"repos/{repo['full_name']}/languages")
            active.append({"name": key, "private": repo["private"], "languages": langs})
    return {
        "version": 1,
        "year": year,
        "accounts": accounts,
        "access_only_accounts": [
            a for a in accounts if a.split("/", 1)[1].casefold() in access_only
        ],
        "scanned": len(repos),
        "repositories": active,
        "commits": sorted(commits.values(), key=lambda c: (c["date"], c["sha"])),
    }
