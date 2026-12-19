import boto3
from botocore.exceptions import ClientError
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from . import config
from .prompts import SYSTEM_PROMPT


@lru_cache(maxsize=1)
def _model_catalog() -> tuple[dict, ...]:
    """Return active text-in/text-out models exposed by Bedrock in this region."""
    client = boto3.client("bedrock", region_name=config.REGION)
    candidates: dict[str, dict] = {}
    next_token = None
    while True:
        request = {"nextToken": next_token} if next_token else {}
        page = client.list_foundation_models(**request)
        for item in page.get("modelSummaries", []):
            if ("TEXT" not in item.get("inputModalities", [])
                    or "TEXT" not in item.get("outputModalities", [])
                    or "SPEECH" in item.get("inputModalities", [])
                    or item.get("modelLifecycle", {}).get("status") != "ACTIVE"):
                continue
            model_id = item["modelId"]
            if "rerank" in model_id.lower() or "pegasus" in model_id.lower():
                continue
            if not set(item.get("inferenceTypesSupported", [])) & {"ON_DEMAND", "INFERENCE_PROFILE"}:
                continue
            candidates[model_id] = {"id": model_id, "name": item.get("modelName", model_id),
                                    "provider": item.get("providerName", "Bedrock"), "kind": "model",
                                    "inference_types": item.get("inferenceTypesSupported", [])}
        next_token = page.get("nextToken")
        if not next_token:
            break

    next_token = None
    while True:
        request = {"nextToken": next_token} if next_token else {}
        page = client.list_inference_profiles(**request)
        for item in page.get("inferenceProfileSummaries", []):
            if item.get("status") != "ACTIVE":
                continue
            profile_id = item.get("inferenceProfileId", "")
            model_ids = [model["modelArn"].rsplit("/", 1)[-1] for model in item.get("models", [])]
            if not model_ids or not any(model_id in candidates for model_id in model_ids):
                continue
            # A profile can include several regions for the same underlying model.
            base = candidates.get(model_ids[0]) or next(candidates[mid] for mid in model_ids if mid in candidates)
            candidates[profile_id] = {"id": profile_id, "name": item.get("inferenceProfileName", profile_id),
                                      "provider": base["provider"], "kind": "profile",
                                      "inference_types": ["INFERENCE_PROFILE"], "model_ids": model_ids}
        next_token = page.get("nextToken")
        if not next_token:
            break

    model_ids = {model_id for model in candidates.values()
                 for model_id in ([model["id"]] if model["kind"] == "model" else model["model_ids"])}

    def is_authorized(model_id: str) -> bool:
        try:
            availability = client.get_foundation_model_availability(modelId=model_id)
            return availability.get("authorizationStatus") == "AUTHORIZED"
        except ClientError:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        authorized = {model_id for model_id, allowed in zip(model_ids, pool.map(is_authorized, model_ids)) if allowed}

    available = []
    for item in candidates.values():
        if item["kind"] == "model":
            if "ON_DEMAND" in item["inference_types"] and item["id"] in authorized:
                available.append({key: value for key, value in item.items() if key != "inference_types"})
        elif any(model_id in authorized for model_id in item["model_ids"]):
            available.append({key: value for key, value in item.items() if key not in {"inference_types", "model_ids"}})
    return tuple(sorted(available, key=lambda model: (model["provider"].lower(), model["name"].lower())))


def list_models() -> list[dict]:
    try:
        return list(_model_catalog())
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "BedrockError")
        raise RuntimeError(f"Could not load Bedrock models ({code}).") from exc


def generate(messages: list[dict], model_id: str | None = None) -> str:
    model = model_id or config.BEDROCK_MODEL_ID
    client = boto3.client("bedrock-runtime", region_name=config.REGION)
    try:
        response = client.converse(modelId=model, system=[{"text": SYSTEM_PROMPT}], messages=messages,
                                   inferenceConfig={"maxTokens": config.MAX_OUTPUT_TOKENS, "temperature": config.TEMPERATURE})
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "BedrockError")
        if code in {"AccessDeniedException", "ResourceNotFoundException", "ValidationException"}:
            raise RuntimeError(f"Bedrock model '{model}' is unavailable or not enabled for this account ({code}).") from exc
        raise RuntimeError(f"Bedrock request failed ({code}). Try again or contact support.") from exc
    return "".join(part.get("text", "") for part in response.get("output", {}).get("message", {}).get("content", [])).strip()
