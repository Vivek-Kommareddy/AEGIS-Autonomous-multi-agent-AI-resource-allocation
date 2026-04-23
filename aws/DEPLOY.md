# Aegis AWS Deployment Guide

## Architecture on AWS

```
┌─────────────────────────────────────────────────────────────────┐
│                        AWS DEPLOYMENT                           │
│                                                                 │
│  Browser ──▶ S3 (static dashboard HTML)                        │
│                  │                                              │
│                  ▼                                              │
│  API Gateway ──▶ Lambda (REST API)  ──▶ DynamoDB (memory)     │
│      │               │                                         │
│      │               ▼                                         │
│  WebSocket   EventBridge Scheduler                             │
│  (future)         │                                            │
│                   ▼                                            │
│              Lambda (tick fn) ──▶ SQS (agent msgs)            │
│                   │                                            │
│                   ▼                                            │
│              CloudWatch (logs + dashboard)                     │
└─────────────────────────────────────────────────────────────────┘
```

## Cost Estimate (Free Tier Friendly)

| Service | Usage | Monthly Cost |
|---------|-------|-------------|
| Lambda | 30 ticks × 30 runs = 900 invocations | Free Tier ($0) |
| DynamoDB | <25 GB, on-demand | Free Tier ($0) |
| S3 | <5 GB (static files + logs) | Free Tier ($0) |
| SQS | <1M messages | Free Tier ($0) |
| API Gateway | <1M requests | Free Tier ($0) |
| **Total** | | **~$0/month for demo** |

## Prerequisites

```bash
# 1. Install AWS CLI
brew install awscli
aws configure   # Enter your AWS credentials

# 2. Install AWS SAM CLI
brew tap aws/tap
brew install aws-sam-cli

# 3. Verify
aws --version
sam --version
```

## Local Testing with SAM

```bash
cd aegis/aws

# Build
sam build

# Test locally (simulates Lambda + API Gateway)
sam local start-api --port 8001

# Open dashboard
open http://localhost:8001
```

## Deploy to AWS

```bash
# First-time deploy (guided)
sam deploy --guided

# Fill in when prompted:
#   Stack name:       aegis-stack
#   Region:           us-east-1
#   Environment:      dev
#   AnthropicApiKey:  (leave empty for mock mode)
#   UseRealClaude:    false

# Subsequent deploys
sam deploy
```

## After Deployment

```bash
# Get the API URL from SAM output
sam list stack-outputs --stack-name aegis-stack

# Open the dashboard
open $(aws cloudformation describe-stacks --stack-name aegis-stack \
  --query 'Stacks[0].Outputs[?OutputKey==`DashboardUrl`].OutputValue' \
  --output text)
```

## Upload Dashboard to S3

```bash
# Get bucket name
BUCKET=$(aws cloudformation describe-stacks --stack-name aegis-stack \
  --query 'Stacks[0].Outputs[?OutputKey==`DashboardUrl`].OutputValue' \
  --output text | sed 's|http://||' | cut -d. -f1)

# Upload dashboard
aws s3 cp ../frontend/index.html s3://$BUCKET/index.html \
  --content-type text/html \
  --cache-control "max-age=60"

echo "Dashboard live at: http://$BUCKET.s3-website-us-east-1.amazonaws.com"
```

## Tear Down

```bash
sam delete --stack-name aegis-stack
```

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `USE_REAL_CLAUDE` | `false` | Use real Anthropic API |
| `ANTHROPIC_API_KEY` | `` | Your Anthropic API key |
| `MAX_TICKS` | `30` | Simulation length |
| `TICK_INTERVAL` | `2` | Seconds between ticks |
| `BUDGET_PER_TICK` | `500` | Budget per tick |
| `TOTAL_CPU` | `128` | Total CPU cores in pool |
| `TOTAL_GPU` | `32` | Total GPU units in pool |
