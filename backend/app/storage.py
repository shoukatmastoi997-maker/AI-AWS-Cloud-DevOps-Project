import boto3
import re
import secrets
from datetime import datetime, timedelta, timezone
from botocore.exceptions import ClientError

from . import config


def create_pdf_download(pdf_bytes: bytes, filename: str, download_base_url: str) -> dict:
    if not config.PDF_BUCKET:
        raise RuntimeError("PDF storage is not configured. Set PDF_BUCKET before requesting a PDF.")
    safe_name = "".join(char for char in filename if char.isalnum() or char in "-_")[:70] or "madad-notes"
    token = secrets.token_urlsafe(32)
    key = f"downloads/{token}.pdf"
    client = boto3.client("s3", region_name=config.REGION)
    client.put_object(Bucket=config.PDF_BUCKET, Key=key, Body=pdf_bytes, ContentType="application/pdf",
                      ServerSideEncryption="AES256", Metadata={"filename": f"{safe_name}.pdf"})
    return {"download_url": f"{download_base_url}{token}", "expires_in": config.PDF_URL_TTL_SECONDS,
            "filename": f"{safe_name}.pdf"}


def download_and_delete_pdf(token: str) -> tuple[bytes, str]:
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token or ""):
        raise FileNotFoundError("This one-time PDF link is invalid or has already been used.")
    if not config.PDF_BUCKET:
        raise RuntimeError("PDF storage is not configured.")

    client = boto3.client("s3", region_name=config.REGION)
    key = f"downloads/{token}.pdf"
    try:
        response = client.get_object(Bucket=config.PDF_BUCKET, Key=key)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code")
        if code in {"NoSuchKey", "NoSuchBucket", "404"}:
            raise FileNotFoundError("This one-time PDF link is invalid or has already been used.") from exc
        raise

    body = response["Body"]
    try:
        pdf_bytes = body.read()
    finally:
        body.close()

    if datetime.now(timezone.utc) - response["LastModified"] > timedelta(seconds=config.PDF_URL_TTL_SECONDS):
        client.delete_object(Bucket=config.PDF_BUCKET, Key=key)
        raise FileNotFoundError("This PDF link has expired. Generate a new download link and try again.")

    filename = response.get("Metadata", {}).get("filename", "madad-notes.pdf")
    client.delete_object(Bucket=config.PDF_BUCKET, Key=key)
    return pdf_bytes, filename
