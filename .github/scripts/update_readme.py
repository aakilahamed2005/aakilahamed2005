"""Rewrites the Open Source Contributions section in README.md.

Lists repositories owned by other people where your pull requests were merged.
The section is marked in README.md like this:
  <!-- CONTRIBUTIONS:START --> ... <!-- CONTRIBUTIONS:END -->
"""

import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone

USERNAME = os.environ.get("GH_USERNAME", "aakilahamed2005")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README = "README.md"

MAX_REPOS = 8              # how many repositories to show
EXCLUDE_OWNERS = {USERNAME.lower()}  # owners to hide (your own repos are always hidden)


def api(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req) as res:
        return json.load(res)


def fetch_merged_prs():
    query = f"is:pr is:merged author:{USERNAME} -user:{USERNAME}"
    prs, page = [], 1
    while page <= 10:  # search API returns at most 1000 results
        url = (
            "https://api.github.com/search/issues?"
            + urllib.parse.urlencode(
                {"q": query, "sort": "updated", "order": "desc", "per_page": 100, "page": page}
            )
        )
        items = api(url).get("items", [])
        if not items:
            break
        prs.extend(items)
        page += 1
    return prs


def merged_at(pr):
    return (pr.get("pull_request") or {}).get("merged_at") or pr.get("closed_at")


def time_ago(iso):
    days = (datetime.now(timezone.utc) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    if days == 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{days} days ago"
    if days < 365:
        months = days // 30
        return f"{months} month{'s' if months > 1 else ''} ago"
    years = days // 365
    return f"{years} year{'s' if years > 1 else ''} ago"


def group_by_repo(prs):
    repos = {}
    for pr in prs:
        full_name = pr["repository_url"].split("/repos/", 1)[1]
        if full_name.split("/")[0].lower() in EXCLUDE_OWNERS:
            continue
        entry = repos.setdefault(full_name, {"name": full_name, "prs": []})
        entry["prs"].append(pr)
    for entry in repos.values():
        entry["prs"].sort(key=merged_at, reverse=True)
        entry["latest"] = entry["prs"][0]
    return sorted(repos.values(), key=lambda e: merged_at(e["latest"]), reverse=True)


def escape(text):
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def build_table(groups):
    if not groups:
        return "_No merged contributions yet. My first ones are on the way!_ 🚀"

    lines = [
        "| Repository | Latest contribution | PRs merged | When |",
        "| --- | --- | :---: | --- |",
    ]
    for g in groups[:MAX_REPOS]:
        owner = g["name"].split("/")[0]
        avatar = f'<img src="https://github.com/{owner}.png?size=40" width="20" height="20" align="center" />'
        latest = g["latest"]
        lines.append(
            f"| {avatar} [**{g['name']}**](https://github.com/{g['name']}) "
            f"| [{escape(latest['title'])}]({latest['html_url']}) "
            f"| {len(g['prs'])} "
            f"| {time_ago(merged_at(latest))} |"
        )

    total = sum(len(g["prs"]) for g in groups)
    lines.append("")
    lines.append(
        f"<sub>✅ {total} merged pull request{'s' if total != 1 else ''} "
        f"across {len(groups)} repositor{'ies' if len(groups) != 1 else 'y'}</sub>"
    )
    return "\n".join(lines)


def replace_section(text, name, content):
    pattern = re.compile(rf"(<!-- {name}:START -->)(.*?)(<!-- {name}:END -->)", re.S)
    return pattern.sub(lambda m: f"{m.group(1)}\n{content}\n{m.group(3)}", text)


def main():
    groups = group_by_repo(fetch_merged_prs())

    with open(README, encoding="utf-8") as f:
        text = f.read()

    text = replace_section(text, "CONTRIBUTIONS", build_table(groups))

    with open(README, "w", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    main()
