resource "aws_cloudwatch_metric_alarm" "lambda_errors" {
  count               = var.enabled ? 1 : 0
  alarm_name          = "${var.name}-lambda-errors"
  alarm_description   = "Lambda errors exceeded the Madad threshold."
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 3
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  actions_enabled     = false
  dimensions = {
    FunctionName = var.function_name
  }
}
