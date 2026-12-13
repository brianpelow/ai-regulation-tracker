"""One-time: publish the SR 11-7 correction and note it on each affected digest.

Idempotent. Re-running skips the correction if it already exists and skips any
digest that already carries the note. With --dry-run it prints what it would do
and changes nothing.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx

REPO = "brianpelow/ai-regulation-tracker"
TITLE = "Correction: SR 11-7 was rescinded on April 17, 2026"
BODY_FILE = Path(__file__).parent.parent / "corrections" / "2026-12-sr-11-7.md"
AFFECTED = list(range(7, 211, 7))  # 7, 14, ... 210: thirty issues
NOTE_MARKER = "Correction: this digest told readers to review against SR 11-7"
API = "https://api.github.com/graphql"


def gql(client: httpx.Client, query: str, **variables: object) -> dict:
    r = client.post(API, json={"query": query, "variables": variables})
    r.raise_for_status()
    data = r.json()
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]


def all_discussions(client: httpx.Client, owner: str, name: str) -> list[dict]:
    query = """
    query($owner: String!, $name: String!, $after: String) {
      repository(owner: $owner, name: $name) {
        discussions(first: 100, after: $after) {
          pageInfo { hasNextPage endCursor }
          nodes { id number title url comments(first: 50) { nodes { body } } }
        }
      }
    }"""
    out: list[dict] = []
    after = None
    while True:
        page = gql(client, query, owner=owner, name=name, after=after)["repository"]["discussions"]
        out.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            return out
        after = page["pageInfo"]["endCursor"]


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    token = os.environ["GITHUB_TOKEN"]
    owner, name = REPO.split("/")
    body = BODY_FILE.read_text(encoding="utf-8")
    assert len(AFFECTED) == 30, AFFECTED

    with httpx.Client(timeout=30, headers={"Authorization": f"Bearer {token}"}) as client:
        discussions = all_discussions(client, owner, name)
        print(f"discussions found: {len(discussions)}")

        by_issue: dict[int, dict] = {}
        for d in discussions:
            title = d["title"]
            if " -- Issue #" in title:
                try:
                    by_issue[int(title.rsplit("#", 1)[1])] = d
                except ValueError:
                    pass

        missing = [n for n in AFFECTED if n not in by_issue]
        if missing:
            print(f"affected issues with no matching discussion: {missing}")

        existing = next((d for d in discussions if d["title"] == TITLE), None)
        if existing:
            correction_url = existing["url"]
            print(f"correction already published: {correction_url}")
        elif dry_run:
            correction_url = "<correction url>"
            print(f"[dry-run] would publish correction: {TITLE}")
        else:
            meta = gql(client, """
              query($owner: String!, $name: String!) {
                repository(owner: $owner, name: $name) {
                  id discussionCategories(first: 10) { nodes { id slug } }
                }
              }""", owner=owner, name=name)["repository"]
            category = next(
                c["id"] for c in meta["discussionCategories"]["nodes"]
                if c["slug"] in ("announcements", "general")
            )
            created = gql(client, """
              mutation($repo: ID!, $cat: ID!, $title: String!, $body: String!) {
                createDiscussion(input: {repositoryId: $repo, categoryId: $cat,
                                         title: $title, body: $body}) {
                  discussion { url }
                }
              }""", repo=meta["id"], cat=category, title=TITLE, body=body)
            correction_url = created["createDiscussion"]["discussion"]["url"]
            print(f"published correction: {correction_url}")

        note = (
            f"{NOTE_MARKER}, which was rescinded on April 17, 2026 and replaced by "
            f"SR 26-2 / OCC Bulletin 2026-13. See the correction: {correction_url}"
        )

        noted = skipped = 0
        for n in AFFECTED:
            d = by_issue.get(n)
            if d is None:
                continue
            if any(NOTE_MARKER in c["body"] for c in d["comments"]["nodes"]):
                skipped += 1
                continue
            if dry_run:
                print(f"[dry-run] would note issue #{n}: {d['url']}")
                noted += 1
                continue
            gql(client, """
              mutation($id: ID!, $body: String!) {
                addDiscussionComment(input: {discussionId: $id, body: $body}) {
                  comment { id }
                }
              }""", id=d["id"], body=note)
            noted += 1
            print(f"noted issue #{n}")

        print(f"done: noted {noted}, already noted {skipped}, missing {len(missing)}")
        return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
