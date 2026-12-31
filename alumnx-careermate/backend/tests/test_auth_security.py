import json
import io
import os
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["AUTH_SECRET_KEY"] = secrets.token_urlsafe(48)
_test_root = tempfile.TemporaryDirectory()
os.environ["CAREERMATE_DB_PATH"] = str(Path(_test_root.name) / "initial.db")
os.environ["ADMIN_EMAILS"] = "owner@example.test"

import jwt
from fastapi.testclient import TestClient
from docx import Document
from fastapi import HTTPException

from app import database
from app.main import app
from app.services.authentication import TOKEN_ISSUER
from app.services.job_ranking import rank_jobs
from app.services.mcp_jobs import call_jobs_tool
from app.services.mcp_jobs import normalize_jobs
from app.services.gemini_integration import _usage_counts


PASSWORD = "TestPassphrase!2026"
BACKEND_DIR = Path(__file__).resolve().parents[1]


def create_test_pdf() -> bytes:
    lines = [
        "Alex Example",
        "alex@example.test",
        "Phone: +1 555 123 4567",
        "Education",
        "B.S. Computer Science",
        "Skills",
        "Python SQL React",
        "Projects",
        "Built a portfolio analytics dashboard.",
    ]
    commands = ["BT /F1 12 Tf 20 380 Td"]
    for index, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if index:
            commands.append("0 -16 Td")
        commands.append(f"({escaped}) Tj")
    commands.append("ET")
    stream = "\n".join(commands).encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 400] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n"
        + stream
        + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, document_object in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode() + document_object + b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(pdf)


class AuthenticationSecurityTests(unittest.TestCase):
    def setUp(self):
        self.database_dir = tempfile.TemporaryDirectory()
        database.DB_PATH = Path(self.database_dir.name) / "careermate.db"
        database.initialize_database()
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.database_dir.cleanup()

    def signup(self, email="owner@example.test"):
        response = self.client.post(
            "/api/auth/signup",
            json={"email": email, "password": PASSWORD, "display_name": "Test User"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def headers(self, result):
        return {"Authorization": f"Bearer {result['access_token']}"}

    def test_signup_login_and_duplicate_account(self):
        created = self.signup()
        self.assertEqual(created["user"]["role"], "user")
        self.assertEqual(
            self.client.post(
                "/api/auth/signup",
                json={"email": "OWNER@example.test", "password": PASSWORD},
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={"email": "owner@example.test", "password": "WrongPassword!2026"},
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json={"email": "missing@example.test", "password": PASSWORD},
            ).status_code,
            401,
        )
        login = self.client.post(
            "/api/auth/login",
            json={"email": "OWNER@example.test", "password": PASSWORD},
        )
        self.assertEqual(login.status_code, 200, login.text)
        self.assertEqual(
            self.client.get("/api/auth/me", headers=self.headers(login.json())).json()["role"],
            "user",
        )

    def test_user_data_and_admin_routes_are_scoped(self):
        owner = self.signup()
        other = self.signup("other@example.test")
        with database.get_connection() as connection:
            connection.execute(
                "INSERT INTO conversations (id, user_id, title) VALUES (?, ?, ?)",
                ("owner-chat", owner["user"]["id"], "Private"),
            )
        owner_headers = self.headers(owner)
        other_headers = self.headers(other)
        self.assertEqual(self.client.get("/api/chat/conversations").status_code, 401)
        self.assertEqual(
            self.client.get("/api/chat/conversations/owner-chat", headers=owner_headers).status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/api/chat/conversations/owner-chat", headers=other_headers).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                "/api/analytics/feedback",
                headers=other_headers,
                json={"conversation_id": "owner-chat", "rating": "happy"},
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get("/api/analytics/dashboard", headers=owner_headers).status_code,
            403,
        )

    def test_admin_requires_operator_cli_promotion(self):
        account = self.signup()
        process_env = os.environ.copy()
        process_env["CAREERMATE_DB_PATH"] = str(database.DB_PATH)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "app.cli",
                "promote-admin",
                "owner@example.test",
            ],
            cwd=BACKEND_DIR,
            env=process_env,
            check=True,
            capture_output=True,
            text=True,
        )
        headers = self.headers(account)
        self.assertEqual(self.client.get("/api/auth/me", headers=headers).json()["role"], "admin")
        self.assertEqual(self.client.get("/api/analytics/dashboard", headers=headers).status_code, 200)

    def test_dashboard_separates_human_rating_from_ai_sentiment(self):
        account = self.signup()
        headers = self.headers(account)
        chat = self.client.post(
            "/api/chat",
            headers=headers,
            json={"message": "Who founded Alumnx AI Labs?"},
        )
        self.assertEqual(chat.status_code, 200, chat.text)
        conversation_id = chat.json()["conversation_id"]
        feedback = self.client.post(
            "/api/analytics/feedback",
            headers=headers,
            json={
                "conversation_id": conversation_id,
                "rating": "happy",
                "comment": "That answer was bad and wrong.",
            },
        )
        self.assertEqual(feedback.status_code, 200, feedback.text)
        self.assertEqual(feedback.json()["ai_sentiment"], "unhappy")

        process_env = os.environ.copy()
        process_env["CAREERMATE_DB_PATH"] = str(database.DB_PATH)
        subprocess.run(
            [sys.executable, "-m", "app.cli", "promote-admin", "owner@example.test"],
            cwd=BACKEND_DIR,
            env=process_env,
            check=True,
            capture_output=True,
            text=True,
        )
        dashboard = self.client.get("/api/analytics/dashboard", headers=headers)
        self.assertEqual(dashboard.status_code, 200, dashboard.text)
        metrics = dashboard.json()
        self.assertEqual(metrics["total_conversations"], 1)
        self.assertEqual(metrics["human_feedback"]["happy"], 1)
        self.assertEqual(metrics["ai_evaluated_sentiment"]["unhappy"], 1)
        self.assertEqual(metrics["tokens"]["total"], 0)
        self.assertEqual(metrics["operation_usage"][0]["usage_source"], "not_applicable")

    def test_expired_and_tampered_tokens_are_rejected(self):
        account = self.signup()
        expired = jwt.encode(
            {
                "sub": account["user"]["id"],
                "iss": TOKEN_ISSUER,
                "iat": int(time.time()) - 7200,
                "exp": int(time.time()) - 3600,
            },
            os.environ["AUTH_SECRET_KEY"],
            algorithm="HS256",
        )
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                headers={"Authorization": f"Bearer {expired}"},
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.get(
                "/api/auth/me",
                headers={"Authorization": f"Bearer {account['access_token']}x"},
            ).status_code,
            401,
        )

    def test_resume_rejects_mismatched_and_unsupported_files(self):
        account = self.signup()
        headers = self.headers(account)
        mismatched = self.client.post(
            "/api/resume/analyze",
            headers=headers,
            files={"file": ("resume.pdf", b"not a PDF", "application/pdf")},
        )
        self.assertEqual(mismatched.status_code, 415)
        unsupported = self.client.post(
            "/api/resume/analyze",
            headers=headers,
            files={"file": ("resume.exe", b"data", "application/octet-stream")},
        )
        self.assertEqual(unsupported.status_code, 400)

    def test_chat_uses_explicit_fallback_when_official_sources_do_not_answer(self):
        account = self.signup()
        response = self.client.post(
            "/api/chat",
            headers=self.headers(account),
            json={"message": "What is Alumnx's published office address on Mars?"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(
            result["answer"],
            "That information is not available in the Alumnx Knowledge Base.",
        )
        self.assertEqual(result["source"], "knowledge-base-no-match")
        self.assertEqual(result["usage_source"], "not_applicable")
        self.assertEqual(result["output_tokens"], 0)
        history = self.client.get(
            f"/api/chat/conversations/{result['conversation_id']}",
            headers=self.headers(account),
        )
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json()["messages"]), 2)

    def test_chat_answers_with_verified_official_source_and_persists_citation(self):
        account = self.signup()
        response = self.client.post(
            "/api/chat",
            headers=self.headers(account),
            json={"message": "Who founded Alumnx AI Labs?"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertIn("Vijender Pochampally", result["answer"])
        self.assertIn("https://alumnx.com/about-us", result["answer"])
        history = self.client.get(
            f"/api/chat/conversations/{result['conversation_id']}",
            headers=self.headers(account),
        )
        self.assertEqual(history.status_code, 200)
        self.assertIn(
            "https://alumnx.com/about-us",
            history.json()["messages"][-1]["content"],
        )

    def test_chat_returns_program_pricing_with_official_citation(self):
        account = self.signup()
        response = self.client.post(
            "/api/chat",
            headers=self.headers(account),
            json={"message": "What does the AI FDE Accelerator cost?"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        answer = response.json()["answer"]
        self.assertIn("INR 20,060", answer)
        self.assertIn("INR 25,000", answer)
        self.assertIn(
            "https://alumnx.com/programs/ai-fde-accelerator",
            answer,
        )

    def test_valid_docx_resume_returns_and_persists_extracted_analysis(self):
        account = self.signup()
        document = Document()
        document.add_paragraph("Alex Example")
        document.add_paragraph("alex@example.test")
        document.add_paragraph("+1 555 123 4567")
        document.add_heading("Education", level=1)
        document.add_paragraph("B.S. Computer Science")
        document.add_heading("Skills", level=1)
        document.add_paragraph("Python, SQL, React")
        document.add_heading("Projects", level=1)
        document.add_paragraph("Built a portfolio analytics dashboard.")
        file_buffer = io.BytesIO()
        document.save(file_buffer)

        response = self.client.post(
            "/api/resume/analyze",
            headers=self.headers(account),
            files={
                "file": (
                    "resume.docx",
                    file_buffer.getvalue(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        analysis = response.json()["analysis"]
        self.assertEqual(analysis["name"], "Alex Example")
        self.assertEqual(analysis["email"], "alex@example.test")
        self.assertIn("python", analysis["skills"])
        self.assertEqual(analysis["education"], ["B.S. Computer Science"])
        with database.get_connection() as connection:
            row = connection.execute(
                "SELECT user_id, analysis_json FROM resume_analyses"
            ).fetchone()
        self.assertEqual(row["user_id"], account["user"]["id"])
        self.assertIn("Alex Example", row["analysis_json"])

    def test_valid_pdf_resume_returns_extracted_analysis(self):
        account = self.signup()
        response = self.client.post(
            "/api/resume/analyze",
            headers=self.headers(account),
            files={"file": ("resume.pdf", create_test_pdf(), "application/pdf")},
        )
        self.assertEqual(response.status_code, 200, response.text)
        analysis = response.json()["analysis"]
        self.assertEqual(analysis["name"], "Alex Example")
        self.assertEqual(analysis["email"], "alex@example.test")
        self.assertIn("python", analysis["skills"])

    def test_gemini_resume_analysis_is_opt_in_redacted_and_usage_tracked(self):
        account = self.signup()
        document = Document()
        document.add_paragraph("Alex Example")
        document.add_paragraph("alex@example.test")
        document.add_paragraph("+1 555 123 4567")
        document.add_heading("Skills", level=1)
        document.add_paragraph("Python, SQL")
        file_buffer = io.BytesIO()
        document.save(file_buffer)
        response_body = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "strengths": ["Python project experience"],
                            "missing_skills": ["Cloud deployment"],
                            "career_suggestions": ["Add project outcomes"],
                            "suitable_job_roles": ["Python Developer"],
                        })
                    }]
                }
            }],
            "usageMetadata": {"promptTokenCount": 123, "candidatesTokenCount": 45},
        }

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return None

            def read(self):
                return json.dumps(response_body).encode("utf-8")

        def fake_urlopen(request, timeout):
            self.assertEqual(timeout, 30)
            prompt = json.loads(request.data)["contents"][0]["parts"][0]["text"]
            self.assertNotIn("Alex Example", prompt)
            self.assertNotIn("alex@example.test", prompt)
            self.assertNotIn("555 123 4567", prompt)
            return FakeResponse()

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch(
                "app.services.gemini_integration.urllib.request.urlopen",
                side_effect=fake_urlopen,
            ):
                response = self.client.post(
                    "/api/resume/analyze",
                    headers=self.headers(account),
                    data={"use_ai": "true"},
                    files={
                        "file": (
                            "resume.docx",
                            file_buffer.getvalue(),
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        )
                    },
                )
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["analysis_mode"], "gemini")
        self.assertEqual(result["analysis"]["suitable_job_roles"], ["Python Developer"])
        self.assertEqual(result["token_usage"]["input_tokens"], 123)
        self.assertEqual(result["token_usage"]["output_tokens"], 45)
        with database.get_connection() as connection:
            usage = connection.execute(
                "SELECT input_tokens, output_tokens, usage_source FROM ai_usage "
                "WHERE operation_name = 'resume_analysis'"
            ).fetchone()
        self.assertEqual(tuple(usage), (123, 45, "actual"))
        process_env = os.environ.copy()
        process_env["CAREERMATE_DB_PATH"] = str(database.DB_PATH)
        subprocess.run(
            [sys.executable, "-m", "app.cli", "promote-admin", "owner@example.test"],
            cwd=BACKEND_DIR,
            env=process_env,
            check=True,
            capture_output=True,
            text=True,
        )
        dashboard = self.client.get(
            "/api/analytics/dashboard",
            headers=self.headers(account),
        )
        self.assertEqual(dashboard.status_code, 200, dashboard.text)
        self.assertEqual(dashboard.json()["tokens"]["input"], 123)
        self.assertEqual(dashboard.json()["tokens"]["output"], 45)
        self.assertEqual(dashboard.json()["operation_usage"][0]["operation_name"], "resume_analysis")

    def test_gemini_resume_analysis_requires_explicit_configuration(self):
        account = self.signup()
        document = Document()
        document.add_paragraph("Alex Example")
        document.add_paragraph("Python developer with several years of experience.")
        file_buffer = io.BytesIO()
        document.save(file_buffer)
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            response = self.client.post(
                "/api/resume/analyze",
                headers=self.headers(account),
                data={"use_ai": "true"},
                files={"file": ("resume.docx", file_buffer.getvalue())},
            )
        self.assertEqual(response.status_code, 503)

    def test_missing_gemini_usage_metadata_is_labeled_estimated(self):
        actual = _usage_counts(
            {"usageMetadata": {"promptTokenCount": 11, "candidatesTokenCount": 7}},
            "prompt",
            "answer",
        )
        estimated = _usage_counts({}, "a prompt without provider metadata", "an answer")
        self.assertEqual(actual, (11, 7, "actual"))
        self.assertEqual(estimated[2], "estimated")
        self.assertGreater(estimated[0], 0)
        self.assertGreater(estimated[1], 0)

    def test_job_client_blocks_non_search_tools(self):
        with self.assertRaises(HTTPException) as context:
            call_jobs_tool("post_job", {})
        self.assertEqual(context.exception.status_code, 400)

    def test_job_ranking_does_not_award_relevance_without_overlap(self):
        ranked = rank_jobs(
            [
                {"title": "Python Developer", "company": "ExampleCo", "description": ""},
                {"title": "AI Architect", "company": "ExampleCo", "description": ""},
            ],
            skills=["Python"],
            roles=["Python Developer"],
        )
        self.assertEqual(ranked[0]["title"], "Python Developer")
        self.assertGreater(ranked[0]["match_score"], 0)
        self.assertEqual(ranked[1]["match_score"], 0)
        self.assertEqual(
            normalize_jobs([{"title": "Injected", "url": "javascript:alert(1)"}])[0]["url"],
            "",
        )


if __name__ == "__main__":
    unittest.main()
