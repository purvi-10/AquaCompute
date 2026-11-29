import pytest
from fastapi.testclient import TestClient

import db
import llm
from main import app
import rate_limiter


@pytest.fixture(autouse=True)
def setup_test_db(tmp_path, monkeypatch):
    """Set up an isolated temporary SQLite database for each test."""
    rate_limiter.limiter.reset()
    db_file = tmp_path / "test_chat_threads.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    db.init_db()
    yield
    rate_limiter.limiter.reset()


@pytest.fixture
def mock_llm_ask(monkeypatch):
    """Mock the llm.ask function to avoid external Groq API calls."""
    def _fake_ask(prompt: str, model_id: str, **kwargs) -> dict:
        return {
            "text": f"Simulated reply to: {prompt}",
            "input_tokens": 80,
            "output_tokens": 160,
        }
    monkeypatch.setattr(llm, "ask", _fake_ask)
    return _fake_ask


client = TestClient(app)


def _create_user(name: str, email: str) -> tuple[dict, str]:
    user = db.create_user(name=name, email=email, password="Password123!")
    token = db.create_session(user["id"])
    return user, token


def test_thread_endpoints_require_authentication():
    """Verify that thread listing, retrieval, and deletion require authentication and reject unauthenticated requests with 401."""
    # List threads without auth
    res_list = client.get("/api/chat/threads")
    assert res_list.status_code == 401

    # Get thread details without auth
    res_get = client.get("/api/chat/threads/some-thread-id")
    assert res_get.status_code == 401

    # Delete thread without auth
    res_del = client.delete("/api/chat/threads/some-thread-id")
    assert res_del.status_code == 401


def test_user_can_load_their_own_thread_messages(mock_llm_ask):
    """Verify that clicking a recent conversation retrieves authentic stored messages in chronological order."""
    user, token = _create_user("Alice", "alice@chat.test")
    headers = {"Authorization": f"Bearer {token}"}

    # Start a conversation
    chat_res = client.post(
        "/chat",
        headers=headers,
        json={"prompt": "First message about green compute", "region": "IN"},
    )
    assert chat_res.status_code == 200
    thread_id = chat_res.json()["conversation_id"]
    assert thread_id is not None

    # Retrieve full thread details using the thread ID (Issue 2)
    details_res = client.get(f"/api/chat/threads/{thread_id}", headers=headers)
    assert details_res.status_code == 200
    data = details_res.json()

    assert data["thread"]["id"] == thread_id
    assert data["thread"]["user_id"] == user["id"]
    assert len(data["messages"]) == 2  # user prompt + assistant reply

    user_msg = data["messages"][0]
    bot_msg = data["messages"][1]

    assert user_msg["role"] == "user"
    assert user_msg["content"] == "First message about green compute"
    assert bot_msg["role"] == "assistant"
    assert "Simulated reply to: First message about green compute" in bot_msg["content"]
    assert bot_msg["routing"]["tier"] in {"small", "medium", "large"}
    assert bot_msg["footprint"]["water_l"] > 0


def test_user_cannot_access_another_users_thread_idor_protected(mock_llm_ask):
    """Verify strict IDOR protection: User B cannot access User A's conversation history."""
    user_a, token_a = _create_user("UserA", "usera@chat.test")
    user_b, token_b = _create_user("UserB", "userb@chat.test")

    # User A creates a conversation
    chat_res = client.post(
        "/chat",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"prompt": "User A secret topic"},
    )
    thread_id = chat_res.json()["conversation_id"]

    # User B attempts to access User A's conversation
    unauthorized_res = client.get(
        f"/api/chat/threads/{thread_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert unauthorized_res.status_code == 404
    assert unauthorized_res.json()["detail"] == "Thread not found"


def test_user_cannot_delete_another_users_thread(mock_llm_ask):
    """Verify that User B cannot delete User A's conversation."""
    user_a, token_a = _create_user("UserA", "usera2@chat.test")
    user_b, token_b = _create_user("UserB", "userb2@chat.test")

    chat_res = client.post(
        "/chat",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"prompt": "User A private thread"},
    )
    thread_id = chat_res.json()["conversation_id"]

    # User B attempts to delete User A's thread
    del_res = client.delete(
        f"/api/chat/threads/{thread_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert del_res.status_code == 404

    # Verify thread still exists for User A
    verify_res = client.get(
        f"/api/chat/threads/{thread_id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert verify_res.status_code == 200
    assert len(verify_res.json()["messages"]) == 2


def test_continue_existing_conversation(mock_llm_ask):
    """Verify that sending a message with conversation_id appends to the same thread without creating a new one."""
    user, token = _create_user("Chatter", "chatter@chat.test")
    headers = {"Authorization": f"Bearer {token}"}

    # Message 1
    res1 = client.post("/chat", headers=headers, json={"prompt": "Message 1"})
    thread_id1 = res1.json()["conversation_id"]

    # Message 2 in the same conversation
    res2 = client.post(
        "/chat",
        headers=headers,
        json={"prompt": "Message 2", "conversation_id": thread_id1},
    )
    thread_id2 = res2.json()["conversation_id"]
    assert thread_id1 == thread_id2

    # Check thread messages: must have 4 messages in chronological order
    details_res = client.get(f"/api/chat/threads/{thread_id1}", headers=headers)
    assert details_res.status_code == 200
    msgs = details_res.json()["messages"]
    assert len(msgs) == 4
    assert msgs[0]["content"] == "Message 1"
    assert msgs[2]["content"] == "Message 2"


def test_new_chat_creates_new_thread_preserving_previous(mock_llm_ask):
    """Verify that starting a new chat creates a separate conversation and keeps the old one in recent threads."""
    user, token = _create_user("MultiChatter", "multichat@chat.test")
    headers = {"Authorization": f"Bearer {token}"}

    # Thread 1
    res1 = client.post("/chat", headers=headers, json={"prompt": "Thread 1 prompt"})
    t1 = res1.json()["conversation_id"]

    # Thread 2 (New Chat, conversation_id = None)
    res2 = client.post("/chat", headers=headers, json={"prompt": "Thread 2 prompt"})
    t2 = res2.json()["conversation_id"]
    assert t1 != t2

    # Check thread list: both threads must be returned
    threads_res = client.get("/api/chat/threads", headers=headers)
    assert threads_res.status_code == 200
    thread_ids = [t["id"] for t in threads_res.json()["threads"]]
    assert t1 in thread_ids
    assert t2 in thread_ids


def test_thread_deletion_cascades_messages(mock_llm_ask):
    """Verify that deleting a thread removes the thread and cascades to remove its messages."""
    user, token = _create_user("DeleteTester", "deletetester@chat.test")
    headers = {"Authorization": f"Bearer {token}"}

    res = client.post("/chat", headers=headers, json={"prompt": "Temporary conversation"})
    thread_id = res.json()["conversation_id"]

    # Delete thread
    del_res = client.delete(f"/api/chat/threads/{thread_id}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    # Ensure it no longer appears in thread list
    threads_res = client.get("/api/chat/threads", headers=headers)
    assert thread_id not in [t["id"] for t in threads_res.json()["threads"]]

    # Ensure details return 404
    details_res = client.get(f"/api/chat/threads/{thread_id}", headers=headers)
    assert details_res.status_code == 404
