import pytest

from flaskr.db import get_db
from flaskr.like import get_like_count
from flaskr.like import has_liked


def test_like_toggle_login_required(client):
    response = client.post(
        "/like/toggle",
        data={"target_type": "post", "target_id": "1", "redirect_url": "/"},
    )
    assert response.headers["Location"] == "/auth/login"


def test_like_post(client, auth, app):
    auth.login()
    response = client.post(
        "/like/toggle",
        data={"target_type": "post", "target_id": "1", "redirect_url": "/"},
    )
    assert response.headers["Location"] == "/"

    with app.app_context():
        db = get_db()
        count = db.execute(
            "SELECT COUNT(id) FROM `like` WHERE target_type = 'post' AND target_id = 1"
        ).fetchone()[0]
        assert count == 1
        assert get_like_count("post", 1) == 1
        assert has_liked(1, "post", 1) is True


def test_unlike_post(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO `like` (user_id, target_type, target_id) VALUES (1, 'post', 1)"
        )
        db.commit()

    auth.login()
    client.post(
        "/like/toggle",
        data={"target_type": "post", "target_id": "1", "redirect_url": "/"},
    )

    with app.app_context():
        db = get_db()
        count = db.execute(
            "SELECT COUNT(id) FROM `like` WHERE target_type = 'post' AND target_id = 1"
        ).fetchone()[0]
        assert count == 0
        assert get_like_count("post", 1) == 0
        assert has_liked(1, "post", 1) is False


def test_like_comment(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO comment (post_id, author_id, body) VALUES (1, 1, 'test comment')"
        )
        db.commit()

    auth.login()
    client.post(
        "/like/toggle",
        data={"target_type": "comment", "target_id": "1", "redirect_url": "/1"},
    )

    with app.app_context():
        assert get_like_count("comment", 1) == 1
        assert has_liked(1, "comment", 1) is True


def test_unique_like_constraint(client, auth, app):
    auth.login()
    client.post(
        "/like/toggle",
        data={"target_type": "post", "target_id": "1", "redirect_url": "/"},
    )
    client.post(
        "/like/toggle",
        data={"target_type": "post", "target_id": "1", "redirect_url": "/"},
    )
    client.post(
        "/like/toggle",
        data={"target_type": "post", "target_id": "1", "redirect_url": "/"},
    )

    with app.app_context():
        count = get_like_count("post", 1)
        assert count == 1


def test_like_button_state(client, auth):
    response = client.get("/")
    assert b"like-btn liked" not in response.data

    auth.login()
    response = client.get("/")
    assert b"like-btn liked" not in response.data

    client.post(
        "/like/toggle",
        data={"target_type": "post", "target_id": "1", "redirect_url": "/"},
    )
    response = client.get("/")
    assert b"like-btn liked" in response.data


def test_like_count_display(client, auth, app):
    auth.login()
    for i in range(3):
        with app.app_context():
            db = get_db()
            db.execute(
                f"INSERT INTO `like` (user_id, target_type, target_id) VALUES ({i + 1}, 'post', 1)"
            )
            db.commit()

    response = client.get("/")
    assert b"3" in response.data
