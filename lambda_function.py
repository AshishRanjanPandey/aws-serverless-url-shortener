import json
import random
import re
import string
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("ShortUrls")

ALIAS_REGEX = re.compile(r"^[A-Za-z0-9\-]{3,24}$")


def generate_code(length=6):
    chars = string.ascii_letters + string.digits
    return "".join(random.choices(chars, k=length))


def json_response(status_code, payload):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(payload),
    }


def lambda_handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")

    # GET: Redirect (?code=xxx) OR Live Click Stats (?stats=xxx)
    if method == "GET":
        params = event.get("queryStringParameters") or {}

        if "stats" in params:
            code = params["stats"].strip()
            resp = table.get_item(Key={"id": code})
            item = resp.get("Item")
            if not item:
                return json_response(404, {"error": "Short URL not found"})
            return json_response(200, {
                "code": item["id"],
                "url": item["url"],
                "clicks": int(item.get("clicks", 0)),
                "created_at": item.get("created_at", ""),
            })

        code = (params.get("code") or "").strip()
        if not code:
            return json_response(400, {"error": "Missing 'code' query parameter"})

        # Atomically increment click count and fetch destination URL
        try:
            resp = table.update_item(
                Key={"id": code},
                UpdateExpression="SET clicks = if_not_exists(clicks, :zero) + :inc",
                ConditionExpression="attribute_exists(id)",
                ExpressionAttributeValues={":inc": 1, ":zero": 0},
                ReturnValues="ALL_NEW",
            )
            destination = resp["Attributes"]["url"]
            return {
                "statusCode": 302,
                "headers": {"Location": destination},
            }
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return json_response(404, {"error": "Short URL not found"})
            return json_response(500, {"error": "Internal server error"})

    # POST: Create a new short URL (random or custom alias)
    if method == "POST":
        try:
            body = json.loads(event.get("body") or "{}")
        except json.JSONDecodeError:
            return json_response(400, {"error": "Invalid JSON body"})

        long_url = (body.get("url") or "").strip()
        custom_alias = (body.get("alias") or "").strip()

        if not long_url.startswith(("http://", "https://")):
            return json_response(400, {"error": "URL must start with http:// or https://"})

        if custom_alias:
            if not ALIAS_REGEX.match(custom_alias):
                return json_response(400, {"error": "Alias must be 3–24 characters (letters, numbers, hyphens only)."})
            code = custom_alias
        else:
            code = generate_code()

        try:
            table.put_item(
                Item={
                    "id": code,
                    "url": long_url,
                    "clicks": 0,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
                ConditionExpression="attribute_not_exists(id)",
            )
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return json_response(409, {"error": f"Alias '{code}' is already taken. Try another one."})
            return json_response(500, {"error": "Failed to save URL"})

        return json_response(200, {"code": code, "url": long_url, "clicks": 0})

    return json_response(405, {"error": "Method not allowed"})
