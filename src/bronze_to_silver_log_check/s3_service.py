from __future__ import annotations

import io
import logging
from typing import List, Optional, Tuple
from urllib.parse import urlparse

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
import pandas as pd

logger = logging.getLogger(__name__)


def parse_s3_uri(s3_uri: str) -> Tuple[str, str]:
    """Parse an s3://bucket/key URI into (bucket, key_prefix)."""
    if not s3_uri.startswith("s3://"):
        raise ValueError(f"Invalid S3 URI: {s3_uri}. Must begin with 's3://'")
    parsed = urlparse(s3_uri)
    bucket = parsed.netloc
    key = parsed.path.lstrip("/")
    return bucket, key


class S3Service:
    """Encapsulates AWS S3 operations for reading logs and listing objects."""

    def __init__(self, s3_client=None, timeout_seconds: int = 30):
        if s3_client is not None:
            self.client = s3_client
        else:
            boto_config = Config(connect_timeout=timeout_seconds, read_timeout=timeout_seconds, retries={"max_attempts": 3})
            self.client = boto3.client("s3", config=boto_config)

    def prefix_exists(self, bucket: str, prefix: str) -> bool:
        """Check if any objects exist under the specified prefix."""
        try:
            resp = self.client.list_objects_v2(Bucket=bucket, Prefix=prefix, MaxKeys=1)
            return resp.get("KeyCount", 0) > 0
        except ClientError as e:
            logger.warning(f"Error checking prefix s3://{bucket}/{prefix}: {e}")
            return False

    def list_objects(self, bucket: str, prefix: str, suffix: Optional[str] = None) -> List[str]:
        """List all object keys under prefix, optionally filtered by suffix (e.g. '.parquet')."""
        keys: List[str] = []
        paginator = self.client.get_paginator("list_objects_v2")
        try:
            for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
                contents = page.get("Contents", [])
                for item in contents:
                    key = item.get("Key", "")
                    if suffix is None or key.endswith(suffix):
                        keys.append(key)
        except ClientError as e:
            logger.warning(f"Error listing objects under s3://{bucket}/{prefix}: {e}")
        return keys

    def read_csv(self, bucket: str, key: str) -> Optional[pd.DataFrame]:
        """Read CSV file from S3 and return a pandas DataFrame, or None if not found/error."""
        try:
            response = self.client.get_object(Bucket=bucket, Key=key)
            body = response["Body"].read()
            df = pd.read_csv(io.BytesIO(body))
            return df
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code in ("NoSuchKey", "404"):
                logger.debug(f"File not found: s3://{bucket}/{key}")
            else:
                logger.warning(f"Error fetching s3://{bucket}/{key}: {e}")
            return None
        except Exception as e:
            logger.warning(f"Error parsing CSV from s3://{bucket}/{key}: {e}")
            return None

    def upload_file(self, local_path: str, bucket: str, key: str) -> bool:
        """Upload a local file to S3."""
        try:
            self.client.upload_file(local_path, bucket, key)
            logger.info(f"Successfully uploaded {local_path} to s3://{bucket}/{key}")
            return True
        except ClientError as e:
            logger.error(f"Failed to upload {local_path} to s3://{bucket}/{key}: {e}")
            return False

    def upload_bytes(self, data_bytes: bytes, bucket: str, key: str, content_type: Optional[str] = None) -> bool:
        """Upload raw bytes to S3."""
        extra_args = {}
        if content_type:
            extra_args["ContentType"] = content_type
        try:
            self.client.put_object(Bucket=bucket, Key=key, Body=data_bytes, **extra_args)
            logger.info(f"Successfully uploaded {len(data_bytes)} bytes to s3://{bucket}/{key}")
            return True
        except ClientError as e:
            logger.error(f"Failed to put object s3://{bucket}/{key}: {e}")
            return False
