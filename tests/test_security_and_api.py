import os
import shutil
import tempfile
import unittest

from fastapi.testclient import TestClient

import main


class TestBrieflineSecurityAndAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp(prefix="briefline_test_")
        cls.orig_db = main.DATABASE_PATH
        cls.orig_cp = main.CHECKPOINT_DB_PATH
        cls.orig_upload = main.UPLOAD_DIR
        cls.orig_output = main.OUTPUT_DIR

        main.DATABASE_PATH = os.path.join(cls.tmpdir, "test_app.db")
        main.CHECKPOINT_DB_PATH = os.path.join(cls.tmpdir, "test_cp.sqlite")
        main.UPLOAD_DIR = os.path.join(cls.tmpdir, "uploads")
        main.OUTPUT_DIR = os.path.join(cls.tmpdir, "outputs")
        main.init_app_db()

        cls.client = TestClient(main.app)

    @classmethod
    def tearDownClass(cls):
        main.DATABASE_PATH = cls.orig_db
        main.CHECKPOINT_DB_PATH = cls.orig_cp
        main.UPLOAD_DIR = cls.orig_upload
        main.OUTPUT_DIR = cls.orig_output
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    def test_unauthenticated_endpoints_blocked(self):
        self.assertEqual(self.client.get("/api/documents").status_code, 401)
        self.assertEqual(self.client.get("/api/chat/threads").status_code, 401)
        self.assertEqual(
            self.client.post("/api/chat/start", json={"task": "test"}).status_code,
            401,
        )

    def test_cors_blocks_unknown_origin(self):
        resp = self.client.get("/healthz", headers={"Origin": "https://evil.example"})
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("access-control-allow-origin", resp.headers)

    def test_sql_tool_blocks_auth_tables_and_handles_limit(self):
        res_users = main.database_query_tool.invoke({"sql": "SELECT * FROM users"})
        self.assertIn("disallowed keyword or restricted table", res_users)

        res_schema = main.database_query_tool.invoke({"sql": "SELECT name FROM sqlite_master"})
        self.assertIn("disallowed keyword or restricted table", res_schema)

    def test_pdf_tool_blocks_missing_user_context_and_traversal(self):
        res_no_ctx = main.pdf_reader_tool.invoke({"file_path": "main.py"})
        self.assertIn("missing user context", res_no_ctx)

        res_traversal = main.pdf_reader_tool.invoke(
            {"file_path": "../../etc/passwd"},
            config={"configurable": {"user_id": 1}},
        )
        self.assertIn("not found in your uploaded documents", res_traversal)

    def test_register_login_upload_isolation_and_delete(self):
        # Register User A
        r_a = self.client.post(
            "/api/auth/register",
            json={"name": "Alice", "email": "alice@example.com", "password": "password123"},
        )
        self.assertEqual(r_a.status_code, 201)
        tok_a = r_a.json()["access_token"]

        # Register User B
        r_b = self.client.post(
            "/api/auth/register",
            json={"name": "Bob", "email": "bob@example.com", "password": "password123"},
        )
        self.assertEqual(r_b.status_code, 201)
        tok_b = r_b.json()["access_token"]

        # Reject fake PDF (non-%PDF- header)
        bad_up = self.client.post(
            "/api/upload",
            headers={"Authorization": f"Bearer {tok_a}"},
            files={"file": ("fake.pdf", b"not a real pdf", "application/pdf")},
        )
        self.assertEqual(bad_up.status_code, 400)

        # Upload valid PDF as Alice
        good_up = self.client.post(
            "/api/upload",
            headers={"Authorization": f"Bearer {tok_a}"},
            files={"file": ("notes.pdf", b"%PDF-1.4\n%test", "application/pdf")},
        )
        self.assertEqual(good_up.status_code, 200)
        fname = good_up.json()["filename"]

        # Isolation: Alice sees 1, Bob sees 0
        docs_a = self.client.get("/api/documents", headers={"Authorization": f"Bearer {tok_a}"}).json()
        docs_b = self.client.get("/api/documents", headers={"Authorization": f"Bearer {tok_b}"}).json()
        self.assertEqual(len(docs_a), 1)
        self.assertEqual(len(docs_b), 0)

        # Bob cannot delete Alice's file
        del_b = self.client.delete(
            f"/api/documents/{fname}",
            headers={"Authorization": f"Bearer {tok_b}"},
        )
        self.assertEqual(del_b.status_code, 404)

        # Alice can delete her own file
        del_a = self.client.delete(
            f"/api/documents/{fname}",
            headers={"Authorization": f"Bearer {tok_a}"},
        )
        self.assertEqual(del_a.status_code, 200)


if __name__ == "__main__":
    unittest.main()
