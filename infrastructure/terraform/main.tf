module "dev" {
  source = "./environments/dev"

  aws_region            = var.aws_region
  project_name          = var.project_name
  environment           = var.environment
  unique_suffix         = var.unique_suffix
  cognito_domain_prefix = var.cognito_domain_prefix
  frontend_domain       = var.frontend_domain
  route53_zone_id       = var.route53_zone_id
  bedrock_model_id      = var.bedrock_model_id
  bedrock_model_arn     = var.bedrock_model_arn
  enable_web_research   = var.enable_web_research
  enable_error_alarm    = var.enable_error_alarm
  lambda_artifact_path  = var.lambda_artifact_path
}

module "github_actions" {
  source           = "./modules/github_actions"
  count            = var.github_repository == "" ? 0 : 1
  repository       = var.github_repository
  state_bucket     = var.github_state_bucket
  route53_zone_id  = var.route53_zone_id
  frontend_domain  = var.frontend_domain
  lambda_role_name = "${var.project_name}-${var.environment}-lambda"
}
