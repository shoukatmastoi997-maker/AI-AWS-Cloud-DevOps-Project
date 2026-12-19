output "domain_name" { value = var.frontend_domain }
output "distribution_domain_name" { value = aws_cloudfront_distribution.frontend.domain_name }
output "certificate_arn" { value = aws_acm_certificate_validation.frontend.certificate_arn }
output "distribution_id" { value = aws_cloudfront_distribution.frontend.id }
