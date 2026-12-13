"""Tests for the quiz game flow."""

from typing import Dict, List

from httpx import AsyncClient

from app.tests.conftest import signup_and_login

QUESTIONS: List[Dict] = [
    {"question": "2 + 2 = ?", "options": ["3", "4"], "answer": "4", "category": "Math"},
    {"question": "3 x 3 = ?", "options": ["9", "6"], "answer": "9", "category": "Math"},
    {"question": "Capital of France?", "options": ["Paris", "Rome"], "answer": "Paris", "category": "Geo"},
]
ANSWERS = {q["question"]: q["answer"] for q in QUESTIONS}


async def _seed(client: AsyncClient) -> None:
    for q in QUESTIONS:
        assert (await client.post("/api/v1/questions", json=q)).status_code == 201


async def test_categories(client: AsyncClient) -> None:
    await _seed(client)
    resp = await client.get("/api/v1/game/categories")
    assert resp.status_code == 200
    assert resp.json()["data"] == [
        {"category": "Geo", "question_count": 1},
        {"category": "Math", "question_count": 2},
    ]


async def test_full_game_flow(client: AsyncClient) -> None:
    await _seed(client)

    start = await client.post("/api/v1/game/start", json={"category": "Math", "count": 5})
    assert start.status_code == 201
    game = start.json()["data"]
    assert game["status"] == "in_progress"
    assert game["total_questions"] == 2  # only 2 Math questions exist
    for q in game["questions"]:
        assert q["correct_answer"] is None  # answers hidden before answering
    game_id = game["id"]

    first, second = game["questions"]
    ok = await client.post(
        f"/api/v1/game/{game_id}/answer",
        json={"question_id": first["question_id"], "selected_option": ANSWERS[first["question"]]},
    )
    assert ok.status_code == 200
    result = ok.json()["data"]
    assert result["is_correct"] is True
    assert result["score"] == 1
    assert result["game_status"] == "in_progress"

    again = await client.post(
        f"/api/v1/game/{game_id}/answer",
        json={"question_id": first["question_id"], "selected_option": ANSWERS[first["question"]]},
    )
    assert again.status_code == 409

    bad_option = await client.post(
        f"/api/v1/game/{game_id}/answer",
        json={"question_id": second["question_id"], "selected_option": "banana"},
    )
    assert bad_option.status_code == 422

    wrong = next(o for o in second["options"] if o != ANSWERS[second["question"]])
    last = await client.post(
        f"/api/v1/game/{game_id}/answer",
        json={"question_id": second["question_id"], "selected_option": wrong},
    )
    assert last.status_code == 200
    last_data = last.json()["data"]
    assert last_data["is_correct"] is False
    assert last_data["correct_answer"] == ANSWERS[second["question"]]
    assert last_data["game_status"] == "finished"  # auto-finished

    detail = (await client.get(f"/api/v1/game/{game_id}")).json()["data"]
    assert detail["status"] == "finished"
    assert detail["score"] == 1
    assert all(q["correct_answer"] for q in detail["questions"])

    history = (await client.get("/api/v1/game/history")).json()["data"]
    assert history["total"] == 1
    assert history["items"][0]["accuracy"] == 50.0

    stats = (await client.get("/api/v1/game/stats/me")).json()["data"]
    assert stats == {
        "games_played": 1,
        "total_score": 1,
        "best_score": 1,
        "total_answered": 2,
        "accuracy": 50.0,
    }


async def test_finish_early_and_errors(client: AsyncClient) -> None:
    await _seed(client)

    none = await client.post("/api/v1/game/start", json={"category": "History"})
    assert none.status_code == 404

    game_id = (await client.post("/api/v1/game/start", json={"count": 3})).json()["data"]["id"]
    fin = await client.post(f"/api/v1/game/{game_id}/finish")
    assert fin.status_code == 200
    data = fin.json()["data"]
    assert data["status"] == "finished"
    assert data["score"] == 0
    assert all(q["correct_answer"] for q in data["questions"])  # revealed after finish

    assert (await client.post(f"/api/v1/game/{game_id}/finish")).status_code == 409
    q_id = data["questions"][0]["question_id"]
    late = await client.post(
        f"/api/v1/game/{game_id}/answer", json={"question_id": q_id, "selected_option": "x"}
    )
    assert late.status_code == 409

    assert (await client.get("/api/v1/game/not-an-id")).status_code == 422
    assert (await client.get("/api/v1/game/507f1f77bcf86cd799439011")).status_code == 404


async def test_games_are_private_and_leaderboard(client: AsyncClient) -> None:
    await _seed(client)
    game = (await client.post("/api/v1/game/start", json={"count": 3})).json()["data"]
    for q in game["questions"]:
        await client.post(
            f"/api/v1/game/{game['id']}/answer",
            json={"question_id": q["question_id"], "selected_option": ANSWERS[q["question"]]},
        )

    other_token = await signup_and_login(
        client, {"email": "rival@example.com", "number": "1234567890", "password": "pass1234"}
    )
    other = {"Authorization": f"Bearer {other_token}"}
    assert (await client.get(f"/api/v1/game/{game['id']}", headers=other)).status_code == 404

    rival_game = (
        await client.post("/api/v1/game/start", json={"count": 1}, headers=other)
    ).json()["data"]
    await client.post(f"/api/v1/game/{rival_game['id']}/finish", headers=other)

    board = (await client.get("/api/v1/game/leaderboard")).json()["data"]
    assert [row["rank"] for row in board] == [1, 2]
    assert board[0]["total_score"] == 3
    assert board[0]["player"] == "pl***@example.com"
    assert board[1]["total_score"] == 0
