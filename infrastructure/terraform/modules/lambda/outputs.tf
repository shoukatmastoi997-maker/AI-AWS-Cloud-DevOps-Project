output "function_arn" { value = aws_lambda_function.api.arn }
output "invoke_arn" { value = aws_lambda_function.api.invoke_arn }
output "function_name" { value = aws_lambda_function.api.function_name }
output "log_group_name" { value = aws_cloudwatch_log_group.lambda.name }
output "tavily_secret_arn" { value = try(aws_secretsmanager_secret.tavily[0].arn, null) }
