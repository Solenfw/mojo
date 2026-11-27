"""The admin portal: who can open it, the figures it shows, and managing accounts."""

import pytest
from sqlalchemy import select, update

from app.models import AuthSession, ProficiencyLevel, User

pytestmark = pytest.mark.anyio

PASSWORD = "correct-horse"


async def sign_up(api, username: str) -> dict[str, str]:
    email = f"{username}@example.com"
    await api.post(
        "/api/v1/auth/register",
        json={"username": username, "fullName": username.title(), "email": email, "password": PASSWORD},
    )
    login = await api.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    return {"Authorization": f"Bearer {login.json()['data']['accessToken']}"}


async def user_id(session_factory, username: str) -> int:
    async with session_factory() as db:
        return await db.scalar(select(User.id).where(User.username == username))


@pytest.fixture
async def admin(api, session_factory) -> dict[str, str]:
    headers = await sign_up(api, "boss")
    async with session_factory() as db:
        await db.execute(update(User).where(User.username == "boss").values(role="admin"))
        await db.commit()
    return headers


async def test_only_admins_can_open_the_admin_routes(api, admin):
    learner = await sign_up(api, "alex")

    assert (await api.get("/api/v1/admin/overview")).status_code == 401
    refused = await api.get("/api/v1/admin/overview", headers=learner)
    assert refused.status_code == 403
    assert refused.json()["businessCode"] == "LMS-RESP-FORBIDDEN"
    assert (await api.get("/api/v1/admin/overview", headers=admin)).status_code == 200


async def test_me_tells_the_client_the_role(api, admin):
    learner = await sign_up(api, "alex")

    assert (await api.get("/api/v1/users/me", headers=admin)).json()["role"] == "admin"
    assert (await api.get("/api/v1/users/me", headers=learner)).json()["role"] == "learner"


async def test_overview_counts_learners_but_not_admins(api, admin):
    await sign_up(api, "alex")
    await sign_up(api, "sam")

    data = (await api.get("/api/v1/admin/overview", headers=admin)).json()["data"]

    assert (data["learners"], data["admins"], data["newThisWeek"], data["disabled"]) == (2, 1, 2, 0)
    assert len(data["activity"]) == 7
    assert [level["level"] for level in data["levels"]] == ["N5", "N4", "N3", "N2", "N1"]
    assert data["levels"][0]["learners"] == 2  # new accounts start at N5


async def test_users_can_be_searched_and_paged(api, admin):
    for name in ("alex", "sam", "alexis"):
        await sign_up(api, name)

    found = (await api.get("/api/v1/admin/users", params={"search": "ALEX"}, headers=admin)).json()["data"]
    first = (await api.get("/api/v1/admin/users", params={"pageSize": 2}, headers=admin)).json()["data"]
    second = (await api.get("/api/v1/admin/users", params={"pageSize": 2, "page": 2}, headers=admin)).json()["data"]

    assert sorted(user["username"] for user in found["items"]) == ["alex", "alexis"]
    assert found["total"] == 2
    assert (first["total"], len(first["items"]), len(second["items"])) == (4, 2, 2)  # three learners and the admin
    assert {user["username"] for user in first["items"] + second["items"]} == {"alex", "sam", "alexis", "boss"}


async def test_user_detail_shows_progress_and_sessions(api, admin, session_factory):
    await sign_up(api, "alex")
    alex = await user_id(session_factory, "alex")

    detail = (await api.get(f"/api/v1/admin/users/{alex}", headers=admin)).json()["data"]

    assert (detail["username"], detail["level"], detail["activeSessions"]) == ("alex", "N5", 1)
    assert len(detail["progress"]["levels"]) == 5
    assert (await api.get("/api/v1/admin/users/9999", headers=admin)).status_code == 404


async def test_admin_can_move_a_learner_and_make_them_admin(api, admin, session_factory):
    learner = await sign_up(api, "alex")
    alex = await user_id(session_factory, "alex")
    async with session_factory() as db:
        n3 = await db.scalar(select(ProficiencyLevel.id).where(ProficiencyLevel.name == "N3"))

    response = await api.patch(f"/api/v1/admin/users/{alex}", json={"levelId": n3, "role": "admin"}, headers=admin)

    assert response.status_code == 200
    assert (response.json()["data"]["level"], response.json()["data"]["role"]) == ("N3", "admin")
    assert (await api.get("/api/v1/admin/overview", headers=learner)).status_code == 200
    bad_level = await api.patch(f"/api/v1/admin/users/{alex}", json={"levelId": 9999}, headers=admin)
    assert bad_level.status_code == 400


async def test_disabling_signs_the_learner_out_and_blocks_login(api, admin, session_factory):
    learner = await sign_up(api, "alex")
    alex = await user_id(session_factory, "alex")

    disabled = await api.patch(f"/api/v1/admin/users/{alex}", json={"disabled": True}, headers=admin)

    assert disabled.json()["data"]["disabled"] is True
    assert disabled.json()["data"]["activeSessions"] == 0
    assert (await api.get("/api/v1/users/me", headers=learner)).status_code == 401
    login = await api.post("/api/v1/auth/login", json={"email": "alex@example.com", "password": PASSWORD})
    assert login.status_code == 403
    assert login.json()["businessCode"] == "LMS-AUTH-LOGIN-DISABLED"
    wrong = await api.post("/api/v1/auth/login", json={"email": "alex@example.com", "password": "wrong-password"})
    assert wrong.status_code == 401  # a wrong password doesn't reveal that the account is disabled

    await api.patch(f"/api/v1/admin/users/{alex}", json={"disabled": False}, headers=admin)
    again = await api.post("/api/v1/auth/login", json={"email": "alex@example.com", "password": PASSWORD})
    assert again.status_code == 200
    async with session_factory() as db:
        assert await db.scalar(
            select(AuthSession.id).where(AuthSession.user_id == alex, AuthSession.revoked_at.is_(None))
        )


async def test_admins_cannot_demote_or_disable_themselves(api, admin, session_factory):
    boss = await user_id(session_factory, "boss")

    demote = await api.patch(f"/api/v1/admin/users/{boss}", json={"role": "learner"}, headers=admin)
    disable = await api.patch(f"/api/v1/admin/users/{boss}", json={"disabled": True}, headers=admin)

    assert (demote.status_code, disable.status_code) == (400, 400)
    assert (await api.get("/api/v1/users/me", headers=admin)).json()["role"] == "admin"


async def test_content_summary_lists_every_level(api, admin):
    data = (await api.get("/api/v1/admin/content", headers=admin)).json()["data"]

    assert [level["name"] for level in data["levels"]] == ["N5", "N4", "N3", "N2", "N1"]
    assert all(level["courses"] == [] for level in data["levels"])  # the test database has no lessons
