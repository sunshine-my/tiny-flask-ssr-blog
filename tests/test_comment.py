import pytest

from flaskr.db import get_db


def test_post_detail(client, auth):
    response = client.get("/1")
    assert response.status_code == 200
    assert b"test title" in response.data
    assert b"by test on" in response.data
    assert b"test\nbody" in response.data


def test_post_detail_not_found(client):
    response = client.get("/999")
    assert response.status_code == 404


def test_create_comment(client, auth, app):
    auth.login()
    response = client.post("/1/comment", data={"body": "Test comment"})
    assert response.headers["Location"] == "/1"

    with app.app_context():
        db = get_db()
        count = db.execute("SELECT COUNT(id) FROM comment").fetchone()[0]
        assert count == 1
        comment = db.execute("SELECT * FROM comment WHERE post_id = 1").fetchone()
        assert comment["body"] == "Test comment"
        assert comment["author_id"] == 1


def test_create_comment_login_required(client):
    response = client.post("/1/comment", data={"body": "Test comment"})
    assert response.headers["Location"] == "/auth/login"


def test_create_comment_empty_body(client, auth):
    auth.login()
    response = client.post("/1/comment", data={"body": ""}, follow_redirects=True)
    assert b"Comment body is required" in response.data


def test_create_comment_post_not_found(client, auth):
    auth.login()
    response = client.post("/999/comment", data={"body": "Test comment"})
    assert response.status_code == 404


def test_delete_comment_by_post_author(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO comment (post_id, author_id, body) VALUES (1, 2, 'Test comment')")
        db.commit()

    auth.login()
    response = client.post("/1/delete_comment")
    assert response.headers["Location"] == "/1"

    with app.app_context():
        db = get_db()
        comment = db.execute("SELECT * FROM comment WHERE id = 1").fetchone()
        assert comment is None


def test_delete_comment_not_by_post_author(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE post SET author_id = 2 WHERE id = 1")
        db.execute("INSERT INTO comment (post_id, author_id, body) VALUES (1, 1, 'Test comment')")
        db.commit()

    auth.login()
    response = client.post("/1/delete_comment")
    assert response.status_code == 403


def test_delete_comment_login_required(client):
    response = client.post("/1/delete_comment")
    assert response.headers["Location"] == "/auth/login"


def test_delete_comment_not_found(client, auth):
    auth.login()
    response = client.post("/999/delete_comment")
    assert response.status_code == 404


def test_like_post(client, auth, app):
    auth.login()
    response = client.post("/post/1/like", follow_redirects=True)
    assert b"Liked successfully" in response.data

    with app.app_context():
        db = get_db()
        count = db.execute("SELECT COUNT(id) FROM likes WHERE object_type = 'post' AND object_id = 1").fetchone()[0]
        assert count == 1


def test_unlike_post(client, auth, app):
    auth.login()
    client.post("/post/1/like")

    response = client.post("/post/1/like", follow_redirects=True)
    assert b"Like removed" in response.data

    with app.app_context():
        db = get_db()
        count = db.execute("SELECT COUNT(id) FROM likes WHERE object_type = 'post' AND object_id = 1").fetchone()[0]
        assert count == 0


def test_like_post_login_required(client):
    response = client.post("/post/1/like")
    assert response.headers["Location"] == "/auth/login"


def test_like_post_not_found(client, auth):
    auth.login()
    response = client.post("/post/999/like")
    assert response.status_code == 404


def test_like_comment(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO comment (post_id, author_id, body) VALUES (1, 1, 'Test comment')")
        db.commit()

    auth.login()
    response = client.post("/comment/1/like", follow_redirects=True)
    assert b"Liked successfully" in response.data

    with app.app_context():
        db = get_db()
        count = db.execute("SELECT COUNT(id) FROM likes WHERE object_type = 'comment' AND object_id = 1").fetchone()[0]
        assert count == 1


def test_like_comment_not_found(client, auth):
    auth.login()
    response = client.post("/comment/999/like")
    assert response.status_code == 404


def test_like_invalid_object_type(client, auth):
    auth.login()
    response = client.post("/invalid/1/like")
    assert response.status_code == 400


def test_like_count_display(client, app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO likes (user_id, object_type, object_id) VALUES (1, 'post', 1)")
        db.execute("INSERT INTO likes (user_id, object_type, object_id) VALUES (2, 'post', 1)")
        db.commit()

    response = client.get("/")
    assert b"2 like(s)" in response.data


def test_user_liked_status(client, auth, app):
    auth.login()
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO likes (user_id, object_type, object_id) VALUES (1, 'post', 1)")
        db.commit()

    response = client.get("/")
    assert "★".encode() in response.data


def test_comments_display(client, app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO comment (post_id, author_id, body) VALUES (1, 1, 'First comment')")
        db.execute("INSERT INTO comment (post_id, author_id, body) VALUES (1, 2, 'Second comment')")
        db.commit()

    response = client.get("/1")
    assert b"First comment" in response.data
    assert b"Second comment" in response.data
    assert b"Comments (2)" in response.data


def test_comment_like_count_display(client, app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO comment (post_id, author_id, body) VALUES (1, 1, 'Test comment')")
        db.execute("INSERT INTO likes (user_id, object_type, object_id) VALUES (1, 'comment', 1)")
        db.execute("INSERT INTO likes (user_id, object_type, object_id) VALUES (2, 'comment', 1)")
        db.commit()

    response = client.get("/1")
    assert b"2" in response.data
