# Madad AI

Madad is a public, general-purpose AI learning, writing, and research assistant. The application uses Amazon Bedrock Converse, optional Tavily web search, private S3 PDF downloads, a React frontend, API Gateway HTTP API, Lambda, and Terraform. It does not use a Knowledge Base or vector store.

## Architecture

```mermaid
flowchart LR
  Browser[React / Vite] -->|HTTPS, throttled| API[API Gateway HTTP API]
  API --> Lambda[Python Lambda]
  Lambda -->|Converse| Bedrock[Amazon Bedrock]
  Lambda -->|optional| Search[Tavily Search API]
  Lambda -->|encrypted one-time PDF| S3PDF[S3 PDF bucket]
  Browser -->|GET /pdf/download/token| API
  API -->|single-use PDF response| Browser
  Browser --> CloudFront[CloudFront + OAC]
  CloudFront --> S3Web[Private S3 frontend bucket]
  Terraform[Terraform] -. manages .-> API
  Terraform -. manages .-> Lambda
  Terraform -. manages .-> S3PDF
  Terraform -. manages .-> CloudFront
```

## Project layout

- `backend/app/handler.py` is the public Lambda entry point and coordinates `/ask`, `/pdf`, and one-time PDF downloads.
- `backend/app/validation.py` parses request bodies and validates route inputs and size limits.
- `backend/app/config.py` reads runtime configuration from environment variables.
- `backend/app/bedrock.py` calls the configured Bedrock model with Converse.
- `backend/app/prompts.py` builds Madad's general-purpose and source-grounded prompts and bounds history.
- `backend/app/research.py` calls Tavily and returns validated source metadata; it fails closed when not configured.
- `backend/app/pdf.py` renders educational Markdown-like text, contents, links, and page numbers into PDF.
- `backend/app/storage.py` writes private, short-lived PDF objects to S3 and deletes each object when its one-time download is served.
- `backend/tests/` contains backend unit tests; `requirements.txt` and `requirements-dev.txt` pin runtime and lint dependencies.
- `backend/build_backend.sh` creates the Lambda deployment zip under `infrastructure/build/`.
- `frontend/src/App.jsx` contains the responsive chat experience and mode controls; `styles.css` defines its layout and mobile styling.
- `frontend/src/api.js` configures the public API endpoint and creates a browser-local ID to namespace chat history.
- `frontend/src/chat-storage.js` stores browser-local chat history and omits temporary PDF links; the library supports deleting conversations.
- `frontend/src/api-response.js` handles API response and error formats; `MarkdownContent.jsx` renders Markdown and code highlighting.
- `frontend/src/main.jsx`, `index.html`, and `vite.config.js` bootstrap the Vite application; `package.json` and `package-lock.json` define and lock its dependencies.
- `frontend/src/*.test.js` covers response parsing and browser-history persistence; `.env.example` documents public frontend configuration.
- `infrastructure/terraform/bootstrap-state/` creates the separate encrypted, versioned Terraform state bucket.
- `infrastructure/terraform/main.tf`, `providers.tf`, `versions.tf`, `variables.tf`, and `outputs.tf` compose the app modules, pin AWS/provider settings, configure default tags, and expose deployment values.
- `infrastructure/terraform/environments/dev/` composes the dev stack from reusable modules and defines environment inputs/outputs.
- `infrastructure/terraform/modules/{s3,cloudfront,cognito,lambda,api_gateway,monitoring,github_actions}/` each contain resource definitions plus module inputs and outputs for that service boundary.
- `scripts/configure_frontend_env.sh` writes the public API URL from Terraform outputs to ignored `frontend/.env.local` after deployment.
- `infrastructure/terraform/terraform.tfvars.example` shows non-secret environment settings. Never commit a real `terraform.tfvars` or state file.
- `.github/workflows/ci.yml` runs tests, build, lint, and Terraform checks; `deploy.yml` is manually dispatched, uses OIDC, and gates apply with a protected environment.
- `.gitignore` excludes local configuration, generated assets, Terraform state, build packages, and Python/Node artifacts; `ruff.toml` configures Python linting.

## Prerequisites

- Python 3.14, Node.js 22.12+ (or 20.19+), npm, AWS CLI, and Terraform 1.17+.
- An AWS identity allowed to manage the Madad resources and invoke the selected Bedrock model. Use AWS IAM Identity Center or another short-lived credential provider; do not store AWS credentials in the project.
- The initial model is the US inference profile `us.amazon.nova-2-lite-v1:0`. Its IAM policy permits that profile and the matching Nova 2 Lite foundation model across the profile's supported US regions.

## Local development

Backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
PYTHONPATH=. python -m unittest discover -s tests -v
```

Frontend:

```bash
cd frontend
cp .env.example .env.local
# Set the API URL after Terraform outputs are available.
npm ci
npm test
npm run dev
```

The chatbot opens directly without a user account. Chat history is stored only in that browser. The `/ask` and `/pdf` API routes are public and throttled to 2 requests per second with a burst of 5; unauthenticated public inference can still incur AWS charges.

## Modes and capabilities

- General learning uses Bedrock Converse.
- General mode responds to the user's topic without assuming an exam or subject.
- Latest News searches Tavily's news topic over the past day and returns source links with publication dates. Questions that explicitly ask for latest or current news trigger the search automatically. A Tavily API key must be stored in AWS Secrets Manager before search is available.
- PDF mode formats generated notes with a cover, generation date, headings, long-document contents page, page numbers, and linked references. PDFs are encrypted in a private S3 bucket and served through unguessable one-time API links. Lambda deletes each PDF after retrieval; S3 lifecycle expiration removes abandoned files after seven days.
- Chat history is browser-local; no DynamoDB is created.

## Configuration

Backend settings are environment variables. Terraform supplies model, output-token, PDF, and limits. Local settings include `AWS_REGION`, `BEDROCK_MODEL_ID`, `MAX_OUTPUT_TOKENS`, `MODEL_TEMPERATURE`, and `PDF_BUCKET`. The Tavily key is retrieved at runtime from Secrets Manager and is never sent to the browser.

Frontend settings are in `frontend/.env.local`, based on `.env.example`:

- `VITE_API_URL`: API `/ask` endpoint. The frontend derives `/pdf` from this URL.

Every `VITE_` variable is public browser configuration. Never put AWS credentials, Tavily keys, or other secrets in it.

## Terraform

All new Madad infrastructure is isolated from the existing `rag-chatbot-*` resources. The configuration does not import, replace, or delete the old chatbot. It uses the existing public Route 53 zone for `shoukatali.cloud` and manages only `ai.shoukatali.cloud` alias records plus the ACM DNS validation CNAME. The apex, `www`, `photo`, and all other DNS records stay outside the Terraform configuration. There is no VPC/NAT Gateway, Knowledge Base, vector database, DynamoDB table, or SQS queue.

Terraform state uses an S3 backend with versioning, encryption, public-access blocking, and S3 lockfiles. Bootstrap the state bucket separately because an S3 backend must exist before Terraform can initialize it:

```bash
cd infrastructure/terraform/bootstrap-state
terraform init
terraform plan
# Review the plan, then apply only after approving the state-bucket cost.
terraform apply
```

Then configure the application stack:

```bash
cd ../
cp terraform.tfvars.example terraform.tfvars
# The prepared terraform.tfvars uses production names and the existing
# shoukatali.cloud hosted-zone ID. Change its unique suffix if bucket names conflict.
terraform init -backend-config='bucket=madad-tfstate-YOUR-UNIQUE-SUFFIX' \
  -backend-config='key=madad/prod/terraform.tfstate' \
  -backend-config='region=us-east-1' \
  -backend-config='encrypt=true' \
  -backend-config='use_lockfile=true'
terraform fmt -check -recursive
terraform validate
bash ../../backend/build_backend.sh
terraform plan
```

Review the complete plan and cost-bearing resources before any `terraform apply`. Initial deployment requests a public ACM certificate in us-east-1, creates its DNS validation CNAME, and adds A/AAAA aliases for `ai.shoukatali.cloud` to the Madad CloudFront distribution. CloudFront deployment and DNS propagation can take time. After approval and successful apply, run `bash scripts/configure_frontend_env.sh`, then rebuild and upload the frontend; alternatively, the manual GitHub workflow builds and deploys the frontend using Terraform outputs. The CI deployment workflow is gated by a protected GitHub Environment.

Terraform creates an empty Secrets Manager secret container when `enable_web_research=true`; it never stores the Tavily key in Terraform state. After the secret exists, set its value out of band with `aws secretsmanager put-secret-value`. Search returns a configuration message until the key is present.

```bash
read -s TAVILY_API_KEY
aws secretsmanager put-secret-value \
  --secret-id "$(terraform output -raw tavily_secret_arn)" \
  --secret-string "$TAVILY_API_KEY" \
  --region us-east-1
unset TAVILY_API_KEY
```

## Cost notes

Bedrock token inference is the main variable cost. For a workload of 1,000 questions/month averaging 2,000 input and 1,000 output tokens per question, estimate model spend as `2 × current input price per million + 1 × current output price per million`. This is an example workload, not an invoice estimate: the official Bedrock pricing page does not expose a stable Nova 2 Lite rate in its text view, so check its live rate and the selected in-region/inference-profile pricing before applying. AWS bills model input and output tokens; output is capped at 4,000 tokens per response in this configuration. [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/), [Nova 2 model usage and pricing basis](https://docs.aws.amazon.com/nova/latest/nova2-userguide/what-is-nova-2.html).

| Service | Illustrative usage/cost behavior |
| --- | --- |
| API Gateway HTTP API | Current published us-east-1 example rate is $1 per million requests in the first 300 million tier; 1,000 requests is about $0.001 before transfer and account-specific credits. |
| Lambda | Billed by requests and duration. AWS currently documents a monthly free allowance of 1 million requests and 400,000 GB-seconds, shared with other account usage; beyond that, the function is 512 MB x86 and runs only per request. |
| CloudFront | Usage based for this distribution; AWS documents 1 TB data transfer and 10 million HTTP(S) requests/month in the standard free tier. Check eligibility, account aggregation, and current terms. |
| S3 | Small frontend, PDFs retained for seven days, and Terraform state; storage and request charges vary by region and use. |
| Cognito | An unused user pool from the initial deployment remains provisioned; the public chatbot does not use it. |
| Tavily | Latest News uses Tavily's basic news search. Credit use and pricing depend on the selected Tavily plan and current provider terms. |
| Route 53/ACM | Reuses the existing hosted zone; no additional hosted-zone fee. The new public ACM certificate for CloudFront has no additional charge; DNS queries and other DNS features follow Route 53 rates. |
| CloudWatch/Secrets Manager | Log ingestion/storage is usage based. The alarm is disabled by default. The Tavily secret adds a recurring Secrets Manager charge, in addition to any Tavily usage. |

API Gateway and Lambda prices/free allowances are described on the official [API Gateway](https://aws.amazon.com/api-gateway/pricing/) and [Lambda](https://aws.amazon.com/lambda/pricing/) pages; CloudFront terms are on its [FAQ/pricing page](https://aws.amazon.com/cloudfront/faqs/). AWS lists integrated ACM public certificates at no additional charge ([ACM pricing](https://aws.amazon.com/certificate-manager/pricing/)); Route 53 lists the hosted-zone and query rates ([Route 53 pricing](https://aws.amazon.com/route53/pricing/)). Tavily plan and credit use are described on [Tavily pricing](https://www.tavily.com/pricing) and [Tavily billing documentation](https://help.tavily.com/articles/8298987937-billing-credits-usage-limits). Prices and free-tier eligibility change, and existing AWS account usage may consume allowances. Set an AWS Budget and billing alert before regular use; use the AWS Pricing Calculator with real token, traffic, retention, and MAU assumptions before deployment.

## CI/CD

GitHub Actions runs backend unit tests, frontend tests/build, Terraform formatting, initialization, and validation. Deployment uses GitHub OIDC rather than stored AWS access keys. The first deployment must use an existing short-lived local AWS identity because the GitHub role does not exist until Terraform creates it. Set `github_repository` to `OWNER/REPOSITORY` and `github_state_bucket` to the remote state bucket in `terraform.tfvars`, then review the plan and explicitly approve its initial apply. Afterward configure GitHub repository variables `AWS_ROLE_ARN` (the `github_actions_role_arn` output), `TF_STATE_BUCKET`, `MADAD_UNIQUE_SUFFIX`, and `MADAD_COGNITO_DOMAIN_PREFIX`, plus a protected GitHub Environment named `madad-terraform-apply` with required reviewers. Subsequent workflow runs use OIDC; the apply job requires manual dispatch and environment approval.

## Cleanup

Review `terraform plan -destroy` before destroying Madad resources. The application S3 buckets use `force_destroy=false`; first preserve or remove their contents deliberately. The state bucket is separate and should be retained until the application stack is destroyed and its state is no longer needed. The old `rag-chatbot-*` resources are not in Madad's Terraform state and are not targeted by these commands.
