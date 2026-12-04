"""Public GitHub data for the terminal profile. Uses gh's existing credentials."""

from collections import Counter
from datetime import date, timedelta
import json
import subprocess

USER = "roaldm153"
REPOSITORIES = ("yandex/ch-backup", "yandex/ch-tools", "ClickHouse/ClickHouse")

# These two PRs are earlier copies of the contribution in apache/cloudberry#1934.
UPSTREAM_PR = {
    "roaldm153/cloudberry-old#1": "apache/cloudberry#1934",
    "open-gpdb/cloudberry#52": "apache/cloudberry#1934",
}
FEATURES = {
    "apache/cloudberry#1934": "pg_query_state",
    "yandex/ch-backup#371": "Full cloud backups",
    "yandex/ch-backup#456": "Low-memory copy",
}

PUBLIC_PRS = """
query($filter: String!, $cursor: String) {
  search(type: ISSUE, query: $filter, first: 50, after: $cursor) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes { ... on PullRequest {
      number title url additions deletions repository { nameWithOwner isPrivate }
    } }
  }
}
"""
COMMITS = """
query($owner: String!, $repo: String!, $author: ID!, $cursor: String, $revision: String!) {
  repository(owner: $owner, name: $repo) {
    object(expression: $revision) { ... on Commit {
      oid
      history(first: 50, after: $cursor, author: {id: $author}) {
        pageInfo { hasNextPage endCursor }
        nodes { additions deletions parents(first: 0) { totalCount } }
      }
    } }
  }
}
"""


def graphql(query, **variables):
    request = json.dumps({"query": query, "variables": variables})
    response = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"], input=request,
        text=True, stdout=subprocess.PIPE, check=True, timeout=120,
    )
    payload = json.loads(response.stdout)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    return payload["data"]


def next_cursor(page):
    info = page["pageInfo"]
    if info["hasNextPage"] and not info["endCursor"]:
        raise RuntimeError("GitHub did not return the next cursor")
    return info["endCursor"] if info["hasNextPage"] else None


def public_prs(start, end):
    # Split by creation date before GitHub Search's 1,000-result cap.
    query = f"is:pr is:public author:{USER} created:{start}..{end}"
    page = graphql(PUBLIC_PRS, filter=query, cursor=None)["search"]
    expected = page["issueCount"]
    if expected > 1000:
        if start == end:
            raise RuntimeError(f"GitHub search cap reached on {start}")
        middle = start + (end - start) // 2
        return public_prs(start, middle) + public_prs(middle + timedelta(days=1), end)
    items = list(page["nodes"])
    while (cursor := next_cursor(page)) is not None:
        page = graphql(PUBLIC_PRS, filter=query, cursor=cursor)["search"]
        items.extend(page["nodes"])
    if len({pr["url"] for pr in items}) != expected or any(pr["repository"]["isPrivate"] for pr in items):
        raise RuntimeError("Incomplete public pull request data")
    return items


def commit_totals(full_name, author):
    owner, repo = full_name.split("/")
    revision = "HEAD"
    cursor = None
    count = added = removed = 0
    while True:
        result = graphql(COMMITS, owner=owner, repo=repo, author=author,
                         cursor=cursor, revision=revision)
        commit = result["repository"]["object"]
        revision = commit["oid"]  # Keep later pages on the same default-branch revision.
        page = commit["history"]
        for entry in page["nodes"]:
            if entry["parents"]["totalCount"] < 2:
                count += 1
                added += entry["additions"]
                removed += entry["deletions"]
        cursor = next_cursor(page)
        if cursor is None:
            return count, added, removed


def profile_data(today):
    account = graphql("query($login:String!){user(login:$login){id createdAt}}", login=USER)["user"]
    pulls = public_prs(date.fromisoformat(account["createdAt"][:10]), today)
    by_repo = Counter(pr["repository"]["nameWithOwner"].lower() for pr in pulls)
    repositories = []
    for project in REPOSITORIES:
        commits, added, removed = commit_totals(project, account["id"])
        repositories.append((project, commits, added, removed, by_repo[project.lower()]))

    featured = []
    for pr in pulls:
        slug = f"{pr['repository']['nameWithOwner']}#{pr['number']}"
        if slug not in UPSTREAM_PR:
            feature = FEATURES.get(slug, " ".join(pr["title"].split()))
            featured.append((slug, feature, pr["additions"] + pr["deletions"], pr["url"]))
    featured.sort(key=lambda entry: (-entry[2], entry[0]))
    return repositories, featured[:3]
