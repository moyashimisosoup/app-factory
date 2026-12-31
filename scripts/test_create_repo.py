"""Offline tests: no real GitHub credentials or repositories are used."""
import json
import unittest
from unittest.mock import patch

import create_repo as app


def body(**overrides):
    data = {
        "schema_version": 2,
        "repo_name": "sample-learning-tool",
        "app_name": "学習アプリ",
        "description": "学習教材を作る小さなWebアプリ",
        "visibility": "private",
        "decision": "adopted",
        "public_intake_ack": True,
    }
    data.update(overrides)
    return app.MARKER + "\n~~~json\n" + json.dumps(data, ensure_ascii=False) + "\n~~~"


class ParseTests(unittest.TestCase):
    def test_valid_private_adoption(self):
        v = app.parse_request(body())
        self.assertEqual(v.repo_name, "sample-learning-tool")

    def test_reject_missing_public_acknowledgement(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(public_intake_ack=False))

    def test_reject_legacy_private_intake_schema(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(schema_version=1))

    def test_reject_public_in_legacy_schema(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(visibility="public"))

    def test_valid_public_request_requires_v3_explicit_ack(self):
        v = app.parse_request(body(schema_version=3, visibility="public", public_repo_ack=True))
        self.assertEqual(v.visibility, "public")

    def test_reject_public_without_ack(self):
        for flag in (None, False, "true", 1):
            with self.subTest(flag=flag), self.assertRaises(app.FactoryError):
                app.parse_request(body(schema_version=3, visibility="public", public_repo_ack=flag))

    def test_reject_schema3_private_and_extra_fields(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(schema_version=3, visibility="private", public_repo_ack=True))
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(schema_version=2, visibility="private", public_repo_ack=True))

    def test_reject_public_without_issue_ack(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(schema_version=3, visibility="public", public_repo_ack=True, public_intake_ack=False))

    def test_reject_unadopted(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(decision="idea"))

    def test_reject_unknown_fields(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(secret="NEVER INCLUDE ME"))

    def test_reject_reserved_and_unsafe_slugs(self):
        for slug in ["app-factory", "session-deck", "example-learning-tool", "UPPER", "../bad", "aa", "-bad", "bad-", "bad name"]:
            with self.subTest(slug=slug), self.assertRaises(app.FactoryError):
                app.parse_request(body(repo_name=slug))

    def test_reject_multiple_request_blocks(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(body() + body(repo_name="another-app"))

    def test_reject_control_chars(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(description="one\nanother"))

    def test_reject_invalid_json(self):
        with self.assertRaises(app.FactoryError):
            app.parse_request(app.MARKER + "\n~~~json\n{missing}\n~~~")

    def test_reject_duplicate_json_keys(self):
        ambiguous = app.MARKER + '\n~~~json\n' + (
            '{"schema_version":2,"repo_name":"sample-learning-tool",'
            '"app_name":"学習アプリ","description":"test","visibility":"public",'
            '"visibility":"private","decision":"adopted","public_intake_ack":true}'
        ) + '\n~~~'
        with self.assertRaisesRegex(app.FactoryError, "Duplicate JSON"):
            app.parse_request(ambiguous)

    def test_reject_trailing_secret_not_in_block(self):
        # Other issue prose is ignored; never printed by the worker.
        parsed = app.parse_request("some notes\n" + body() + "\nsecret prose")
        self.assertEqual(parsed.repo_name, "sample-learning-tool")


class ApprovalLockTests(unittest.TestCase):
    def setUp(self):
        self.data = app.parse_request(body())
        self.issue = 42
        self.expected = "<!-- APP_FACTORY_APPROVAL_LOCK_V1 issue=42 repo=sample-learning-tool -->"
        self.bot = {"user": {"login": "github-actions[bot]"}, "body": self.expected}

    @patch.object(app, "request_api")
    def test_first_approval_stamps_lock_and_reads_back(self, api):
        api.side_effect = [(200, []), (201, {"id": 1}), (200, [self.bot])]
        app.ensure_approval_lock(self.data, self.issue, "test-issue-token")
        self.assertEqual([call.args[1] for call in api.call_args_list], ["GET", "POST", "GET"])
        self.assertIn(self.expected, api.call_args_list[1].args[3]["body"])

    @patch.object(app, "request_api")
    def test_same_issue_and_same_slug_blocks_retry(self, api):
        api.return_value = (200, [self.bot])
        with self.assertRaises(app.FactoryError):
            app.ensure_approval_lock(self.data, self.issue, "test-issue-token")
        self.assertEqual(api.call_count, 1)

    @patch.object(app, "request_api")
    def test_modified_slug_after_approval_is_rejected(self, api):
        api.return_value = (200, [self.bot])
        other = app.parse_request(body(repo_name="another-learning-tool"))
        with self.assertRaisesRegex(app.FactoryError, "different approval lock"):
            app.ensure_approval_lock(other, self.issue, "test-issue-token")
        self.assertEqual(api.call_count, 1)

    @patch.object(app, "request_api")
    def test_public_request_cannot_reuse_private_approval_lock(self, api):
        api.return_value = (200, [self.bot])
        public = app.parse_request(body(schema_version=3, visibility="public", public_repo_ack=True))
        with self.assertRaisesRegex(app.FactoryError, "different approval lock"):
            app.ensure_approval_lock(public, self.issue, "test-issue-token")

    @patch.object(app, "request_api")
    def test_public_approval_lock_records_visibility(self, api):
        public = app.parse_request(body(schema_version=3, visibility="public", public_repo_ack=True))
        record = {"user": {"login": "github-actions[bot]"},
                  "body": "<!-- APP_FACTORY_APPROVAL_LOCK_V1 issue=42 repo=sample-learning-tool visibility=public -->"}
        api.side_effect = [(200, []), (201, {"id": 1}), (200, [record])]
        app.ensure_approval_lock(public, self.issue, "test-issue-token")
        self.assertIn("visibility=public", api.call_args_list[1].args[3]["body"])

    @patch.object(app, "request_api")
    def test_full_page_with_no_lock_fails_closed(self, api):
        api.return_value = (200, [{"user":{"login":"someone"},"body":"hello"}] * 100)
        with self.assertRaisesRegex(app.FactoryError, "Too many"):
            app.ensure_approval_lock(self.data, self.issue, "test-issue-token")

    @patch.object(app, "request_api")
    def test_lock_not_persisted_prevents_repo_creation(self, api):
        api.side_effect = [(200, []), (201, {"id": 1}), (200, [])]
        with self.assertRaisesRegex(app.FactoryError, "readback failed"):
            app.ensure_approval_lock(self.data, self.issue, "test-issue-token")

    def test_missing_issue_token_fails_closed(self):
        with self.assertRaisesRegex(app.FactoryError, "APP_FACTORY_ISSUE_TOKEN"):
            app.ensure_approval_lock(self.data, self.issue, "")


class GitHubCalls(unittest.TestCase):
    def setUp(self):
        self.payload = app.parse_request(body())
        self.issue = 42

    @patch.object(app, "request_api")
    def test_create_private_with_idempotency_marker(self, req):
        req.side_effect = [
            (200, {"login": "moyashimisosoup"}),
            (404, None),
            (201, {"id": 123, "full_name": "moyashimisosoup/sample-learning-tool",
                   "private": True, "html_url": "https://github.com/moyashimisosoup/sample-learning-tool"}),
            (200, {"id": 123, "full_name": "moyashimisosoup/sample-learning-tool",
                   "private": True, "html_url": "https://github.com/moyashimisosoup/sample-learning-tool"}),
        ]
        url, created = app.create_repository(self.payload, self.issue, "dummy-not-real", before_post=lambda: None)
        self.assertTrue(created)
        self.assertTrue(url.endswith("sample-learning-tool"))
        method, path, created_payload = req.call_args_list[2].args[1:]
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/user/repos")
        self.assertIs(created_payload["private"], True)
        self.assertIs(created_payload["auto_init"], True)
        self.assertEqual(created_payload["homepage"], "https://github.com/moyashimisosoup/app-factory/issues/42")

    @patch.object(app, "request_api")
    def test_create_explicitly_public_with_marker(self, req):
        public = app.parse_request(body(schema_version=3, visibility="public", public_repo_ack=True))
        req.side_effect = [
            (200, {"login": "moyashimisosoup"}),
            (404, None),
            (201, {"id": 123, "full_name": "moyashimisosoup/sample-learning-tool",
                   "private": False, "html_url": "https://github.com/moyashimisosoup/sample-learning-tool"}),
            (200, {"id": 123, "full_name": "moyashimisosoup/sample-learning-tool",
                   "private": False, "html_url": "https://github.com/moyashimisosoup/sample-learning-tool"}),
        ]
        url, created = app.create_repository(public, self.issue, "dummy-not-real", before_post=lambda: None)
        self.assertTrue(created)
        self.assertEqual(url, "https://github.com/moyashimisosoup/sample-learning-tool")
        self.assertIs(req.call_args_list[2].args[3]["private"], False)

    @patch.object(app, "request_api")
    def test_reject_wrong_visibility_response(self, req):
        public = app.parse_request(body(schema_version=3, visibility="public", public_repo_ack=True))
        req.side_effect = [
            (200, {"login": "moyashimisosoup"}),
            (404, None),
            (201, {"full_name": "moyashimisosoup/sample-learning-tool", "private": True}),
        ]
        with self.assertRaisesRegex(app.FactoryError, "visibility"):
            app.create_repository(public, self.issue, "dummy-not-real", before_post=lambda: None)

    @patch.object(app, "request_api")
    def test_public_safe_retry(self, req):
        public = app.parse_request(body(schema_version=3, visibility="public", public_repo_ack=True))
        req.side_effect = [
            (200, {"login": "moyashimisosoup"}),
            (200, {"full_name": "moyashimisosoup/sample-learning-tool", "private": False, "homepage": "https://github.com/moyashimisosoup/app-factory/issues/42",
                   "html_url": "https://github.com/moyashimisosoup/sample-learning-tool"}),
        ]
        _, created = app.create_repository(public, self.issue, "dummy-not-real", before_post=lambda: None)
        self.assertFalse(created)
        self.assertEqual(req.call_count, 2)

    @patch.object(app, "request_api")
    def test_no_create_when_existing_repo_is_unrelated(self, req):
        req.side_effect = [
            (200, {"login": "moyashimisosoup"}),
            (200, {"private": True, "homepage": "https://example.com/not-the-issue"}),
        ]
        with self.assertRaises(app.FactoryError):
            app.create_repository(self.payload, self.issue, "dummy-not-real", before_post=lambda: None)
        self.assertEqual(req.call_count, 2)

    @patch.object(app, "request_api")
    def test_retry_of_same_issue_is_noop(self, req):
        req.side_effect = [
            (200, {"login": "moyashimisosoup"}),
            (200, {"full_name": "moyashimisosoup/sample-learning-tool", "private": True,
                   "homepage": "https://github.com/moyashimisosoup/app-factory/issues/42",
                   "html_url": "https://github.com/moyashimisosoup/sample-learning-tool"}),
        ]
        _, created = app.create_repository(self.payload, self.issue, "dummy-not-real", before_post=lambda: None)
        self.assertFalse(created)
        self.assertEqual(req.call_count, 2)

    @patch.object(app, "request_api")
    def test_wrong_account_never_creates(self, req):
        req.return_value = (200, {"login": "yama-books"})
        with self.assertRaises(app.FactoryError):
            app.create_repository(self.payload, self.issue, "dummy-not-real", before_post=lambda: None)
        self.assertEqual(req.call_count, 1)

    def test_missing_credentials_fail_closed(self):
        with self.assertRaises(app.FactoryError):
            app.create_repository(self.payload, self.issue, "", before_post=lambda: None)



class TargetOwnerTests(unittest.TestCase):
    def test_v4_public_yama_books_requires_explicit_ack(self):
        value = app.parse_request(body(schema_version=4, target_owner="yama-books",
                                       visibility="public", public_repo_ack=True))
        self.assertEqual((value.target_owner, value.visibility), ("yama-books", "public"))
        for bad in (False, None, "true", 1):
            with self.subTest(bad=bad), self.assertRaises(app.FactoryError):
                app.parse_request(body(schema_version=4, target_owner="yama-books",
                                       visibility="public", public_repo_ack=bad))

    def test_v4_private_yama_books(self):
        v = app.parse_request(body(schema_version=4, target_owner="yama-books"))
        self.assertEqual((v.target_owner, v.visibility), ("yama-books", "private"))

    def test_v4_reject_other_owners_and_unapproved_fields(self):
        for target in ("moyashimisosoup", "another-owner", "../yama-books", ""):
            with self.subTest(target=target), self.assertRaises(app.FactoryError):
                app.parse_request(body(schema_version=4, target_owner=target,
                                       visibility="public", public_repo_ack=True))
        with self.assertRaises(app.FactoryError):
            app.parse_request(body(schema_version=4, target_owner="yama-books",
                                   visibility="public", public_repo_ack=True, secret="x"))

    def test_legacy_schemas_cannot_redirect_owner(self):
        for v in (2, 3):
            with self.subTest(v=v), self.assertRaises(app.FactoryError):
                app.parse_request(body(schema_version=v, target_owner="yama-books",
                                       **({"visibility": "public", "public_repo_ack": True} if v == 3 else {})))

    @patch.object(app, "request_api")
    def test_v4_lock_binds_target_owner(self, api):
        v = app.parse_request(body(schema_version=4, target_owner="yama-books",
                                   visibility="public", public_repo_ack=True))
        expected = "<!-- APP_FACTORY_APPROVAL_LOCK_V1 issue=42 repo=sample-learning-tool visibility=public owner=yama-books -->"
        bot = {"user": {"login": "github-actions[bot]"}, "body": expected}
        api.side_effect = [(200, []), (201, {"id": 1}), (200, [bot])]
        app.ensure_approval_lock(v, 42, "test-issue-token")
        self.assertIn(expected, api.call_args_list[1].args[3]["body"])

    @patch.object(app, "request_api")
    def test_approval_lock_rejects_owner_change(self, api):
        v = app.parse_request(body(schema_version=4, target_owner="yama-books",
                                   visibility="public", public_repo_ack=True))
        default_record = {"user": {"login": "github-actions[bot]"},
                          "body": "<!-- APP_FACTORY_APPROVAL_LOCK_V1 issue=42 repo=sample-learning-tool visibility=public -->"}
        api.return_value = (200, [default_record])
        with self.assertRaisesRegex(app.FactoryError, "different approval lock"):
            app.ensure_approval_lock(v, 42, "test-issue-token")

    @patch.object(app, "request_api")
    def test_create_yama_books_public_with_identity_check(self, api):
        v = app.parse_request(body(schema_version=4, target_owner="yama-books",
                                   visibility="public", public_repo_ack=True))
        api.side_effect = [
            (200, {"login": "yama-books"}),
            (404, None),
            (201, {"id": 123, "full_name": "yama-books/sample-learning-tool", "private": False,
                   "html_url": "https://github.com/yama-books/sample-learning-tool"}),
            (200, {"id": 123, "full_name": "yama-books/sample-learning-tool", "private": False,
                   "html_url": "https://github.com/yama-books/sample-learning-tool"}),
        ]
        url, created = app.create_repository(v, 42, "yama-owner-credential", before_post=lambda: None)
        self.assertTrue(created)
        self.assertEqual(url, "https://github.com/yama-books/sample-learning-tool")
        self.assertEqual(api.call_args_list[1].args[2], "/repos/yama-books/sample-learning-tool")
        self.assertEqual(api.call_args_list[2].args[2], "/user/repos")

    @patch.object(app, "request_api")
    def test_yama_books_cannot_use_default_owner_token(self, api):
        v = app.parse_request(body(schema_version=4, target_owner="yama-books",
                                   visibility="public", public_repo_ack=True))
        api.return_value = (200, {"login": "moyashimisosoup"})
        with self.assertRaisesRegex(app.FactoryError, "identity"):
            app.create_repository(v, 42, "wrong-owner-token", before_post=lambda: None)
        self.assertEqual(api.call_count, 1)

    @patch.object(app, "request_api")
    def test_existing_other_owner_cannot_be_accepted(self, api):
        v = app.parse_request(body(schema_version=4, target_owner="yama-books",
                                   visibility="public", public_repo_ack=True))
        api.side_effect = [
            (200, {"login": "yama-books"}),
            (200, {"full_name": "moyashimisosoup/sample-learning-tool",
                   "private": False, "homepage": "https://github.com/moyashimisosoup/app-factory/issues/42",
                   "html_url": "https://github.com/moyashimisosoup/sample-learning-tool"}),
        ]
        with self.assertRaisesRegex(app.FactoryError, "already exists"):
            app.create_repository(v, 42, "yama-owner-credential", before_post=lambda: None)

if __name__ == "__main__":
    unittest.main()
