import base64
import json
import logging
import re
import uuid

from . import config
from .bedrock import generate, list_models
from .pdf import create_pdf
from .prompts import build_messages
from .research import is_current_info_query, is_latest_news_query, search
from .storage import create_pdf_download, download_and_delete_pdf
from .validation import parse_body, validate_ask_request, validate_pdf_request

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def _response(status: int, payload: dict) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json", "cache-control": "no-store"},
            "body": json.dumps(payload, ensure_ascii=False)}


def _pdf_response(pdf_bytes: bytes, filename: str) -> dict:
    safe_filename = re.sub(r"[^A-Za-z0-9_.-]", "-", filename)[:90] or "madad-notes.pdf"
    return {"statusCode": 200, "isBase64Encoded": True,
            "headers": {"content-type": "application/pdf",
                        "content-disposition": f'attachment; filename="{safe_filename}"',
                        "cache-control": "no-store"},
            "body": base64.b64encode(pdf_bytes).decode("ascii")}


def _source_list(items: list[dict]) -> list[dict]:
    return [{"title": str(item.get("title", "Source"))[:300], "url": item.get("url", ""),
             "published_date": item.get("published_date")} for item in items]


def lambda_handler(event, context):
    request_id = getattr(context, "aws_request_id", str(uuid.uuid4()))
    try:
        method = event.get("requestContext", {}).get("http", {}).get("method", "POST")
        route = event.get("rawPath", "/ask").rstrip("/")

        if method == "GET" and route == "/models":
            return _response(200, {"models": list_models(), "default_model": config.BEDROCK_MODEL_ID})

        if method == "GET" and route.startswith("/pdf/download/"):
            token = event.get("pathParameters", {}).get("token") or route.rsplit("/", 1)[-1]
            try:
                pdf_bytes, filename = download_and_delete_pdf(token)
            except FileNotFoundError as exc:
                return _response(410, {"error": str(exc)})
            return _pdf_response(pdf_bytes, filename)

        if method != "POST" or route not in {"/ask", "/pdf"}:
            return _response(404, {"error": "Route not found."})
        data = parse_body(event)

        if route == "/pdf":
            title, content, sources = validate_pdf_request(data)
            pdf_bytes = create_pdf(title, content, sources)
            filename = re.sub(r"[^A-Za-z0-9_-]+", "-", title).strip("-")[:70] or "madad-notes"
            api_domain = event.get("requestContext", {}).get("domainName")
            if not api_domain:
                raise RuntimeError("The API host is not available to create a PDF link.")
            download_url = f"https://{api_domain}/pdf/download/"
            return _response(200, create_pdf_download(pdf_bytes, filename, download_url))

        question, mode, subject, history, model_id = validate_ask_request(data)
        news_search = mode == "news" or is_latest_news_query(question)
        research_enabled = (mode in {"research", "news"} or news_search
                            or is_current_info_query(question) or data.get("research") is True)
        prompt_mode = "news" if news_search else ("css" if mode == "css" else ("research" if research_enabled else "general"))
        sources = search(question, topic="news" if news_search else "general") if research_enabled else []
        if research_enabled and not sources:
            raise RuntimeError("The search provider returned no usable results. No research answer was generated.")
        messages = build_messages(question, prompt_mode, subject, history, sources)
        selected_model = model_id or config.BEDROCK_MODEL_ID
        if model_id and model_id not in {item["id"] for item in list_models()}:
            raise ValueError("Selected Bedrock model is not available for chat in this region.")
        answer = generate(messages, selected_model)
        if not answer:
            return _response(502, {"error": "The model returned an empty response. Please retry."})
        result = {"answer": answer, "sources": _source_list(sources), "request_id": request_id,
                  "model": selected_model}
        requested_pdf = re.search(
            r"\b(?:generate|create|prepare|make|give me)\b.{0,100}\bpdf\b|"
            r"\bpdf\s+for\s+(?:these|the|my)\s+notes\b|\bas\s+(?:a\s+)?pdf\b",
            question,
            re.IGNORECASE,
        )
        if data.get("generate_pdf") is True or requested_pdf:
            try:
                pdf_bytes = create_pdf(data.get("pdf_title") or question[:100], answer, sources)
                filename = re.sub(r"[^A-Za-z0-9_-]+", "-", data.get("pdf_title") or "madad-answer").strip("-")[:70] or "madad-answer"
                api_domain = event.get("requestContext", {}).get("domainName")
                if not api_domain:
                    raise RuntimeError("The API host is not available to create a PDF link.")
                download_url = f"https://{api_domain}/pdf/download/"
                result["pdf"] = create_pdf_download(pdf_bytes, filename, download_url)
            except Exception as exc:
                logger.error("PDF creation failed request_id=%s error_type=%s", request_id, type(exc).__name__)
                result["pdf_error"] = "Your answer was generated, but its PDF could not be saved. Use Download PDF to retry."
        return _response(200, result)
    except json.JSONDecodeError:
        return _response(400, {"error": "Request body must contain valid JSON."})
    except ValueError as exc:
        return _response(413 if "too large" in str(exc).lower() else 400, {"error": str(exc)})
    except OverflowError as exc:
        return _response(413, {"error": str(exc)})
    except RuntimeError as exc:
        logger.warning("Handled request failure request_id=%s reason=%s", request_id, str(exc)[:300])
        return _response(503, {"error": str(exc), "request_id": request_id})
    except Exception as exc:
        # Do not log exception text or request data; provider errors may echo user content.
        logger.error("Unhandled request error request_id=%s error_type=%s", request_id, type(exc).__name__)
        return _response(500, {"error": "An unexpected error occurred. Please retry.", "request_id": request_id})
