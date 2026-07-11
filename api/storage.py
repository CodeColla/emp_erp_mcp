"""
Object storage for the document vault — MinIO in this deployment, but coded
against the S3 API so a move to any S3-compatible store is config-only.

Files are NEVER served directly: clients get a short-lived presigned URL only
after the API has done its RBAC check (see api/routers/documents.py).
"""

from functools import lru_cache
from typing import BinaryIO

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import ClientError

from api.config import settings


class ObjectStorage:
    def __init__(self):
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            config=BotoConfig(signature_version="s3v4"),
            region_name="us-east-1",  # MinIO ignores this but boto requires it
        )
        self._bucket = settings.s3_bucket
        self._bucket_checked = False

    def _ensure_bucket(self) -> None:
        if self._bucket_checked:
            return
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self._bucket)
        self._bucket_checked = True

    def put(self, key: str, fileobj: BinaryIO, content_type: str) -> None:
        self._ensure_bucket()
        self._client.upload_fileobj(
            fileobj, self._bucket, key,
            ExtraArgs={"ContentType": content_type},
        )

    def presigned_url(self, key: str, download_filename: str, inline: bool = False) -> str:
        """Short-lived GET URL. inline=True renders in the browser (preview);
        otherwise it downloads under the original filename."""
        self._ensure_bucket()
        disposition = "inline" if inline else f'attachment; filename="{download_filename}"'
        return self._client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ResponseContentDisposition": disposition,
            },
            ExpiresIn=settings.s3_presign_expiry_seconds,
        )

    def delete(self, key: str) -> None:
        self._ensure_bucket()
        self._client.delete_object(Bucket=self._bucket, Key=key)


@lru_cache
def get_storage() -> ObjectStorage:
    return ObjectStorage()
