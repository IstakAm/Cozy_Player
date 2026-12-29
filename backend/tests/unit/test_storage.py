
from contextlib import asynccontextmanager
from io import BytesIO

import pytest
from botocore.exceptions import ClientError

from app.infrastructure.storage import (
    ObjectStorage,
    MULTIPART_THRESHOLD,
    PART_SIZE,
)


class FakeStorageClient:
    def __init__(self):
        self.calls = []
        self.bucket_exists = True
        self.fail_upload_part = False

    async def head_bucket(self, **kwargs):
        self.calls.append(("head_bucket", kwargs))

        if not self.bucket_exists:
            raise ClientError(
                {
                    "Error": {
                        "Code": "404",
                    }
                },
                "HeadBucket",
            )

    async def create_bucket(self, **kwargs):
        self.calls.append(("create_bucket", kwargs))

    async def put_object(self, **kwargs):
        self.calls.append(("put_object", kwargs))
        return {"ETag": "small-etag"}

    async def create_multipart_upload(self, **kwargs):
        self.calls.append(("create_multipart_upload", kwargs))
        return {"UploadId": "upload-123"}

    async def upload_part(self, **kwargs):
        self.calls.append(("upload_part", kwargs))

        if self.fail_upload_part:
            raise RuntimeError("Upload failed")

        return {"ETag": f"part-{kwargs['PartNumber']}"}

    async def complete_multipart_upload(self, **kwargs):
        self.calls.append(("complete_multipart_upload", kwargs))
        return {"ETag": "multipart-etag"}

    async def abort_multipart_upload(self, **kwargs):
        self.calls.append(("abort_multipart_upload", kwargs))

    async def delete_object(self, **kwargs):
        self.calls.append(("delete_object", kwargs))

    async def head_object(self, **kwargs):
        self.calls.append(("head_object", kwargs))

        return {
            "ContentLength": 1024,
            "ContentType": "audio/mpeg",
            "ETag": "test-etag",
            "LastModified": "test-date",
        }

    async def generate_presigned_url(self, *args, **kwargs):
        self.calls.append(("generate_presigned_url", args, kwargs))
        return "https://example.com/download"

    async def get_object(self, **kwargs):
        self.calls.append(("get_object", kwargs))
        return {"Body": FakeStreamingBody()}


class FakeStreamingContent:
    async def iter_chunked(self, chunk_size):
        yield b"chunk-1"
        yield b"chunk-2"


class FakeStreamingBody:
    def __init__(self):
        self.content = FakeStreamingContent()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass


@pytest.fixture
def storage():
    instance = ObjectStorage()
    instance._client = FakeStorageClient()
    return instance


@pytest.mark.asyncio
async def test_uninitialized_storage_raises():
    instance = ObjectStorage()

    with pytest.raises(RuntimeError):
        instance._get_client()


@pytest.mark.asyncio
async def test_ensure_bucket_existing(storage):
    await storage.ensure_bucket()

    assert storage._client.calls[0][0] == "head_bucket"

    assert not any(
        call[0] == "create_bucket"
        for call in storage._client.calls
    )


@pytest.mark.asyncio
async def test_ensure_bucket_creates_missing_bucket(storage):
    storage._client.bucket_exists = False

    await storage.ensure_bucket()

    operations = [
        call[0]
        for call in storage._client.calls
    ]

    assert operations == [
        "head_bucket",
        "create_bucket",
    ]


@pytest.mark.asyncio
async def test_small_file_upload(storage):
    file_obj = BytesIO(b"audio-data")

    result = await storage.upload_file(
        object_key="audio/test.mp3",
        file_obj=file_obj,
        file_size=10,
        content_type="audio/mpeg",
    )

    assert result == {
        "object_key": "audio/test.mp3",
        "etag": "small-etag",
        "size": 10,
    }

    operation = storage._client.calls[0]

    assert operation[0] == "put_object"
    assert operation[1]["Body"] == b"audio-data"


@pytest.mark.asyncio
async def test_multipart_upload(storage):
    file_obj = BytesIO(
        b"a" * (PART_SIZE + 10)
    )

    result = await storage.upload_file(
        object_key="audio/large.mp3",
        file_obj=file_obj,
        file_size=MULTIPART_THRESHOLD + 1,
        content_type="audio/mpeg",
    )

    assert result["object_key"] == "audio/large.mp3"
    assert result["etag"] == "multipart-etag"

    operations = [
        call[0]
        for call in storage._client.calls
    ]

    assert "create_multipart_upload" in operations
    assert "upload_part" in operations
    assert "complete_multipart_upload" in operations


@pytest.mark.asyncio
async def test_multipart_upload_aborts_on_failure(storage):
    storage._client.fail_upload_part = True

    file_obj = BytesIO(
        b"a" * (MULTIPART_THRESHOLD + 1)
    )

    with pytest.raises(RuntimeError, match="Upload failed"):
        await storage.upload_file(
            object_key="audio/failure.mp3",
            file_obj=file_obj,
            file_size=MULTIPART_THRESHOLD + 1,
            content_type="audio/mpeg",
        )

    operations = [
        call[0]
        for call in storage._client.calls
    ]

    assert "abort_multipart_upload" in operations
    assert "complete_multipart_upload" not in operations


@pytest.mark.asyncio
async def test_delete_object(storage):
    await storage.delete_object("audio/test.mp3")

    operation = storage._client.calls[0]

    assert operation[0] == "delete_object"
    assert operation[1]["Key"] == "audio/test.mp3"


@pytest.mark.asyncio
async def test_get_object_metadata(storage):
    result = await storage.get_object_metadata(
        "audio/test.mp3"
    )

    assert result["size"] == 1024
    assert result["content_type"] == "audio/mpeg"
    assert result["etag"] == "test-etag"


@pytest.mark.asyncio
async def test_generate_download_url(storage):
    result = await storage.generate_download_url(
        "audio/test.mp3",
        expires_in=600,
    )

    assert result == "https://example.com/download"

    operation = storage._client.calls[0]

    assert operation[0] == "generate_presigned_url"
    assert operation[2]["ExpiresIn"] == 600


@pytest.mark.asyncio
async def test_stream_object(storage):
    chunks = []

    async for chunk in storage.stream_object(
        "audio/test.mp3",
        start=0,
        end=1023,
        chunk_size=512,
    ):
        chunks.append(chunk)

    assert chunks == [
        b"chunk-1",
        b"chunk-2",
    ]

    operation = storage._client.calls[0]

    assert operation[0] == "get_object"
    assert operation[1]["Range"] == "bytes=0-1023"
