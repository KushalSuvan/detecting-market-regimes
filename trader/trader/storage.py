"""Where state and the trade log live: local files, or Azure Blob Storage.

Both stores have the same three methods, so the rest of the code doesn't
care which one it gets. Names are paths like "state/test/state.json".
"""

from pathlib import Path


class LocalStore:
    """Files on disk, relative to `root` (absolute names are used as-is)."""

    def __init__(self, root: str | Path = "."):
        self._root = Path(root)

    def read(self, name: str) -> str | None:
        path = self._root / name
        return path.read_text() if path.exists() else None

    def write(self, name: str, text: str) -> None:
        """Atomic: write a temp file, then rename over the old one."""
        path = self._root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text)
        tmp.replace(path)

    def append(self, name: str, text: str) -> None:
        path = self._root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            f.write(text)


class BlobStore:
    """Blobs in one Azure Storage container."""

    def __init__(self, connection_string: str, container: str):
        from azure.storage.blob import BlobServiceClient   # only needed on Azure

        service = BlobServiceClient.from_connection_string(connection_string)
        self._container = service.get_container_client(container)
        if not self._container.exists():
            self._container.create_container()

    def read(self, name: str) -> str | None:
        blob = self._container.get_blob_client(name)
        if not blob.exists():
            return None
        return blob.download_blob().readall().decode()

    def write(self, name: str, text: str) -> None:
        """A single upload replaces the blob in one step."""
        self._container.get_blob_client(name).upload_blob(text.encode(), overwrite=True)

    def append(self, name: str, text: str) -> None:
        blob = self._container.get_blob_client(name)
        if not blob.exists():
            blob.create_append_blob()
        blob.append_block(text.encode())
