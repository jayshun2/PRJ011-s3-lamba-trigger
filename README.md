
# Week 11 – S3 → Lambda Audit Trail

Part of my **52 Cloud Projects in 52 Weeks** series.  
This project demonstrates an **event-driven workflow** where uploading a file to Amazon S3 triggers a Lambda function that writes back an **audit record** in JSON format.

---

## 📌 Architecture

- **Amazon S3 Bucket**  
  Stores uploaded files. Configured with `ObjectCreated` event notifications.  

- **AWS Lambda (Python 3.12)**  
  Triggered by S3, it generates an audit JSON containing metadata and writes it back under `/audit/`.  

- **IAM Role**  
  Provides least-privilege access for Lambda (read uploads, write audit records, push logs).  

- **CloudWatch Logs**  
  Captures execution details for monitoring and debugging.  

**Workflow**  
1. File uploaded → S3 event fired  
2. Lambda executes and generates audit JSON  
3. Audit file written back to `/audit/` prefix in the bucket  

---

## 🛠️ Setup Instructions

### 1. Create the S3 bucket
```bash
aws s3 mb s3://prj11-upload-<yoursuffix>
````

Block public access and enable encryption:

```bash
aws s3api put-public-access-block \
  --bucket prj11-upload-<yoursuffix> \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

aws s3api put-bucket-encryption \
  --bucket prj11-upload-<yoursuffix> \
  --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
```

---

### 2. Create IAM role for Lambda

Trust policy (`trust.json`):

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Service": "lambda.amazonaws.com" },
    "Action": "sts:AssumeRole"
  }]
}
```

Create role:

```bash
aws iam create-role \
  --role-name prj11-lambda-role \
  --assume-role-policy-document file://trust.json
```

Attach inline policy with S3 + CloudWatch permissions.

---

### 3. Deploy Lambda function

`app.py`:

```python
import json, os
from datetime import datetime, timezone
import boto3

s3 = boto3.client("s3")
AUDIT_PREFIX = os.environ.get("AUDIT_PREFIX", "audit/")

def lambda_handler(event, context):
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]

        if key.startswith(AUDIT_PREFIX):
            continue

        audit = {
            "bucket": bucket,
            "key": key,
            "size": record["s3"]["object"].get("size"),
            "eTag": record["s3"]["object"].get("eTag"),
            "eventTime": record.get("eventTime"),
            "eventName": record.get("eventName"),
            "processedAt": datetime.now(timezone.utc).isoformat()
        }

        audit_key = f"{AUDIT_PREFIX}{key}.json"
        s3.put_object(
            Bucket=bucket,
            Key=audit_key,
            Body=json.dumps(audit).encode("utf-8"),
            ContentType="application/json"
        )

    return {"status": "ok"}
```

Deploy:

```bash
zip function.zip app.py
aws lambda create-function \
  --function-name prj11-audit-writer \
  --runtime python3.12 \
  --role arn:aws:iam::<account-id>:role/prj11-lambda-role \
  --handler app.lambda_handler \
  --zip-file fileb://function.zip \
  --environment Variables="{AUDIT_PREFIX=audit/}"
```

---

### 4. Connect S3 to Lambda

Grant permission:

```bash
aws lambda add-permission \
  --function-name prj11-audit-writer \
  --statement-id s3invoke \
  --action lambda:InvokeFunction \
  --principal s3.amazonaws.com \
  --source-arn arn:aws:s3:::prj11-upload-<yoursuffix>
```

Wire bucket notification:

```bash
aws s3api put-bucket-notification-configuration \
  --bucket prj11-upload-<yoursuffix> \
  --notification-configuration '{
    "LambdaFunctionConfigurations": [{
      "Id": "on-create-to-lambda",
      "LambdaFunctionArn": "arn:aws:lambda:<region>:<account-id>:function:prj11-audit-writer",
      "Events": ["s3:ObjectCreated:*"]
    }]
  }'
```

---

### 5. Test

Upload a file:

```bash
echo "Week 11 test" > test.txt
aws s3 cp test.txt s3://prj11-upload-<yoursuffix>/incoming/test.txt
```

Check audit record:

```bash
aws s3 ls s3://prj11-upload-<yoursuffix>/audit/incoming/
aws s3 cp s3://prj11-upload-<yoursuffix>/audit/incoming/test.txt.json -
```

Tail logs:

```bash
aws logs tail /aws/lambda/prj11-audit-writer --follow
```

---

## ✅ Lessons Learned

* S3 notifications are at-least-once, so design Lambda to be idempotent.
* Always prevent recursion when Lambda writes back to the same bucket.
* Apply least-privilege IAM policies.
* Enable encryption and block public access up front.

---

## 📈 Extensions

* Tag objects after processing
* Send alerts to SNS or EventBridge
* Quarantine invalid file types
* Push metrics into CloudWatch dashboards

---

## 🧹 Cleanup

```bash
aws s3 rm s3://prj11-upload-<yoursuffix> --recursive
aws s3 rb s3://prj11-upload-<yoursuffix>
aws lambda delete-function --function-name prj11-audit-writer
aws iam delete-role-policy --role-name prj11-lambda-role --policy-name prj11-lambda-inline
aws iam delete-role --role-name prj11-lambda-role
```

---

## 📚 Related Links

* [AWS Lambda Docs](https://docs.aws.amazon.com/lambda/)
* [Amazon S3 Event Notifications](https://docs.aws.amazon.com/AmazonS3/latest/userguide/NotificationHowTo.html)

---

**Author:** Jay French
**Series:** 52 Cloud Projects in 52 Weeks – Week 11

```

