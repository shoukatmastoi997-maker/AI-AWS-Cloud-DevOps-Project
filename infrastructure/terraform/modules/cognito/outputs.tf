output "user_pool_id" { value = aws_cognito_user_pool.madad.id }
output "app_client_id" { value = aws_cognito_user_pool_client.madad.id }
output "issuer" { value = "https://cognito-idp.${data.aws_region.current.region}.amazonaws.com/${aws_cognito_user_pool.madad.id}" }
output "cognito_domain" { value = "https://${var.domain_prefix}.auth.${data.aws_region.current.region}.amazoncognito.com" }

data "aws_region" "current" {}
