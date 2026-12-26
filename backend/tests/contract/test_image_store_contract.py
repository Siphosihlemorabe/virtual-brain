"""Every ImageStore must pass these (F21): the local folder now, S3 when deployed (architecture: screenshots)."""

from collections.abc import Callable
from pathlib import Path

import pytest

from vb.capture.images import FolderImageStore, ImageNotFound, ImageStore

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


@pytest.fixture(params=[pytest.param(FolderImageStore, id="folder")])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> ImageStore:
    make: Callable[[Path], ImageStore] = request.param
    return make(tmp_path)


def test_an_image_comes_back_as_it_was_stored(store: ImageStore) -> None:
    key = store.put(PNG, "image/png")
    assert store.get(key) == PNG


def test_each_image_gets_its_own_key(store: ImageStore) -> None:
    assert store.put(PNG, "image/png") != store.put(PNG, "image/png")


def test_a_deleted_image_is_gone(store: ImageStore) -> None:
    key = store.put(PNG, "image/png")
    store.delete(key)
    with pytest.raises(ImageNotFound):
        store.get(key)


def test_deleting_twice_is_fine(store: ImageStore) -> None:
    key = store.put(PNG, "image/png")
    store.delete(key)
    store.delete(key)  # a retried delete must not fail


@pytest.mark.parametrize("key", ["../outside.png", "..\\outside.png", "/etc/passwd", "a/b.png", ""])
def test_a_key_can_never_reach_outside_the_store(store: ImageStore, key: str) -> None:
    with pytest.raises(ImageNotFound):
        store.get(key)
    store.delete(key)  # refused quietly: nothing outside the store is ever touched
