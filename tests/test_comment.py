import pytest

from flaskr.db import get_db


def test_comment_create_login_required(client):
    response = client.post("/comment/1/create", data={"body": "test comment"})
    assert response.headers["Location"] == "/auth/login"


def test_comment_create_validate(client, auth):
    auth.login()
    response = client.post("/comment/1/create", data={"body": ""}, follow_redirects=True)
    assert b"Comment content is required." in response.data
    response = client.post("/comment/1/create", data={"body": "   "}, follow_redirects=True)
    assert b"Comment content is required." in response.data


def test_comment_create(client, auth, app):
    auth.login()
    response = client.post("/comment/1/create", data={"body": "test comment"})
    assert response.headers["Location"] == "/1"

    with app.app_context():
        db = get_db()
        count = db.execute("SELECT COUNT(id) FROM comment").fetchone()[0]
        assert count == 1
        comment = db.execute("SELECT * FROM comment WHERE id = 1").fetchone()
        assert comment["body"] == "test comment"
        assert comment["author_id"] == 1
        assert comment["post_id"] == 1


def test_comment_delete_login_required(client):
    response = client.post("/comment/1/delete")
    assert response.headers["Location"] == "/auth/login"


def test_comment_delete_author_required(app, client, auth):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO comment (post_id, author_id, body) VALUES (1, 1, 'test comment')"
        )
        db.commit()

    auth.login(username="other", password="other")
    assert client.post("/comment/1/delete").status_code == 403


def test_comment_delete(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO comment (post_id, author_id, body) VALUES (1, 1, 'test comment')"
        )
        db.commit()

    auth.login()
    response = client.post("/comment/1/delete")
    assert response.headers["Location"] == "/1"

    with app.app_context():
        db = get_db()
        comment = db.execute("SELECT * FROM comment WHERE id = 1").fetchone()
        assert comment is None


def test_post_detail_shows_comments(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO comment (post_id, author_id, body) VALUES (1, 1, 'test comment')"
        )
        db.commit()

    response = client.get("/1")
    assert b"test comment" in response.data
    assert b"Comments (1)" in response.data


def test_only_post_author_can_see_delete_button(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO comment (post_id, author_id, body) VALUES (1, 2, 'other comment')"
        )
        db.commit()

    auth.login(username="other", password="other")
    response = client.get("/1")
    assert b"Delete" not in response.data

    auth.login()
    response = client.get("/1")
    assert b"Delete" in response.data
