"""Read Bitbucket Cloud history using the contribution importer's account settings."""

import base64
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from dotenv import dotenv_values

ROOT = "https://api.bitbucket.org/2.0/"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, auth):
    if urlsplit(url)[:2] != ("https", "api.bitbucket.org"):
        raise ValueError("Unexpected Bitbucket API host")
    for attempt in range(5):
        try:
            req = Request(url, headers={"Authorization": auth})
            with build_opener(NoRedirect()).open(req, timeout=90) as response:
                return json.load(response)
        except HTTPError as exc:
            if attempt == 4 or exc.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(
                    f"Bitbucket returned HTTP {exc.code} for {urlsplit(url).path}"
                ) from exc
            delay = exc.headers.get("Retry-After", "")
            time.sleep(int(delay) if delay.isdigit() else 2**attempt)


def pages(path, auth, fields):
    query = urlencode({"pagelen": 100, "fields": "next," + fields})
    url = ROOT + path + "?" + query
    while url:
        page = request(url, auth)
        yield from page["values"]
        url = page.get("next")


def collect_bitbucket(year, env_file, aliases):
    settings = dotenv_values(env_file, interpolate=False)
    auth_ids, emails, repos, accounts = set(), {a.casefold() for a in aliases}, {}, []
    for key in sorted(settings):
        if not key.startswith("BITBUCKET_") or not key.endswith("_EMAIL"):
            continue
        email, token = settings[key], settings.get(key[:-5] + "TOKEN")
        if not email or not token:
            raise ValueError(f"Missing email or token for {key}")
        auth = "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()
        user = request(ROOT + "user", auth)
        auth_ids.add(user["uuid"])
        emails.add(email.casefold())
        accounts.append("bitbucket.org/" + user["uuid"])
        for row in pages("user/workspaces", auth, "values.workspace.slug"):
            slug = quote(row["workspace"]["slug"], safe="")
            for repo in pages(
                "repositories/" + slug,
                auth,
                "values.uuid,values.full_name,values.is_private",
            ):
                repos[repo["uuid"]] = (repo, auth)
    if not accounts:
        raise ValueError("No Bitbucket accounts configured in the supplied env file")

    def scan(item):
        repo, auth = item
        name = "bitbucket.org/" + repo["full_name"]
        records = []
        path = "repositories/" + quote(repo["full_name"]) + "/commits"
        for c in pages(
            path,
            auth,
            "values.hash,values.date,values.author.raw,values.author.user.uuid",
        ):
            if int(c["date"][:4]) != year:
                continue
            author = c.get("author") or {}
            email = re.search(r"<([^<>]+)>", author.get("raw", ""))
            if (author.get("user") or {}).get("uuid") in auth_ids or (
                email and email[1].casefold() in emails
            ):
                records.append(
                    {"sha": c["hash"], "date": c["date"], "repositories": [name]}
                )
        return {"name": name, "private": repo["is_private"], "languages": {}}, records

    part = {
        "accounts": accounts,
        "scanned": len(repos),
        "repositories": [],
        "commits": [],
    }
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, (repo, rows) in enumerate(pool.map(scan, repos.values()), 1):
            print(
                f"Read Bitbucket repository {i}/{len(repos)}",
                file=sys.stderr,
                flush=True,
            )
            if rows:
                part["repositories"].append(repo)
                part["commits"].extend(rows)
    return part


def merge(snapshot, part):
    by_sha = {r["sha"]: r for r in snapshot["commits"]}
    for row in part["commits"]:
        existing = by_sha.setdefault(row["sha"], dict(row, repositories=[]))
        existing["repositories"] = sorted(
            set(existing["repositories"] + row["repositories"])
        )
    snapshot["commits"] = sorted(by_sha.values(), key=lambda r: (r["date"], r["sha"]))
    snapshot["repositories"].extend(part["repositories"])
    snapshot["accounts"].extend(part["accounts"])
    snapshot["scanned"] += part["scanned"]
