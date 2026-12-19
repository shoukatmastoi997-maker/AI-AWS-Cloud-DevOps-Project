locals {
  name = "${var.project_name}-${var.environment}"
}

module "storage" {
  source = "../../modules/s3"
  name   = local.name
  suffix = var.unique_suffix
}

module "web" {
  source                      = "../../modules/cloudfront"
  name                        = local.name
  bucket_id                   = module.storage.frontend_bucket_id
  bucket_regional_domain_name = module.storage.frontend_bucket_domain
  frontend_domain             = var.frontend_domain
  route53_zone_id             = var.route53_zone_id
}

module "identity" {
  source                = "../../modules/cognito"
  name                  = local.name
  domain_prefix         = var.cognito_domain_prefix
  cloudfront_domain     = var.frontend_domain
  enable_local_callback = true
}

module "backend" {
  source              = "../../modules/lambda"
  name                = local.name
  artifact_path       = var.lambda_artifact_path
  pdf_bucket          = module.storage.pdf_bucket_name
  model_id            = var.bedrock_model_id
  model_arn           = var.bedrock_model_arn
  enable_web_research = var.enable_web_research
}

module "api_gateway" {
  source            = "../../modules/api_gateway"
  name              = local.name
  lambda_arn        = module.backend.function_arn
  lambda_invoke_arn = module.backend.invoke_arn
  cloudfront_domain = var.frontend_domain
}

module "monitoring" {
  source        = "../../modules/monitoring"
  name          = local.name
  function_name = module.backend.function_name
  enabled       = var.enable_error_alarm
}
