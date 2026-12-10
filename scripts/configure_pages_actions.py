"""Configure approved public GitHub Pages to Actions, using a separate admin credential.
Never creates a repository, changes visibility, or deploys a workflow automatically.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, HTTPRedirectHandler, build_opener

BASE = "https://api.github.com"
OWNERS = {"moyashimisosoup", "yama-books"}
SLUG = re.compile(r"[a-z][a-z0-9-]{2,48}[a-z0-9]")
SHA = re.compile(r"[a-f0-9]{40}")
WORKFLOW = ".github/workflows/pages.yml"

class PagesError(RuntimeError):
    pass

def require(value, message):
    if not value:
        raise PagesError(message)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PagesError("GitHub API redirect refused; review repository identity.")

def api(token, method, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = Request(BASE + path, method=method, data=data, headers={
        "Accept": "application/vnd.github+json", "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json",
        "User-Agent": "AppFactory-Pages-Setup"})
    try:
        with build_opener(NoRedirect()).open(req, timeout=20) as res:
            raw = res.read(1048577)
            require(len(raw) <= 1048576, "GitHub API response too large.")
            return res.status, json.loads(raw) if raw else None
    except HTTPError as exc:
        if method == "GET" and exc.code == 404:
            return 404, None
        raise PagesError(f"GitHub API {method} failed (HTTP {exc.code}); setting not confirmed.") from None
    except (URLError, TimeoutError, ValueError):
        raise PagesError("GitHub API response unavailable; setting not confirmed.") from None

def configure(token, owner, repo, repo_id, commit, approval, *, allow_legacy_switch=False):
    require(owner in OWNERS and isinstance(repo, str) and SLUG.fullmatch(repo),
            "Invalid approved repository identity.")
    require(type(repo_id) is int and repo_id > 0 and isinstance(commit, str) and SHA.fullmatch(commit),
            "Reviewed repository ID and default-branch commit required.")
    name = owner + "/" + repo
    require(approval == name, "Explicit Pages publication approval for exact repository required.")
    require(isinstance(token, str) and token.strip(), "Separate target-scoped Pages administration credential required.")
    path = "/repos/" + name

    def get_repo():
        status, data = api(token, "GET", path)
        require(status == 200 and isinstance(data, dict) and data.get("id") == repo_id
                and data.get("full_name") == name and data.get("private") is False
                and data.get("visibility") == "public" and data.get("archived") is False
                and type(data.get("has_pages")) is bool, "Approved public repository identity/visibility mismatch.")
        branch = data.get("default_branch")
        require(isinstance(branch, str) and branch, "Default branch unavailable.")
        status, ref = api(token, "GET", path + "/branches/" + quote(branch, safe=""))
        require(status == 200 and isinstance(ref, dict)
                and ref.get("commit", {}).get("sha") == commit, "Default branch moved; review current commit.")
        return data

    data = get_repo()
    status, workflow = api(token, "GET", path + "/contents/" + WORKFLOW + "?ref=" + commit)
    require(status == 200 and isinstance(workflow, dict) and workflow.get("type") == "file"
            and workflow.get("path") == WORKFLOW and workflow.get("size", 0) > 0,
            "Reviewed Pages workflow must already exist on default branch.")
    status, pages = api(token, "GET", path + "/pages")
    change = "already-configured"
    if status == 404:
        require(data["has_pages"] is False, "Pages state ambiguous; do not create.")
        require(get_repo()["has_pages"] is False, "Pages state changed; retry.")
        status, _ = api(token, "POST", path + "/pages", {"build_type": "workflow"})
        require(status == 201, "Pages creation not confirmed.")
        change = "created"
    elif status == 200 and isinstance(pages, dict):
        mode = pages.get("build_type")
        require(data["has_pages"] is True, "Pages state ambiguous; retry.")
        if mode != "workflow":
            require(mode == "legacy" and allow_legacy_switch is True,
                    "Existing publishing source requires separate migration approval.")
            require(get_repo()["has_pages"] is True, "Pages state changed; retry.")
            status, latest = api(token, "GET", path + "/pages")
            require(status == 200 and latest == pages, "Existing Pages configuration changed; retry.")
            status, _ = api(token, "PUT", path + "/pages", {"build_type": "workflow"})
            require(status == 204, "Pages source change not confirmed.")
            change = "switched"
    else:
        raise PagesError("Pages state unavailable; no change confirmed.")
    status, final = api(token, "GET", path + "/pages")
    require(status == 200 and isinstance(final, dict) and final.get("build_type") == "workflow",
            "Pages Actions setting could not be read back.")
    get_repo()
    return {"repository": name, "repo_id": repo_id, "reviewed_commit": commit,
            "build_type": "workflow", "setting_verified": True, "change": change,
            "deployment_verified": False}

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--owner", required=True, choices=sorted(OWNERS))
    p.add_argument("--repo", required=True)
    p.add_argument("--repo-id", required=True, type=int)
    p.add_argument("--commit", required=True)
    p.add_argument("--approve-publication", required=True)
    p.add_argument("--allow-legacy-switch", action="store_true")
    a = p.parse_args(argv)
    try:
        result = configure(os.environ.get("AF_PAGES_ADMIN_TOKEN"), a.owner, a.repo,
                           a.repo_id, a.commit, a.approve_publication,
                           allow_legacy_switch=a.allow_legacy_switch)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (PagesError, ValueError, OSError, TypeError, KeyError) as exc:
        print(str(exc) if isinstance(exc, PagesError) else "Pages settings operation failed; review state.", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
