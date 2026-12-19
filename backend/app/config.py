import os

REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "us.amazon.nova-2-lite-v1:0")
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "4000"))
TEMPERATURE = float(os.getenv("MODEL_TEMPERATURE", "0.3"))
PDF_BUCKET = os.getenv("PDF_BUCKET", "")
PDF_URL_TTL_SECONDS = min(max(int(os.getenv("PDF_URL_TTL_SECONDS", "900")), 60), 3600)
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
TAVILY_SECRET_ARN = os.getenv("TAVILY_SECRET_ARN", "")
MAX_REQUEST_BYTES = int(os.getenv("MAX_REQUEST_BYTES", "50000"))
MAX_QUESTION_CHARS = int(os.getenv("MAX_QUESTION_CHARS", "6000"))
MAX_PDF_CHARS = int(os.getenv("MAX_PDF_CHARS", "40000"))
