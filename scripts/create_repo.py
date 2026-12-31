#!/usr/bin/env python3
"""App Factory v0.3: validated owner-scoped private/public GitHub repository creation.

Designed to run in a PUBLIC intake repository on an owner-approved Issue label.
WARNING: Issue contents and Action logs are public. Never enter private app ideas.
No token is needed for dry-run or parsing. Requires Python 3.11+.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, HTTPRedirectHandler, build_opener

OWNER = "moyashimisosoup"  # Legacy/default target owner and factory operator
ADDITIONAL_OWNER = "yama-books"  # Explicitly allowed only in schema v4
FACTORY_REPOSITORY = f"{OWNER}/app-factory"
MARKER = "<!-- APP_FACTORY_REQUEST_V1 -->"
ISSUE_BLOCK = re.compile(
    re.escape(MARKER) + r"\s*" + ("~" * 3) + r"json\s*\n(.*?)\n" + ("~" * 3), re.DOTALL
)
REPO_NAME = re.compile(r"^[a-z][a-z0-9-]{2,48}[a-z0-9]$")
RESERVED = {"app-factory", "session-deck", "koten", "tradingsystem", "example-learning-tool", "replace-with-public-safe-slug"}
LOCK_PREFIX = "<!-- APP_FACTORY_APPROVAL_LOCK_V1"
PRIVATE_FIELDS = {"schema_version", "repo_name", "app_name", "description", "visibility", "decision", "public_intake_ack"}
PUBLIC_FIELDS = PRIVATE_FIELDS | {"public_repo_ack"}
TARGET_PRIVATE_FIELDS = PRIVATE_FIELDS | {"target_owner"}
TARGET_PUBLIC_FIELDS = PUBLIC_FIELDS | {"target_owner"}
BASE = "https://api.github.com"
API_VERSION = "2022-11-28"


class FactoryError(RuntimeError):
    """Safe, user-readable validation or remote API error."""


@dataclass(frozen=True)
class RequestData:
    repo_name: str
    app_name: str
    description: str
    visibility: str
    target_owner: str = OWNER


def parse_request(body: str) -> RequestData:
    if not isinstance(body, str) or len(body) > 16000:
        raise FactoryError("Issue body is missing or too large (maximum 16000 characters).")
    blocks = ISSUE_BLOCK.findall(body)
    if len(blocks) != 1:
        raise FactoryError("Exactly one APP_FACTORY_REQUEST_V1 JSON block is required.")
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise FactoryError("Duplicate JSON keys are not allowed.")
            result[key] = value
        return result

    try:
        data = json.loads(blocks[0], object_pairs_hook=unique_pairs)
    except ValueError as exc:
        raise FactoryError("Request JSON is invalid.") from exc
    if not isinstance(data, dict) or "schema_version" not in data:
        raise FactoryError("Invalid repository request schema.")
    schema = data["schema_version"]
    if type(schema) is not int:
        raise FactoryError("schema_version must be an integer.")
    if schema == 2 and set(data) == PRIVATE_FIELDS and data["visibility"] == "private":
        visibility = "private"
    elif schema == 3 and set(data) == PUBLIC_FIELDS and data["visibility"] == "public":
        if data["public_repo_ack"] is not True:
            raise FactoryError("Explicit acknowledgement of PUBLIC destination visibility is required.")
        visibility = "public"
    elif schema == 4:
        if data.get("target_owner") != ADDITIONAL_OWNER:
            raise FactoryError("Schema v4 requires target_owner=yama-books.")
        if set(data) == TARGET_PRIVATE_FIELDS and data["visibility"] == "private":
            visibility = "private"
        elif set(data) == TARGET_PUBLIC_FIELDS and data["visibility"] == "public":
            if data["public_repo_ack"] is not True:
                raise FactoryError("Explicit acknowledgement of PUBLIC destination visibility is required.")
            visibility = "public"
        else:
            raise FactoryError("Schema v4 requires exact fields and explicit visibility acknowledgement.")
    else:
        raise FactoryError("Use schema v2/v3 for the default owner, or v4 for yama-books.")
    if data["public_intake_ack"] is not True:
        raise FactoryError("Explicit acknowledgement of PUBLIC Issue visibility is required.")
    if data["decision"] != "adopted":
        raise FactoryError("Only explicitly adopted repository requests are permitted.")
    slug = data["repo_name"]
    if not isinstance(slug, str) or not REPO_NAME.fullmatch(slug) or slug in RESERVED:
        raise FactoryError("repo_name must be a unique, lowercase ASCII kebab-case slug.")
    title, desc = data["app_name"], data["description"]
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 80:
        raise FactoryError("app_name must be 1-80 characters.")
    if not isinstance(desc, str) or not 1 <= len(desc.strip()) <= 200:
        raise FactoryError("description must be 1-200 characters.")
    if any(c in title + desc for c in ("\r", "\n", "\x00")):
        raise FactoryError("app_name and description cannot contain line breaks or NUL.")
    return RequestData(repo_name=slug, app_name=title.strip(), description=desc.strip(), visibility=visibility, target_owner=ADDITIONAL_OWNER if schema == 4 else OWNER)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request_api(token: str, method: str, path: str, payload: dict | None = None):
    req = Request(
        BASE + path,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "session-deck-app-factory/0.1",
        },
        data=None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    )
    if payload is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with build_opener(NoRedirect()).open(req, timeout=20) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        if exc.code == 404 and method == "GET":
            return 404, None
        raise FactoryError(f"GitHub API rejected {method}: HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise FactoryError("GitHub API connection failed. Repository creation was not confirmed.") from exc


def ensure_approval_lock(data: RequestData, issue_number: int, issue_token: str) -> None:
    """Pin the slug and visibility to this public intake Issue before any creation attempt.

    Uses GITHUB_TOKEN with issues:write, not the account-wide repo creator.
    A changed Issue body + relabel must never create a second repository.
    Workflow concurrency serializes label events per Issue.
    """
    if not issue_token:
        raise FactoryError("APP_FACTORY_ISSUE_TOKEN is missing; repository creation is blocked.")
    if type(issue_number) is not int or not 1 <= issue_number <= 10_000_000:
        raise FactoryError("A positive source Issue number is required.")
    path = f"/repos/{FACTORY_REPOSITORY}/issues/{issue_number}/comments?per_page=100"
    visibility_lock = "" if data.visibility == "private" else " visibility=public"
    owner_lock = "" if data.target_owner == OWNER else f" owner={data.target_owner}"
    expected = f"{LOCK_PREFIX} issue={issue_number} repo={data.repo_name}{visibility_lock}{owner_lock} -->"

    def inspect(comments):
        if not isinstance(comments, list):
            raise FactoryError("Could not inspect the approved Issue comments.")
        locks = [
            c.get("body", "").strip()
            for c in comments
            if isinstance(c, dict)
            and isinstance(c.get("body"), str)
            and c.get("user", {}).get("login") == "github-actions[bot]"
            and LOCK_PREFIX in c["body"]
        ]
        if locks:
            if any(not line.startswith(expected) for line in locks):
                raise FactoryError("Issue has a different approval lock; refusing a second repository.")
            return True
        if len(comments) >= 100:
            raise FactoryError("Too many Issue comments to safely verify approval lock.")
        return False

    status, comments = request_api(issue_token, "GET", path)
    if status != 200:
        raise FactoryError("Cannot read approval records; no repository will be created.")
    if inspect(comments):
        raise FactoryError("未送信。既存の承認記録があります。作成先を確認し、再実行しないでください。")
    status, _ = request_api(
        issue_token, "POST", path,
        {"body": expected + "\nApproved slug is frozen for this Issue. Modify through a new request only."}
    )
    if status != 201:
        raise FactoryError("Approval lock could not be stored.")
    status, comments = request_api(issue_token, "GET", path)
    if status != 200 or not inspect(comments):
        raise FactoryError("Approval lock readback failed; repository creation aborted.")


def verify_approval(event, issue_number, token):
    snapshot = event["issue"]
    if (os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
            or os.environ.get("GITHUB_EVENT_NAME") != "issues"
            or os.environ.get("GITHUB_REPOSITORY") != FACTORY_REPOSITORY
            or os.environ.get("GITHUB_ACTOR") != OWNER
            or os.environ.get("GITHUB_TRIGGERING_ACTOR") != OWNER
            or event["action"] != "labeled" or event["sender"]["login"] != OWNER
            or event["label"]["name"] != "factory-approved"
            or snapshot["number"] != issue_number or not token
            or snapshot["body"] != os.environ["APP_FACTORY_ISSUE_BODY"]):
        raise FactoryError("未送信。本人の新しい承認イベントが必要です。")
    status, live = request_api(token, "GET", f"/repos/{FACTORY_REPOSITORY}/issues/{issue_number}")
    if (status != 200 or not isinstance(live, dict) or "pull_request" in live
            or live["state"] != "open" or live["user"]["login"] != OWNER
            or snapshot["user"]["login"] != OWNER
            or any(live[k] != snapshot[k] for k in ("id", "number", "title", "body"))
            or not any(label["name"] == "factory-approved" for label in live["labels"])):
        raise FactoryError("未送信。申請が変更・終了されたか、承認が取り消されました。")


def execute_approved(data, issue_number):
    issue_token = os.environ.get("APP_FACTORY_ISSUE_TOKEN", "")
    token = os.environ.get("APP_FACTORY_REPO_CREATOR", "")
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as source:
        event = json.load(source)

    def check():
        verify_approval(event, issue_number, issue_token)

    check()
    if not token:
        raise FactoryError("未送信。作成用資格情報を確認してください。")
    ensure_approval_lock(data, issue_number, issue_token)
    return create_repository(data, issue_number, token, before_post=check)


def create_repository(data: RequestData, issue_number: int, token: str, *, before_post) -> tuple[str, bool]:
    if type(issue_number) is not int or not 1 <= issue_number <= 10_000_000:
        raise FactoryError("A positive source Issue number is required.")
    if not token:
        raise FactoryError("Repository creator credential is missing for the requested target owner.")
    status, me = request_api(token, "GET", "/user")
    if status != 200 or me.get("login", "").lower() != data.target_owner:
        raise FactoryError("Credential identity does not match the approved repository owner.")

    existing_status, existing = request_api(token, "GET", f"/repos/{data.target_owner}/{quote(data.repo_name)}")
    marker_url = f"https://github.com/{FACTORY_REPOSITORY}/issues/{issue_number}"
    if existing_status == 200:
        if (
            existing.get("full_name", "").lower() == f"{data.target_owner}/{data.repo_name}"
            and existing.get("private") is (data.visibility == "private")
            and existing.get("homepage") == marker_url
        ):
            return existing["html_url"], False
        raise FactoryError("Repository name already exists and is not owned by this request.")
    if existing_status != 404:
        raise FactoryError("Repository existence could not be determined; creation aborted.")

    payload = {
        "name": data.repo_name,
        "description": data.description,
        "private": data.visibility == "private",
        "auto_init": True,
        "has_issues": True,
        "has_projects": False,
        "has_wiki": False,
        "homepage": marker_url,
    }
    before_post()
    try:
        created_status, new_repo = request_api(token, "POST", "/user/repos", payload)
        def matches(repo):
            return (isinstance(repo, dict) and type(repo.get("id")) is int
                    and repo["id"] > 0 and repo.get("full_name", "").lower() == f"{data.target_owner}/{data.repo_name}"
                    and repo.get("private") is (data.visibility == "private"))
        if created_status != 201 or not matches(new_repo):
            raise FactoryError("Invalid creation response")
        status, confirmed = request_api(token, "GET", f"/repos/{data.target_owner}/{data.repo_name}")
        if status != 200 or not matches(confirmed) or confirmed["id"] != new_repo["id"]:
            raise FactoryError("Readback mismatch")
    except (FactoryError, AttributeError, TypeError, KeyError):
        raise FactoryError("成否不明。再実行せず、作成先の所有者と公開範囲を確認してください (visibility)。") from None
    print("作成と再取得を確認しました。結果の記録に失敗しても再作成しないでください。")
    return f"https://github.com/{data.target_owner}/{data.repo_name}", True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--execute", action="store_true", help="Create, if authorized. Default: dry-run.")
    args = parser.parse_args(argv)
    try:
        data = parse_request(os.environ.get("APP_FACTORY_ISSUE_BODY", ""))
        if args.issue < 1:
            raise FactoryError("Issue number must be positive.")
        if args.execute:
            repo_url, created = execute_approved(data, args.issue)
            result = {"status": "created" if created else "already-created", "repo_url": repo_url}
        else:
            result = {"status": "validated-only", "repo_name": data.repo_name, "visibility": data.visibility, "target_owner": data.target_owner}
        # Public Actions logs must never disclose destination URLs.
        if args.execute:
            print(json.dumps({"status": result["status"], "visibility": data.visibility}, ensure_ascii=False))
        else:
            print(json.dumps(result, ensure_ascii=False))
        output = os.environ.get("GITHUB_OUTPUT")
        if output:
            with open(output, "a", encoding="utf-8") as f:
                if args.execute:
                    f.write(f"status={result['status']}\nvisibility={data.visibility}\n")
                else:
                    f.write(f"target_owner={data.target_owner}\n")
        return 0
    except (KeyError, ValueError, TypeError, OSError, AttributeError):
        print("申請または実行記録を確認できません。再実行せず作成先を確認してください。", file=sys.stderr)
        return 2
    except FactoryError as exc:
        # No untrusted Issue fields or response bodies in public workflow errors.
        print(f"App Factory: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
