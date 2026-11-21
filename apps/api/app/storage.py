"""Almacenamiento de adjuntos: Azure Blob (Managed Identity) o disco local en desarrollo."""

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from app.config import get_settings


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, blob_path: str) -> Path:
        path = (self.root / blob_path).resolve()
        if self.root.resolve() not in path.parents:
            raise ValueError("Ruta inválida")
        return path

    def upload(self, blob_path: str, data: bytes, content_type: str) -> None:
        path = self._path(blob_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def download(self, blob_path: str) -> Iterator[bytes]:
        with self._path(blob_path).open("rb") as fh:
            while chunk := fh.read(64 * 1024):
                yield chunk


class BlobStorage:
    def __init__(self, account_url: str, container: str) -> None:
        from azure.identity import DefaultAzureCredential
        from azure.storage.blob import BlobServiceClient

        service = BlobServiceClient(account_url=account_url, credential=DefaultAzureCredential())
        self.container = service.get_container_client(container)

    def upload(self, blob_path: str, data: bytes, content_type: str) -> None:
        from azure.storage.blob import ContentSettings

        self.container.upload_blob(
            blob_path, data, overwrite=False, content_settings=ContentSettings(content_type=content_type)
        )

    def download(self, blob_path: str) -> Iterator[bytes]:
        yield from self.container.download_blob(blob_path).chunks()


@lru_cache
def get_storage() -> LocalStorage | BlobStorage:
    settings = get_settings()
    if settings.storage_account_url:
        return BlobStorage(settings.storage_account_url, settings.storage_container)
    return LocalStorage(settings.local_upload_dir)
