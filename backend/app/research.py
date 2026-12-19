import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlparse

from . import config

_cached_key = None
_CURRENT_SIGNAL = re.compile(
    r"\b(latest|breaking|today'?s?|today|current(?:ly)?|recent(?:ly)?|newest|now|right now|as of|this week|this month|this year|up[- ]to[- ]date)\b",
    re.IGNORECASE,
)
_FACT_QUESTION = re.compile(r"\b(who|what|which|when|where|how|name of|status of)\b", re.IGNORECASE)
_OFFICE_HOLDER = re.compile(
    r"\b(chief minister|prime minister|president|governor|mayor|minister|cm\b|ceo|leader|head of|office holder)\b",
    re.IGNORECASE,
)
_TIME_SENSITIVE_SUBJECT = re.compile(
    r"\b(chief minister|prime minister|president|governor|mayor|minister|cm\b|ceo|leader|head of|office holder|"
    r"exchange rate|currency|price|weather|forecast|score|result|election|law|policy|government|official|"
    r"population|ranking|version|market|interest rate|flight|schedule)\b",
    re.IGNORECASE,
)
_NEWS_TOPIC = re.compile(r"\b(news|headlines?|current affairs|breaking news)\b", re.IGNORECASE)
_STALE_OR_LOW_QUALITY_DOMAINS = {
    "youtube.com", "wikipedia.org", "wikiwand.com", "en-academic.com",
}


def _official_domains(query: str) -> list[str]:
    normalized = query.lower()
    if ("punjab" in normalized and "pakistan" in normalized
            and re.search(r"\b(chief minister|cm)\b", normalized)):
        return ["cm.punjab.gov.pk"]
    return []


class _PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.hidden_depth += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"} and self.hidden_depth:
            self.hidden_depth -= 1

    def handle_data(self, data):
        if not self.hidden_depth and data.strip():
            self.parts.append(data.strip())


def _official_page(query: str) -> dict | None:
    if not _official_domains(query):
        return None
    url = "https://cm.punjab.gov.pk/chief-ministers"
    request = urllib.request.Request(url, headers={"User-Agent": "Madad/1.0 (official-source lookup)"})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            parser = _PageText()
            parser.feed(response.read(1_000_000).decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError):
        return None
    text = " ".join(parser.parts)
    marker = text.lower().find("our chief ministers")
    if marker < 0:
        return None
    content = text[marker:marker + 5000]
    if "current" not in content.lower() or "chief minister" not in content.lower():
        return None
    return {"title": "Our Chief Ministers · Office of the Chief Minister of Punjab",
            "url": url, "published_date": None, "content": content}


def is_latest_news_query(query: str) -> bool:
    """Use news-indexed, date-aware results for news and current office-holder questions."""
    return bool(_NEWS_TOPIC.search(query) or (_CURRENT_SIGNAL.search(query) and _OFFICE_HOLDER.search(query)))


def is_current_info_query(query: str) -> bool:
    """Recognize time-sensitive fact questions that need a live web lookup."""
    if not _CURRENT_SIGNAL.search(query):
        return False
    return bool(_FACT_QUESTION.search(query) or _TIME_SENSITIVE_SUBJECT.search(query))


def _api_key() -> str:
    global _cached_key
    if config.TAVILY_API_KEY:
        return config.TAVILY_API_KEY
    if not config.TAVILY_SECRET_ARN:
        return ""
    if _cached_key is None:
        import boto3
        from botocore.exceptions import ClientError
        try:
            secret = boto3.client("secretsmanager", region_name=config.REGION).get_secret_value(
                SecretId=config.TAVILY_SECRET_ARN
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "ResourceNotFoundException":
                raise
            return ""
        value = secret.get("SecretString", "")
        if value:
            _cached_key = value
    return _cached_key or ""


def search(query: str, api_key: str | None = None, max_results: int = 5, *,
           topic: str = "general", time_range: str | None = None) -> list[dict]:
    primary_source = _official_page(query)
    if primary_source:
        return [primary_source]
    key = api_key if api_key is not None else _api_key()
    if not key:
        raise RuntimeError("Live news search is not configured. Add a Tavily API key to the Madad Tavily secret in AWS Secrets Manager.")
    search_query = query
    if topic == "news":
        as_of = datetime.now(timezone.utc).date().isoformat()
        search_query = f"{query} current status latest developments as of {as_of}"
    official_domains = _official_domains(query)
    if official_domains:
        search_query += " Our Chief Ministers current tenure site:cm.punjab.gov.pk/chief-ministers"
    payload = {"api_key": key, "query": search_query, "search_depth": "basic",
               "max_results": max_results, "include_answer": False, "include_raw_content": False, "topic": topic}
    if official_domains:
        payload["include_domains"] = official_domains
    if time_range:
        payload["time_range"] = time_range
    def fetch(search_payload: dict) -> dict:
        search_request = urllib.request.Request("https://api.tavily.com/search", data=json.dumps(search_payload).encode(),
                                                headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(search_request, timeout=12) as response:
                return json.loads(response.read(1_000_000))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError("The web research provider could not be reached. No live research was performed.") from exc

    search_payload = payload
    response_payload = fetch(search_payload)
    if official_domains and not any(
        (urlparse(item.get("url", "")).hostname or "").lower().endswith("cm.punjab.gov.pk")
        for item in response_payload.get("results", [])
    ):
        search_payload = {key: value for key, value in payload.items() if key != "include_domains"}
        response_payload = fetch(search_payload)
    results = []
    for item in response_payload.get("results", [])[:max_results]:
        url = item.get("url", "")
        if url.startswith(("https://", "http://")):
            hostname = (urlparse(url).hostname or "").lower()
            if any(hostname == domain or hostname.endswith("." + domain) for domain in _STALE_OR_LOW_QUALITY_DOMAINS):
                continue
            results.append({"title": str(item.get("title", "Untitled"))[:300], "url": url,
                            "published_date": item.get("published_date"), "content": str(item.get("content", ""))[:5000]})
    return results
