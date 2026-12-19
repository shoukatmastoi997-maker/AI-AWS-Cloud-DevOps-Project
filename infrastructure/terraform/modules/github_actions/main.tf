data "aws_partition" "current" {}
data "aws_caller_identity" "current" {}

locals {
  lambda_role_arn     = "arn:${data.aws_partition.current.partition}:iam::${data.aws_caller_identity.current.account_id}:role/${var.lambda_role_name}"
  deploy_role_arn     = "arn:${data.aws_partition.current.partition}:iam::${data.aws_caller_identity.current.account_id}:role/madad-github-deploy"
  github_provider_arn = "arn:${data.aws_partition.current.partition}:iam::${data.aws_caller_identity.current.account_id}:oidc-provider/token.actions.githubusercontent.com"
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringLike"
      variable = "token.actions.githubusercontent.com:sub"
      values = [
        "repo:${var.repository}:ref:refs/heads/main",
        "repo:${var.repository}:environment:madad-terraform-apply",
      ]
    }
  }
}

resource "aws_iam_role" "deploy" {
  name                 = "madad-github-deploy"
  assume_role_policy   = data.aws_iam_policy_document.trust.json
  max_session_duration = 3600
}

data "aws_iam_policy_document" "deploy" {
  dynamic "statement" {
    for_each = var.state_bucket == "" ? [] : [1]
    content {
      sid       = "ListTerraformStatePrefix"
      actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
      resources = ["arn:${data.aws_partition.current.partition}:s3:::${var.state_bucket}"]
      condition {
        test     = "StringLike"
        variable = "s3:prefix"
        values   = ["madad/prod/terraform.tfstate", "madad/prod/terraform.tfstate.tflock"]
      }
    }
  }
  dynamic "statement" {
    for_each = var.state_bucket == "" ? [] : [1]
    content {
      sid       = "ReadWriteMadadState"
      actions   = ["s3:GetObject", "s3:PutObject"]
      resources = ["arn:${data.aws_partition.current.partition}:s3:::${var.state_bucket}/madad/prod/terraform.tfstate"]
    }
  }
  dynamic "statement" {
    for_each = var.state_bucket == "" ? [] : [1]
    content {
      sid       = "LockMadadState"
      actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
      resources = ["arn:${data.aws_partition.current.partition}:s3:::${var.state_bucket}/madad/prod/terraform.tfstate.tflock"]
    }
  }
  statement {
    sid = "MadadS3"
    actions = [
      "s3:CreateBucket", "s3:DeleteBucket", "s3:ListBucket", "s3:GetBucket*", "s3:PutBucket*", "s3:DeleteBucket*",
      "s3:GetObject", "s3:PutObject", "s3:DeleteObject",
    ]
    resources = ["arn:${data.aws_partition.current.partition}:s3:::madad-*", "arn:${data.aws_partition.current.partition}:s3:::madad-*/*"]
  }
  statement {
    sid = "MadadLambdaFunctions"
    actions = [
      "lambda:CreateFunction", "lambda:UpdateFunctionCode", "lambda:UpdateFunctionConfiguration", "lambda:DeleteFunction",
      "lambda:GetFunction", "lambda:GetFunctionConfiguration", "lambda:AddPermission", "lambda:RemovePermission",
      "lambda:TagResource", "lambda:UntagResource", "lambda:ListTags",
    ]
    resources = ["arn:${data.aws_partition.current.partition}:lambda:us-east-1:${data.aws_caller_identity.current.account_id}:function:madad-*"]
  }
  statement {
    sid       = "ListLambdaFunctions"
    actions   = ["lambda:ListFunctions"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "aws:RequestedRegion"
      values   = ["us-east-1"]
    }
  }
  statement {
    sid       = "ListHttpApis"
    actions   = ["apigateway:GET"]
    resources = ["arn:${data.aws_partition.current.partition}:apigateway:us-east-1::/apis"]
  }
  statement {
    sid       = "CreateTaggedMadadHttpApis"
    actions   = ["apigateway:POST"]
    resources = ["arn:${data.aws_partition.current.partition}:apigateway:us-east-1::/apis"]
    condition {
      test     = "StringEquals"
      variable = "aws:RequestTag/Project"
      values   = ["madad"]
    }
  }
  statement {
    sid = "ManageTaggedMadadHttpApiResources"
    actions = [
      "apigateway:GET", "apigateway:POST", "apigateway:PUT", "apigateway:PATCH", "apigateway:DELETE",
    ]
    resources = ["arn:${data.aws_partition.current.partition}:apigateway:us-east-1::/apis/*"]
    condition {
      test     = "StringEquals"
      variable = "aws:ResourceTag/Project"
      values   = ["madad"]
    }
  }
  statement {
    sid       = "CreateTaggedMadadUserPools"
    actions   = ["cognito-idp:CreateUserPool"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "aws:RequestTag/Project"
      values   = ["madad"]
    }
  }
  statement {
    sid = "CreateMadadCognitoChildrenForTaggedPools"
    actions = [
      "cognito-idp:CreateUserPoolClient", "cognito-idp:CreateUserPoolDomain",
    ]
    resources = ["arn:${data.aws_partition.current.partition}:cognito-idp:us-east-1:${data.aws_caller_identity.current.account_id}:userpool/*"]
    condition {
      test     = "StringEquals"
      variable = "aws:ResourceTag/Project"
      values   = ["madad"]
    }
  }
  statement {
    sid = "ManageTaggedMadadCognitoResources"
    actions = [
      "cognito-idp:UpdateUserPool", "cognito-idp:DeleteUserPool", "cognito-idp:DescribeUserPool",
      "cognito-idp:UpdateUserPoolClient", "cognito-idp:DeleteUserPoolClient", "cognito-idp:DescribeUserPoolClient",
      "cognito-idp:UpdateUserPoolDomain", "cognito-idp:DeleteUserPoolDomain", "cognito-idp:DescribeUserPoolDomain",
    ]
    resources = ["arn:${data.aws_partition.current.partition}:cognito-idp:us-east-1:${data.aws_caller_identity.current.account_id}:userpool/*"]
    condition {
      test     = "StringEquals"
      variable = "aws:ResourceTag/Project"
      values   = ["madad"]
    }
  }
  statement {
    sid = "CreateTaggedMadadCloudFrontResources"
    actions = [
      "cloudfront:CreateDistribution", "cloudfront:CreateOriginAccessControl",
    ]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "aws:RequestTag/Project"
      values   = ["madad"]
    }
  }
  statement {
    sid = "ManageTaggedMadadCloudFrontResources"
    actions = [
      "cloudfront:UpdateDistribution", "cloudfront:DeleteDistribution", "cloudfront:GetDistribution",
      "cloudfront:GetDistributionConfig", "cloudfront:UpdateOriginAccessControl", "cloudfront:GetOriginAccessControl",
      "cloudfront:DeleteOriginAccessControl", "cloudfront:TagResource", "cloudfront:UntagResource", "cloudfront:CreateInvalidation",
    ]
    resources = [
      "arn:${data.aws_partition.current.partition}:cloudfront::${data.aws_caller_identity.current.account_id}:distribution/*",
      "arn:${data.aws_partition.current.partition}:cloudfront::${data.aws_caller_identity.current.account_id}:origin-access-control/*",
    ]
    condition {
      test     = "StringEquals"
      variable = "aws:ResourceTag/Project"
      values   = ["madad"]
    }
  }
  statement {
    sid       = "ListCloudFrontDistributions"
    actions   = ["cloudfront:ListDistributions"]
    resources = ["*"]
  }
  statement {
    sid = "ManageMadadLogGroups"
    actions = [
      "logs:CreateLogGroup", "logs:DeleteLogGroup", "logs:PutRetentionPolicy", "logs:DeleteRetentionPolicy",
    ]
    resources = ["arn:${data.aws_partition.current.partition}:logs:us-east-1:${data.aws_caller_identity.current.account_id}:log-group:/aws/lambda/madad-*", "arn:${data.aws_partition.current.partition}:logs:us-east-1:${data.aws_caller_identity.current.account_id}:log-group:/aws/apigateway/madad-*"]
  }
  statement {
    sid       = "DescribeLogGroups"
    actions   = ["logs:DescribeLogGroups"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "aws:RequestedRegion"
      values   = ["us-east-1"]
    }
  }
  statement {
    sid       = "ManageMadadErrorAlarm"
    actions   = ["cloudwatch:PutMetricAlarm", "cloudwatch:DeleteAlarms", "cloudwatch:DescribeAlarms"]
    resources = ["arn:${data.aws_partition.current.partition}:cloudwatch:us-east-1:${data.aws_caller_identity.current.account_id}:alarm:madad-*"]
  }
  statement {
    sid       = "ManageMadadResearchSecret"
    actions   = ["secretsmanager:CreateSecret", "secretsmanager:DeleteSecret", "secretsmanager:DescribeSecret", "secretsmanager:TagResource"]
    resources = ["arn:${data.aws_partition.current.partition}:secretsmanager:us-east-1:${data.aws_caller_identity.current.account_id}:secret:madad-*"]
  }
  statement {
    sid       = "GetCallerIdentity"
    actions   = ["sts:GetCallerIdentity"]
    resources = ["*"]
  }
  statement {
    sid = "ManageOnlyMadadFrontendDnsRecords"
    actions = [
      "route53:GetHostedZone", "route53:ListResourceRecordSets", "route53:ChangeResourceRecordSets",
    ]
    resources = ["arn:${data.aws_partition.current.partition}:route53:::hostedzone/${var.route53_zone_id}"]
    condition {
      test     = "ForAllValues:StringLike"
      variable = "route53:ChangeResourceRecordSetsNormalizedRecordNames"
      values   = [var.frontend_domain, "*.${var.frontend_domain}"]
    }
    condition {
      test     = "ForAllValues:StringEquals"
      variable = "route53:ChangeResourceRecordSetsRecordTypes"
      values   = ["A", "AAAA", "CNAME"]
    }
  }
  statement {
    sid       = "ReadRoute53ChangeStatus"
    actions   = ["route53:GetChange"]
    resources = ["arn:${data.aws_partition.current.partition}:route53:::change/*"]
  }
  statement {
    sid       = "RequestCertificateOnlyForMadadFrontend"
    actions   = ["acm:RequestCertificate"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "acm:DomainNames"
      values   = [var.frontend_domain]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:RequestedRegion"
      values   = ["us-east-1"]
    }
  }
  statement {
    sid = "ManageOnlyMadadFrontendCertificate"
    actions = [
      "acm:DescribeCertificate", "acm:DeleteCertificate", "acm:ListTagsForCertificate",
      "acm:AddTagsToCertificate", "acm:RemoveTagsFromCertificate",
    ]
    resources = ["arn:${data.aws_partition.current.partition}:acm:us-east-1:${data.aws_caller_identity.current.account_id}:certificate/*"]
    condition {
      test     = "StringEquals"
      variable = "aws:ResourceTag/Project"
      values   = ["madad"]
    }
  }
  statement {
    sid = "ManageOnlyMadadLambdaExecutionRole"
    actions = [
      "iam:GetRole", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies",
      "iam:CreateRole", "iam:DeleteRole", "iam:UpdateAssumeRolePolicy", "iam:TagRole", "iam:UntagRole",
      "iam:PutRolePolicy", "iam:DeleteRolePolicy",
    ]
    resources = [local.lambda_role_arn]
  }
  statement {
    sid       = "PassOnlyMadadLambdaExecutionRole"
    actions   = ["iam:PassRole"]
    resources = [local.lambda_role_arn]
    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["lambda.amazonaws.com"]
    }
  }
  statement {
    sid       = "ReadOnlyGitHubDeployTrustResources"
    actions   = ["iam:GetRole", "iam:GetRolePolicy", "iam:ListRolePolicies", "iam:GetOpenIDConnectProvider", "iam:ListOpenIDConnectProviders"]
    resources = [local.deploy_role_arn, local.github_provider_arn]
  }
}

resource "aws_iam_role_policy" "deploy" {
  name   = "madad-deploy"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy.json
}
