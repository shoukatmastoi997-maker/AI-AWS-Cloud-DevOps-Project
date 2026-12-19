import json
import unittest
from unittest.mock import patch

from app.handler import lambda_handler
from app.pdf import create_pdf
from app.prompts import build_messages
from app.research import is_current_info_query
from app.validation import validate_ask_request


def make_event(path="/ask", body=None):
    return {"rawPath": path, "requestContext": {"http": {"method": "POST"}}, "body": json.dumps(body or {})}


class PromptTests(unittest.TestCase):
    def test_css_mode_includes_subject(self):
        messages = build_messages("Teach me federalism", "css", "Political Science")
        self.assertIn("CSS Study Mode", messages[-1]["content"][0]["text"])
        self.assertIn("Political Science", messages[-1]["content"][0]["text"])

    def test_history_is_limited(self):
        history = [{"role": "user", "content": str(i)} for i in range(14)]
        messages = build_messages("question", history=history)
        self.assertEqual(len(messages), 11)


class ValidationTests(unittest.TestCase):
    def test_rejects_invalid_mode(self):
        with self.assertRaisesRegex(ValueError, "Mode must be"):
            validate_ask_request({"question": "hello", "mode": "unsafe"})

    def test_current_office_holder_question_triggers_live_search(self):
        self.assertTrue(is_current_info_query("Current CM of Khyber Pakhtunkhwa"))

    def test_stable_general_question_does_not_trigger_live_search(self):
        self.assertFalse(is_current_info_query("Explain how photosynthesis works"))


class HandlerTests(unittest.TestCase):
    def test_rejects_blank_question(self):
        response = lambda_handler(make_event(body={"question": "  "}), None)
        self.assertEqual(response["statusCode"], 400)

    @patch("app.handler.generate", return_value="A clear answer.")
    def test_answer_route(self, generate):
        response = lambda_handler(make_event(body={"question": "Explain photosynthesis"}), None)
        payload = json.loads(response["body"])
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(payload["answer"], "A clear answer.")
        generate.assert_called_once()

    def test_research_without_key_is_not_fabricated(self):
        with patch("app.handler.search", side_effect=RuntimeError("Live research is not configured.")):
            response = lambda_handler(make_event(body={"question": "Latest policy?", "mode": "research"}), None)
        self.assertEqual(response["statusCode"], 503)
        self.assertIn("not configured", json.loads(response["body"])["error"])

    @patch("app.handler.generate", return_value="The current office holder is supported by source [1].")
    @patch("app.handler.search", return_value=[{"title": "Official CM profile", "url": "https://example.gov/cm",
                                                "published_date": "2026-12-01", "content": "Official information."}])
    def test_current_office_holder_uses_date_aware_live_search(self, search, generate):
        response = lambda_handler(make_event(body={"question": "Current CM of Khyber Pakhtunkhwa"}), None)
        payload = json.loads(response["body"])
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(len(payload["sources"]), 1)
        search.assert_called_once_with("Current CM of Khyber Pakhtunkhwa", topic="news")
        self.assertIn("Live web research is active", generate.call_args.args[0][-1]["content"][0]["text"])


class PdfTests(unittest.TestCase):
    def test_pdf_is_generated_with_reference(self):
        result = create_pdf("CSS Study Notes", "## Introduction\nA **useful** note.",
                            [{"title": "Official source", "url": "https://example.org/report"}])
        self.assertTrue(result.startswith(b"%PDF"))
        self.assertIn(b"/Count", result)


if __name__ == "__main__":
    unittest.main()
