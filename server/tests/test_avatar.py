"""Profile pictures: the default (none), uploading, replacing and removing one, and what's refused."""

import pytest

from app.api.deps import get_storage
from app.clients.storage import StorageError
from app.services.avatars import MAX_BYTES

pytestmark = pytest.mark.anyio

ME = "/api/v1/users/me"
AVATAR = "/api/v1/users/me/avatar"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 64


class FakeStorage:
    """The media bucket, in memory."""

    def __init__(self, fail: bool = False) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.fail = fail

    def put(self, key: str, data: bytes, content_type: str) -> None:
        if self.fail:
            raise StorageError("bucket unreachable")
        self.objects[key] = (data, content_type)

    def delete(self, key: str) -> None:
        self.objects.pop(key, None)


@pytest.fixture
def storage(app) -> FakeStorage:
    fake = FakeStorage()
    app.dependency_overrides[get_storage] = lambda: fake
    return fake


@pytest.fixture
async def headers(api) -> dict[str, str]:
    await api.post(
        "/api/v1/auth/register",
        json={
            "username": "alexj",
            "fullName": "Alex Johnson",
            "email": "alex@example.com",
            "password": "correct-horse",
        },
    )
    login = await api.post("/api/v1/auth/login", json={"email": "alex@example.com", "password": "correct-horse"})
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


def picture(data: bytes, name: str = "me.png", content_type: str = "image/png") -> dict:
    return {"file": (name, data, content_type)}


async def test_a_new_account_has_the_default_picture(api, headers):
    me = (await api.get(ME, headers=headers)).json()
    dashboard = (await api.get(f"{ME}/dashboard", headers=headers)).json()["data"]
    profile = (await api.get(f"{ME}/profile", headers=headers)).json()["data"]

    assert me["avatarUrl"] is None
    assert dashboard["user"]["avatarUrl"] is None
    assert profile["avatarUrl"] is None


@pytest.mark.parametrize(("data", "content_type"), [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")])
async def test_uploading_a_picture_stores_it_and_returns_its_url(api, headers, storage, data, content_type):
    response = await api.put(AVATAR, files=picture(data), headers=headers)

    assert response.status_code == 200
    [(key, (stored, stored_type))] = storage.objects.items()
    assert key.startswith("avatars/1/")
    assert (stored, stored_type) == (data, content_type)  # the type comes from the bytes, not the upload
    assert response.json()["avatarUrl"] == f"/{key}"  # under MEDIA_BASE_URL (empty in tests)
    assert (await api.get(f"{ME}/profile", headers=headers)).json()["data"]["avatarUrl"] == f"/{key}"


async def test_a_new_picture_replaces_and_deletes_the_old_one(api, headers, storage):
    first = (await api.put(AVATAR, files=picture(PNG), headers=headers)).json()["avatarUrl"]
    second = (await api.put(AVATAR, files=picture(JPEG, "me.jpg", "image/jpeg"), headers=headers)).json()["avatarUrl"]

    assert first != second
    assert list(storage.objects) == [second.lstrip("/")]


async def test_removing_goes_back_to_the_default_picture(api, headers, storage):
    await api.put(AVATAR, files=picture(PNG), headers=headers)

    response = await api.delete(AVATAR, headers=headers)

    assert response.json()["avatarUrl"] is None
    assert storage.objects == {}


@pytest.mark.parametrize(
    "data",
    [b"not a picture at all", b"GIF89a" + b"\x00" * 64, PNG + b"\x00" * MAX_BYTES],
    ids=["text", "gif", "too-large"],
)
async def test_anything_but_a_small_jpeg_png_or_webp_is_refused(api, headers, storage, data):
    response = await api.put(AVATAR, files=picture(data), headers=headers)  # declared as image/png every time

    assert response.status_code == 400
    assert storage.objects == {}
    assert (await api.get(ME, headers=headers)).json()["avatarUrl"] is None


async def test_uploads_are_unavailable_without_a_bucket(api, headers, app):
    app.dependency_overrides[get_storage] = lambda: None

    response = await api.put(AVATAR, files=picture(PNG), headers=headers)

    assert response.status_code == 503


async def test_a_bucket_failure_keeps_the_old_picture(api, headers, app, storage):
    before = (await api.put(AVATAR, files=picture(PNG), headers=headers)).json()["avatarUrl"]
    storage.fail = True

    response = await api.put(AVATAR, files=picture(JPEG), headers=headers)

    assert response.status_code == 503
    assert (await api.get(ME, headers=headers)).json()["avatarUrl"] == before


async def test_uploading_needs_a_signed_in_user(api, storage):
    assert (await api.put(AVATAR, files=picture(PNG))).status_code == 401
