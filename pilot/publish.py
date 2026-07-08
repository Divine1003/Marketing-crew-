"""pilot/publish.py — publish the calendar HTML to GitHub, return a shareable link.

Commits calendar.html to a GitHub repo via the Contents API (create or update) and
returns the GitHub Pages URL, so Telegram can send a link that opens the rendered
calendar in a browser instead of a file download. The link is stable per month
(same path), so a revised calendar updates in place.

Setup (one-time): a repo with GitHub Pages enabled (Settings -> Pages -> deploy from
branch), and a Personal Access Token with `repo` (contents) write scope. Env:
  GITHUB_REPO=owner/name  GITHUB_TOKEN=ghp_...  [GITHUB_BRANCH=main]
  [GITHUB_PATH_PREFIX=calendars]  [GITHUB_PAGES_BASE=https://owner.github.io/name]

The HTTP layer is injectable (`request=`) so this is fully testable offline.
"""
from __future__ import annotations

import base64
import os
from pathlib import Path


def _real_request(method, url, headers=None, params=None, json=None):  # pragma: no cover - network
    import requests
    r = requests.request(method, url, headers=headers, params=params, json=json, timeout=30)
    try:
        data = r.json()
    except Exception:
        data = {}
    return r.status_code, data


def publish_github(html_path, *, repo: str, token: str, branch: str = "main",
                   path_prefix: str = "calendars", filename: str | None = None,
                   pages_base: str | None = None, request=None) -> str | None:
    """Commit html_path to repo and return its hosted URL (or None on failure)."""
    request = request or _real_request
    owner, name = repo.split("/", 1)
    path = f"{path_prefix.strip('/')}/{filename or Path(html_path).name}"
    content = base64.b64encode(Path(html_path).read_bytes()).decode()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    api = f"https://api.github.com/repos/{repo}/contents/{path}"

    status, data = request("GET", api, headers=headers, params={"ref": branch})
    sha = data.get("sha") if status == 200 and isinstance(data, dict) else None

    body = {"message": f"calendar: {path}", "content": content, "branch": branch}
    if sha:
        body["sha"] = sha
    status, data = request("PUT", api, headers=headers, json=body)
    if status not in (200, 201):
        msg = data.get("message", "") if isinstance(data, dict) else ""
        print(f"[publish] GitHub API {status}: {msg}  (repo={repo}, branch={branch}, path={path})")
        return None
    base = (pages_base or f"https://{owner}.github.io/{name}").rstrip("/")
    return f"{base}/{path}"


def build_publisher_from_env():
    """Return publish(html_path, filename=None) -> url|None, or None if unconfigured."""
    repo = os.environ.get("GITHUB_REPO")
    token = os.environ.get("GITHUB_TOKEN")
    if not (repo and token):
        return None
    branch = os.environ.get("GITHUB_BRANCH", "main")
    prefix = os.environ.get("GITHUB_PATH_PREFIX", "calendars")
    base = os.environ.get("GITHUB_PAGES_BASE")

    def publish(html_path, filename=None):
        try:
            return publish_github(html_path, repo=repo, token=token, branch=branch,
                                  path_prefix=prefix, filename=filename, pages_base=base)
        except Exception as exc:   # noqa: BLE001
            print(f"[publish] failed ({exc.__class__.__name__}); sending the file instead")
            return None
    return publish
