# SnapLink — AWS Serverless URL Shortener

A fast, zero-server URL shortener with custom aliases, QR codes, and real-time click analytics built for the **AWS Winter League 2026**.

## Live Demo
- **Website:** `https://main.YOUR_APP_ID.amplifyapp.com` *(update after Amplify deploy)*

## Architecture
```text
User Browser ──▶ AWS Amplify Hosting (Static HTML/JS)
                       │
                  HTTPS fetch()
                       ▼
              AWS Lambda (Function URL, Python 3.14)
                       │
                    boto3 SDK
                       ▼
               Amazon DynamoDB (ShortUrls Table)
