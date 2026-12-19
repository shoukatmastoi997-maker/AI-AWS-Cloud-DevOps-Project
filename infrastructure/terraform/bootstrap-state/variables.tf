variable "aws_region" {
  type    = string
  default = "us-east-1"
}
variable "state_bucket_name" {
  type        = string
  description = "Globally unique S3 bucket name for the Madad Terraform state."
}
