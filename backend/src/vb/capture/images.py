"""Where screenshots are kept (F21). A port with one adapter now (architecture: ports and adapters).

- FolderImageStore: a folder on this computer (development, and the single server).
- Later: an S3 adapter for the deployed app (architecture: "Screenshots (F21): S3, private"), passing the same
  contract suite (tests/contract/test_image_store_contract.py).

Keys are made here, never by the caller, so a key can't point outside the store.
"""

import re
import uuid
from pathlib import Path
from typing import Protocol

from vb.core.config import get_settings

EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
KEY = re.compile(r"^[0-9a-f]{32}\.(png|jpg|webp)$")  # what put() makes; anything else is refused
DEFAULT_FOLDER = Path(__file__).resolve().parents[4] / "data" / "screenshots"  # repo/data/screenshots (git-ignored)


class ImageNotFound(Exception):
    """No image under that key (deleted, never stored, or not a key this store makes)."""


class ImageStore(Protocol):
    def put(self, data: bytes, content_type: str) -> str:
        """Stores the image and returns its new key."""
        ...

    def get(self, key: str) -> bytes:
        """The image's bytes. Raises ImageNotFound."""
        ...

    def delete(self, key: str) -> None:
        """Removes the image. Deleting a missing image is fine, so a retried delete can't fail."""
        ...


class FolderImageStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def put(self, data: bytes, content_type: str) -> str:
        key = f"{uuid.uuid4().hex}.{EXTENSIONS[content_type]}"
        (self.root / key).write_bytes(data)
        return key

    def get(self, key: str) -> bytes:
        path = self._path(key)
        if path is None or not path.is_file():
            raise ImageNotFound(key)
        return path.read_bytes()

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path is not None:
            path.unlink(missing_ok=True)

    def _path(self, key: str) -> Path | None:
        return self.root / key if KEY.match(key) else None


def image_store() -> ImageStore:
    configured = get_settings().screenshot_dir
    return FolderImageStore(Path(configured) if configured else DEFAULT_FOLDER)
