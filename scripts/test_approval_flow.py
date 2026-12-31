"""Exercise the production approval path with offline GitHub responses."""
import copy
import json
import os
import unittest
from unittest.mock import patch, mock_open

import create_repo as app
from test_create_repo import body


class ApprovalFlow(unittest.TestCase):
    def exercise(self, change=None, attempt="1", fail=None):
        issue = dict(id=21, number=7, state="open", title="Example", body=body(),
                     user={"login": app.OWNER}, labels=[{"name": "factory-approved"}])
        event = dict(issue=issue, action="labeled", sender=issue["user"], label=issue["labels"][0])
        env = dict(GITHUB_EVENT_PATH="event.json", GITHUB_RUN_ATTEMPT=attempt,
                   GITHUB_REPOSITORY=app.FACTORY_REPOSITORY, GITHUB_ACTOR=app.OWNER,
                   GITHUB_TRIGGERING_ACTOR=app.OWNER, GITHUB_EVENT_NAME="issues",
                   APP_FACTORY_ISSUE_BODY=body(), APP_FACTORY_ISSUE_TOKEN="issue",
                   APP_FACTORY_REPO_CREATOR="creator")
        target = dict(id=32, full_name=app.OWNER+"/sample-learning-tool", private=True)
        comments = []
        self.posts = 0
        self.reads = 0

        def api(token, method, path, payload=None):
            if path.endswith("/issues/7"):
                self.reads += 1
                live = copy.deepcopy(issue)
                if self.reads == 2 and change:
                    live.update(change)
                return 200, live
            if "/comments" in path:
                if method == "POST":
                    comments.append(dict(user={"login":"github-actions[bot]"}, body=payload["body"]))
                    return 201, {}
                return 200, comments.copy()
            if path == "/user":
                return 200, {"login": app.OWNER}
            if path == "/user/repos":
                self.posts += 1
                if fail == "timeout":
                    raise app.FactoryError("timeout")
                return 201, target
            self.assertEqual(path, "/repos/"+target["full_name"])
            if not self.posts:
                return 404, None
            return 200, dict(target, id=98) if fail == "id" else target

        with patch.dict(os.environ, env), patch("builtins.open", mock_open(read_data=json.dumps(event))), \
                patch.object(app, "request_api", side_effect=api):
            return app.execute_approved(app.parse_request(body()), 7)

    def test_revoke_before_post(self):
        for change in (dict(labels=[]), dict(state="closed"), dict(title="edited"),
                       dict(body="edited"), dict(user={"login":"other"}), dict(id=8), dict(pull_request={})):
            with self.subTest(change=change), self.assertRaises(app.FactoryError):
                self.exercise(change)
            self.assertEqual((self.reads, self.posts), (2, 0))

    def test_rerun(self):
        with self.assertRaises(app.FactoryError):
            self.exercise(attempt="2")
        self.assertEqual((self.reads, self.posts), (0, 0))

    def test_uncertain_does_not_retry(self):
        for fail in ("timeout", "id"):
            with self.assertRaisesRegex(app.FactoryError, "成否不明"):
                self.exercise(fail=fail)
            self.assertEqual(self.posts, 1)

    def test_read_back(self):
        self.assertTrue(self.exercise()[1])
        self.assertEqual((self.reads, self.posts), (2, 1))
