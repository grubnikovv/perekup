"""S3-compatible object storage (SeaweedFS locally, Yandex Object Storage / Selectel in production)."""

import asyncio
from typing import Any

import boto3

from app.core.config import get_settings


def _client() -> Any:
    s = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=s.s3_endpoint_url,
        region_name=s.s3_region,
        aws_access_key_id=s.s3_access_key_id,
        aws_secret_access_key=s.s3_secret_access_key.get_secret_value(),
    )


async def put_bytes(key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
    bucket = get_settings().s3_bucket
    await asyncio.to_thread(_client().put_object, Bucket=bucket, Key=key, Body=data, ContentType=content_type)


async def get_bytes(key: str) -> bytes:
    bucket = get_settings().s3_bucket
    obj = await asyncio.to_thread(_client().get_object, Bucket=bucket, Key=key)
    body: bytes = await asyncio.to_thread(obj["Body"].read)
    return body
