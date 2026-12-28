
import asyncio
from contextlib import AsyncExitStack
from typing import Any, BinaryIO

import aioboto3
from botocore.config import Config
from botocore.exceptions import ClientError
from app.core.config import settings
from collections.abc import AsyncIterator

_client: Any | None = None
_exit_stack: AsyncExitStack | None = None

# Keep individual reads bounded in memory.
MULTIPART_THRESHOLD = 8 * 1024 * 1024
PART_SIZE = 8 * 1024 * 1024


async def init_storage() -> None:
    global _client, _exit_stack

    session = aioboto3.Session()

    _exit_stack = AsyncExitStack()

    _client = await _exit_stack.enter_async_context(
        session.client(
            "s3",
            endpoint_url=settings.MINIO_ENDPOINT,
            aws_access_key_id=settings.MINIO_ROOT_USER,
            aws_secret_access_key=(
                settings.MINIO_ROOT_PASSWORD.get_secret_value()
            ),
            region_name=settings.MINIO_REGION,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )
    )

    await ensure_bucket()


async def close_storage() -> None:
    global _client, _exit_stack

    if _exit_stack is not None:
        await _exit_stack.aclose()

    _client = None
    _exit_stack = None


def get_storage_client() -> Any:
    if _client is None:
        raise RuntimeError("Storage client has not been initialized")

    return _client


async def ensure_bucket() -> None:
    client = get_storage_client()

    try:
        await client.head_bucket(
            Bucket=settings.MINIO_BUCKET
        )

    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code")

        if error_code not in {"404", "NoSuchBucket", "NotFound"}:
            raise

        await client.create_bucket(
            Bucket=settings.MINIO_BUCKET
        )


async def check_storage() -> bool:
    await get_storage_client().head_bucket(
        Bucket=settings.MINIO_BUCKET
    )

    return True


async def delete_object(object_key: str) -> None:
    await get_storage_client().delete_object(
        Bucket=settings.MINIO_BUCKET,
        Key=object_key,
    )


async def get_object_metadata(object_key: str) -> dict:
    response = await get_storage_client().head_object(
        Bucket=settings.MINIO_BUCKET,
        Key=object_key,
    )

    return {
        "size": response["ContentLength"],
        "content_type": response.get("ContentType"),
        "etag": response.get("ETag"),
        "last_modified": response.get("LastModified"),
    }


async def generate_download_url(
    object_key: str,
    expires_in: int = 300,
) -> str:
    return await get_storage_client().generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.MINIO_BUCKET,
            "Key": object_key,
        },
        ExpiresIn=expires_in,
    )



async def upload_file(
    object_key: str,
    file_obj: BinaryIO,
    file_size: int,
    content_type: str,
) -> dict:
    client = get_storage_client()

    await asyncio.to_thread(file_obj.seek, 0)

    # Small files: one bounded read.
    if file_size <= MULTIPART_THRESHOLD:
        body = await asyncio.to_thread(file_obj.read)

        response = await client.put_object(
            Bucket=settings.MINIO_BUCKET,
            Key=object_key,
            Body=body,
            ContentType=content_type,
        )

        return {
            "object_key": object_key,
            "etag": response.get("ETag"),
            "size": file_size,
        }

    # Large files: multipart upload.
    multipart = await client.create_multipart_upload(
        Bucket=settings.MINIO_BUCKET,
        Key=object_key,
        ContentType=content_type,
    )

    upload_id = multipart["UploadId"]
    parts = []

    try:
        part_number = 1

        while True:
            chunk = await asyncio.to_thread(
                file_obj.read,
                PART_SIZE,
            )

            if not chunk:
                break

            response = await client.upload_part(
                Bucket=settings.MINIO_BUCKET,
                Key=object_key,
                UploadId=upload_id,
                PartNumber=part_number,
                Body=chunk,
            )

            parts.append({
                "PartNumber": part_number,
                "ETag": response["ETag"],
            })

            part_number += 1

        if not parts:
            raise ValueError("Cannot complete an empty multipart upload")

        response = await client.complete_multipart_upload(
            Bucket=settings.MINIO_BUCKET,
            Key=object_key,
            UploadId=upload_id,
            MultipartUpload={"Parts": parts},
        )

        return {
            "object_key": object_key,
            "etag": response.get("ETag"),
            "size": file_size,
        }

    except Exception:
        await client.abort_multipart_upload(
            Bucket=settings.MINIO_BUCKET,
            Key=object_key,
            UploadId=upload_id,
        )
        raise





async def stream_object(
    object_key: str,
    start: int | None = None,
    end: int | None = None,
    chunk_size: int = 1024 * 1024,
) -> AsyncIterator[bytes]:

    client = get_storage_client()

    params = {
        "Bucket": settings.MINIO_BUCKET,
        "Key": object_key,
    }

    if start is not None and end is not None:
        params["Range"] = f"bytes={start}-{end}"

    response = await client.get_object(**params)

    async with response["Body"] as body:
        async for chunk in body.content.iter_chunked(chunk_size):
            if chunk:
                yield chunk
