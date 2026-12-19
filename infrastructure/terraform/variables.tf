variable "aws_region" {
  type    = string
  default = "us-east-1"
}
variable "project_name" {
  type    = string
  default = "madad"
}
variable "environment" {
  type    = string
  default = "dev"
}
variable "unique_suffix" {
  type        = string
  description = "Globally unique suffix for S3 names."
}
variable "cognito_domain_prefix" {
  type        = string
  description = "Globally unique Cognito hosted UI domain prefix."
}
variable "frontend_domain" {
  type        = string
  description = "HTTPS hostname for the Madad frontend, covered by the CloudFront ACM certificate."
}
variable "route53_zone_id" {
  type        = string
  description = "Existing public Route 53 hosted zone where the frontend alias and certificate validation record are added."
}
variable "bedrock_model_id" {
  type    = string
  default = "us.amazon.nova-2-lite-v1:0"
}
variable "bedrock_model_arn" {
  type    = string
  default = "arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-2-lite-v1:0"
}
variable "enable_web_research" {
  type        = bool
  default     = true
  description = "Enables Tavily-powered live news search and its Secrets Manager key container."
}
variable "enable_error_alarm" {
  type        = bool
  default     = false
  description = "Creates a CloudWatch metric alarm, which may incur monthly charges."
}
variable "lambda_artifact_path" {
  type    = string
  default = "../build/madad-backend.zip"
}
variable "github_repository" {
  type        = string
  default     = ""
  description = "Optional GitHub owner/repository allowed to assume the deploy role. Empty disables OIDC resources."
}
variable "github_state_bucket" {
  type        = string
  default     = ""
  description = "Terraform state bucket scoped into the optional GitHub deploy role."
}
