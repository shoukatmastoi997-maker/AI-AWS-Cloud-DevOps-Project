output "frontend_bucket_id" { value = aws_s3_bucket.frontend.id }
output "frontend_bucket_domain" { value = aws_s3_bucket.frontend.bucket_regional_domain_name }
output "pdf_bucket_name" { value = aws_s3_bucket.pdf.id }
output "pdf_bucket_arn" { value = aws_s3_bucket.pdf.arn }
