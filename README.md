<img src="assets/icon.svg" width="64" height="64" alt="">

# GitHub Private Repos Wrapped

Generate five story cards and four share posters from a year of commits in public and private repositories. The CLI uses your existing GitHub CLI logins, optionally includes Bitbucket Cloud, and saves the PNGs and a private JSON snapshot on your computer.

## Run it

Install Git, Python 3.10+ and a recent GitHub CLI with multi-account support. Use `gh auth login` for each account. Your credentials need read access to the repositories you want to include.

From this checkout:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
source .venv/bin/activate
```

From the folder where you want the results:

```sh
github-wrapped --year 2026
```

Open `github-wrapped-2026/` for the images and `data.json`. A second export gets a numbered folder. Use `--out ~/Pictures` to choose another parent folder. The year defaults to the current calendar year.

```sh
github-wrapped --year 2025 --email old-address@example.com
github-wrapped --from-json github-wrapped-2026/data.json
```

## Sample Wrapped

These nine cards use fictional activity. Select a thumbnail to open the full 1080 × 1920 PNG.

| | | |
|---|---|---|
| [![Longest streak](assets/sample/01-streak.png)](assets/sample/01-streak.png) | [![Total commits](assets/sample/02-commits.png)](assets/sample/02-commits.png) | [![Best month](assets/sample/03-month.png)](assets/sample/03-month.png) |
| [![Best weekday](assets/sample/04-weekday.png)](assets/sample/04-weekday.png) | [![Top languages](assets/sample/05-languages.png)](assets/sample/05-languages.png) | [![Bento poster](assets/sample/06-bento.png)](assets/sample/06-bento.png) |
| [![Green poster](assets/sample/07-poster.png)](assets/sample/07-poster.png) | [![Headline poster](assets/sample/08-headline.png)](assets/sample/08-headline.png) | [![Year in code](assets/sample/09-dashboard.png)](assets/sample/09-dashboard.png) |

## What counts

- Uses each stored gh login on each host, including inactive accounts. Each request uses an account-specific credential. Your active login stays selected.
- Enumerates repositories GitHub lists for each login as owner, collaborator or organization member, including public, private, archived and internal repositories. Organization SSO and token permissions determine what GitHub exposes. Deleted repositories, deleted branches with unreachable history, unpushed work and outside contributions beyond this inventory are outside the scan.
- Temporarily clones branch history using Git's tree filter. One repository is processed at a time. Large histories can take time. The temporary clone is removed after each scan.
- Matches the primary Git author's email against all signed-in identities on the host, using GitHub commit attribution, public profile addresses and GitHub.com noreply aliases. Supply other author addresses with repeatable `--email`. Co-author trailers are outside this count. Each distinct commit SHA counts once, even across forks. Dates use the author's recorded local offset.
- Language percentages use GitHub's current language byte counts across repositories with matching commits. They describe repository composition. Streaks and peak days use actual commit dates. Cards use measured metrics such as peak daily commits and repositories.
- PNGs show aggregate statistics. The private snapshot includes account and repository names, commit hashes, dates and repository language totals. Every export includes a Git ignore rule covering its contents. The tool performs read-only GitHub requests and renders offline after collection. It never commits or publishes the export.

## Shared GitHub logins and Bitbucket

Supply `--access-only shared-login` for a shared GitHub account. Its repositories remain in the scan. Commits must match a personal login or an email you explicitly supplied.

Use `--bitbucket-env /path/to/.env.contributions` to include Bitbucket Cloud workspaces. This accepts the contribution importer's paired `BITBUCKET_PERSONAL_EMAIL` / `BITBUCKET_PERSONAL_TOKEN` and `BITBUCKET_WORK_EMAIL` / `BITBUCKET_WORK_TOKEN` entries. Keep this file outside the tool repository. Bitbucket tokens need user, workspace and repository read scopes. The scan matches authenticated Bitbucket user UUIDs and author emails, and deduplicates Git SHAs across both providers. Language percentages cover the active GitHub repositories.

Add a profile photo to the bento poster with `--avatar /path/to/photo.jpg`. This also works with `--from-json`. The export embeds a thumbnail in the private snapshot so future offline renders retain the photo. The poster prints aggregate metrics and omits account names.
