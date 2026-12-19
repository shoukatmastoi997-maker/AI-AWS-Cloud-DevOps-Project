"""Request parsing and validation shared by Lambda routes."""

import base64
import json

from . import config
from .prompts import SUBJECTS


def parse_body(event: dict) -> dict:
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    if len(raw.encode("utf-8")) > config.MAX_REQUEST_BYTES:
        raise ValueError("Request body is too large.")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Request body must be a JSON object.")
    return value


def validate_pdf_request(data: dict) -> tuple[str, str, list[dict]]:
    title = data.get("title", "Madad study notes")
    content = data.get("content", "")
    if not isinstance(title, str) or not isinstance(content, str) or not content.strip():
        raise ValueError("Provide a title and non-empty content.")
    if len(content) > config.MAX_PDF_CHARS:
        raise OverflowError("PDF content is too long. Split it into shorter study documents.")
    sources = data.get("sources", [])
    if not isinstance(sources, list) or len(sources) > 20 or any(not isinstance(item, dict) for item in sources):
        raise ValueError("Sources must be a list of up to 20 source objects.")
    return title[:200], content, sources


def validate_ask_request(data: dict) -> tuple[str, str, str, list[dict], str | None]:
    question = data.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question is required.")
    question = question.strip()
    if len(question) > config.MAX_QUESTION_CHARS:
        raise OverflowError(f"Question is too long (maximum {config.MAX_QUESTION_CHARS} characters).")
    mode = data.get("mode", "general")
    if not isinstance(mode, str) or mode not in {"general", "css", "research", "news"}:
        raise ValueError("Mode must be general, research, or news.")
    subject = data.get("subject", "")
    if not isinstance(subject, str) or (subject and subject not in SUBJECTS):
        raise ValueError("Unknown CSS subject.")
    history = data.get("history", [])
    if not isinstance(history, list) or len(history) > 10 or any(not isinstance(item, dict) for item in history):
        raise ValueError("History must be a list of up to 10 messages.")
    model_id = data.get("model_id")
    if model_id is not None and (not isinstance(model_id, str) or not model_id or len(model_id) > 300):
        raise ValueError("Model selection is invalid.")
    return question, mode, subject, history, model_id
