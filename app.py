import json
import os
from datetime import datetime, timezone

import boto3

s3 = boto3.client("s3")
AUDIT_PREFIX = os.environ.get("AUDIT_PREFIX", "audit/")

def lambda_handler(event, context):
    # S3 Put event can include multiple records
    for record in event.get("Records", []):
        if record.get("eventSource") != "aws:s3":
            continue

        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]

        # avoid recursion on audit artifacts
        if key.startswith(AUDIT_PREFIX):
            continue

        # build an audit record
        audit = {
            "bucket": bucket,
            "key": key,
            "size": record["s3"]["object"].get("size"),
            "eTag": record["s3"]["object"].get("eTag"),
            "eventTime": record.get("eventTime"),
            "eventName": record.get("eventName"),
            "processedAt": datetime.now(timezone.utc).isoformat()
        }

        # write audit record back to S3 under audit/
        audit_key = f"{AUDIT_PREFIX}{key}.json"
        s3.put_object(
            Bucket=bucket,
            Key=audit_key,
            Body=json.dumps(audit, separators=(",", ":")).encode("utf-8"),
            ContentType="application/json"
        )

    return {"status": "ok"}

