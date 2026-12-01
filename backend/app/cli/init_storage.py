"""Create the S3 bucket if it does not exist (idempotent; run on container start)."""

import logging

import boto3
from botocore.exceptions import ClientError

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def main() -> None:
    s = get_settings()
    client = boto3.client(
        "s3",
        endpoint_url=s.s3_endpoint_url,
        region_name=s.s3_region,
        aws_access_key_id=s.s3_access_key_id,
        aws_secret_access_key=s.s3_secret_access_key.get_secret_value(),
    )
    try:
        client.head_bucket(Bucket=s.s3_bucket)
        print(f"bucket '{s.s3_bucket}' exists")
    except ClientError:
        client.create_bucket(Bucket=s.s3_bucket)
        print(f"bucket '{s.s3_bucket}' created")


if __name__ == "__main__":
    main()
