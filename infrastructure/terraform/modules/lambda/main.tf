data "aws_region" "current" {}
data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  is_inference_profile = startswith(var.model_id, "us.amazon.")
  foundation_model_id  = trimprefix(var.model_id, "us.")
  bedrock_resource_arns = local.is_inference_profile ? [
    "arn:${data.aws_partition.current.partition}:bedrock:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:inference-profile/${var.model_id}",
    "arn:${data.aws_partition.current.partition}:bedrock:*::foundation-model/${local.foundation_model_id}"
  ] : [var.model_arn]
}

data "aws_iam_policy_document" "assume_lambda" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  name               = "${var.name}-lambda"
  assume_role_policy = data.aws_iam_policy_document.assume_lambda.json
}

resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${var.name}-api"
  retention_in_days = 30
}

resource "aws_secretsmanager_secret" "tavily" {
  count                   = var.enable_web_research ? 1 : 0
  name                    = "${var.name}/tavily-api-key"
  recovery_window_in_days = 7
  description             = "Tavily search API key for Madad. Set SecretString after deployment; do not store it in Terraform state."
}

data "aws_iam_policy_document" "runtime" {
  statement {
    sid       = "WriteFunctionLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.lambda.arn}:*"]
  }
  statement {
    sid     = "InvokeAvailableBedrockModels"
    actions = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
    resources = [
      "arn:${data.aws_partition.current.partition}:bedrock:*::foundation-model/*",
      "arn:${data.aws_partition.current.partition}:bedrock:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:inference-profile/*"
    ]
  }
  statement {
    sid       = "DiscoverBedrockModels"
    actions   = ["bedrock:ListFoundationModels", "bedrock:ListInferenceProfiles", "bedrock:GetFoundationModelAvailability"]
    resources = ["*"]
  }
  statement {
    sid       = "ManageOneTimePdfDownloads"
    actions   = ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"]
    resources = ["arn:aws:s3:::${var.pdf_bucket}/downloads/*"]
  }
  statement {
    sid       = "CheckOneTimePdfDownloadKeys"
    actions   = ["s3:ListBucket"]
    resources = ["arn:aws:s3:::${var.pdf_bucket}"]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["downloads/*"]
    }
  }
  dynamic "statement" {
    for_each = var.enable_web_research ? [1] : []
    content {
      sid       = "ReadTavilyApiKey"
      actions   = ["secretsmanager:GetSecretValue"]
      resources = [aws_secretsmanager_secret.tavily[0].arn]
    }
  }
}

resource "aws_iam_role_policy" "runtime" {
  name   = "${var.name}-runtime"
  role   = aws_iam_role.lambda.id
  policy = data.aws_iam_policy_document.runtime.json
}

resource "aws_lambda_function" "api" {
  function_name    = "${var.name}-api"
  role             = aws_iam_role.lambda.arn
  runtime          = "python3.14"
  handler          = "app.handler.lambda_handler"
  filename         = var.artifact_path
  source_code_hash = filebase64sha256(var.artifact_path)
  memory_size      = 512
  timeout          = 29
  architectures    = ["x86_64"]
  environment {
    variables = {
      BEDROCK_MODEL_ID    = var.model_id
      MAX_OUTPUT_TOKENS   = "4000"
      MODEL_TEMPERATURE   = "0.3"
      PDF_BUCKET          = var.pdf_bucket
      PDF_URL_TTL_SECONDS = "900"
      MAX_REQUEST_BYTES   = "50000"
      MAX_QUESTION_CHARS  = "6000"
      MAX_PDF_CHARS       = "40000"
      TAVILY_SECRET_ARN   = var.enable_web_research ? aws_secretsmanager_secret.tavily[0].arn : ""
    }
  }
  depends_on = [aws_cloudwatch_log_group.lambda, aws_iam_role_policy.runtime]
}
