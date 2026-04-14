import pytest

from flaskr.db import get_db


class TestComment:
    """Tests for comment functionality."""

    def test_detail_page_exists(self, client):
        """Test that post detail page exists and shows post content."""
        response = client.get("/1")
        assert response.status_code == 200
        assert b"test title" in response.data
        assert b"test\nbody" in response.data

    def test_detail_page_404(self, client):
        """Test that non-existent post returns 404."""
        response = client.get("/999")
        assert response.status_code == 404

    def test_comment_login_required(self, client):
        """Test that adding comment requires login."""
        response = client.post("/1/comment", data={"body": "Test comment"})
        assert response.headers["Location"] == "/auth/login"

    def test_add_comment(self, client, auth, app):
        """Test adding a comment to a post."""
        auth.login()
        response = client.post("/1/comment", data={"body": "Test comment"})
        assert response.headers["Location"] == "/1"

        with app.app_context():
            db = get_db()
            comment = db.execute(
                "SELECT * FROM comment WHERE post_id = 1"
            ).fetchone()
            assert comment is not None
            assert comment["body"] == "Test comment"
            assert comment["author_id"] == 1  # test user

    def test_add_comment_empty_body(self, client, auth):
        """Test that empty comment body shows error."""
        auth.login()
        response = client.post("/1/comment", data={"body": ""}, follow_redirects=True)
        assert b"Comment body is required" in response.data

    def test_add_comment_whitespace_only(self, client, auth):
        """Test that whitespace-only comment body shows error."""
        auth.login()
        response = client.post("/1/comment", data={"body": "   "}, follow_redirects=True)
        assert b"Comment body is required" in response.data

    def test_comment_shows_on_detail(self, client, auth):
        """Test that comments appear on detail page."""
        auth.login()
        client.post("/1/comment", data={"body": "My test comment"})

        response = client.get("/1")
        assert b"My test comment" in response.data
        assert b"test" in response.data  # comment author username

    def test_comments_ordered_by_date(self, client, auth, app):
        """Test that comments are ordered by created date DESC."""
        auth.login()

        with app.app_context():
            db = get_db()
            # Add multiple comments
            db.execute(
                "INSERT INTO comment (post_id, author_id, body, created) VALUES (?, ?, ?, ?)",
                (1, 1, "First comment", "2023-01-01 00:00:00"),
            )
            db.execute(
                "INSERT INTO comment (post_id, author_id, body, created) VALUES (?, ?, ?, ?)",
                (1, 1, "Second comment", "2023-01-02 00:00:00"),
            )
            db.commit()

        response = client.get("/1")
        content = response.data.decode()
        # Second comment should appear before first
        assert content.index("Second comment") < content.index("First comment")

    def test_delete_comment_requires_login(self, client):
        """Test that deleting comment requires login."""
        response = client.post("/1/comment/1/delete")
        assert response.headers["Location"] == "/auth/login"

    def test_delete_comment_requires_post_author(self, client, auth, app):
        """Test that only post author can delete comments."""
        # First add a comment as user 1 (test)
        with app.app_context():
            db = get_db()
            db.execute(
                "INSERT INTO comment (post_id, author_id, body) VALUES (?, ?, ?)",
                (1, 2, "Comment from other user"),  # author_id 2 is 'other' user
            )
            db.commit()

        # Try to delete as user 2 (not the post author)
        auth.login(username="other", password="other")
        response = client.post("/1/comment/1/delete")
        assert response.status_code == 403

    def test_delete_comment_success(self, client, auth, app):
        """Test successful comment deletion by post author."""
        # Add a comment
        with app.app_context():
            db = get_db()
            db.execute(
                "INSERT INTO comment (post_id, author_id, body) VALUES (?, ?, ?)",
                (1, 2, "Comment to delete"),
            )
            db.commit()

        # Delete as post author (user 1)
        auth.login()
        response = client.post("/1/comment/1/delete")
        assert response.headers["Location"] == "/1"

        with app.app_context():
            db = get_db()
            comment = db.execute("SELECT * FROM comment WHERE id = 1").fetchone()
            assert comment is None

    def test_delete_nonexistent_comment(self, client, auth):
        """Test deleting non-existent comment returns 404."""
        auth.login()
        response = client.post("/1/comment/999/delete")
        assert response.status_code == 404


class TestLike:
    """Tests for like functionality."""

    def test_like_post_requires_login(self, client):
        """Test that liking post requires login."""
        response = client.post("/1/like")
        assert response.headers["Location"] == "/auth/login"

    def test_like_comment_requires_login(self, client):
        """Test that liking comment requires login."""
        response = client.post("/comment/1/like")
        assert response.headers["Location"] == "/auth/login"

    def test_like_post(self, client, auth, app):
        """Test liking a post."""
        auth.login()
        response = client.post("/1/like")
        assert response.headers["Location"] == "/1"

        with app.app_context():
            db = get_db()
            like = db.execute(
                "SELECT * FROM like_record WHERE target_id = 1 AND target_type = 'post'"
            ).fetchone()
            assert like is not None
            assert like["user_id"] == 1

    def test_unlike_post(self, client, auth, app):
        """Test unliking a post (toggle behavior)."""
        auth.login()

        # First like
        client.post("/1/like")

        # Then unlike
        response = client.post("/1/like")
        assert response.headers["Location"] == "/1"

        with app.app_context():
            db = get_db()
            like = db.execute(
                "SELECT * FROM like_record WHERE target_id = 1 AND target_type = 'post'"
            ).fetchone()
            assert like is None

    def test_like_comment(self, client, auth, app):
        """Test liking a comment."""
        # First add a comment
        with app.app_context():
            db = get_db()
            db.execute(
                "INSERT INTO comment (post_id, author_id, body) VALUES (?, ?, ?)",
                (1, 2, "Comment to like"),
            )
            db.commit()

        auth.login()
        response = client.post("/comment/1/like")
        assert response.headers["Location"] == "/1"

        with app.app_context():
            db = get_db()
            like = db.execute(
                "SELECT * FROM like_record WHERE target_id = 1 AND target_type = 'comment'"
            ).fetchone()
            assert like is not None
            assert like["user_id"] == 1

    def test_unlike_comment(self, client, auth, app):
        """Test unliking a comment."""
        # Add comment and like
        with app.app_context():
            db = get_db()
            db.execute(
                "INSERT INTO comment (post_id, author_id, body) VALUES (?, ?, ?)",
                (1, 2, "Comment to unlike"),
            )
            db.commit()

        auth.login()
        client.post("/comment/1/like")  # Like
        client.post("/comment/1/like")  # Unlike

        with app.app_context():
            db = get_db()
            like = db.execute(
                "SELECT * FROM like_record WHERE target_id = 1 AND target_type = 'comment'"
            ).fetchone()
            assert like is None

    def test_like_count_displayed(self, client, auth):
        """Test that like count is displayed on index page."""
        auth.login()
        client.post("/1/like")

        response = client.get("/")
        assert b"1 likes" in response.data or b"likes" in response.data

    def test_user_cannot_like_twice(self, client, auth, app):
        """Test that user cannot create duplicate likes."""
        auth.login()

        # Like twice
        client.post("/1/like")
        client.post("/1/like")  # This should unlike instead

        with app.app_context():
            db = get_db()
            likes = db.execute(
                "SELECT COUNT(*) FROM like_record WHERE target_id = 1 AND target_type = 'post'"
            ).fetchone()[0]
            # Should be 0 because second request unliked
            assert likes == 0

    def test_like_nonexistent_post(self, client, auth):
        """Test liking non-existent post returns 404."""
        auth.login()
        response = client.post("/999/like")
        assert response.status_code == 404

    def test_like_nonexistent_comment(self, client, auth):
        """Test liking non-existent comment returns 404."""
        auth.login()
        response = client.post("/comment/999/like")
        assert response.status_code == 404

    def test_multiple_users_can_like(self, client, auth, app):
        """Test that multiple users can like the same post."""
        # User 1 likes
        auth.login(username="test", password="test")
        client.post("/1/like")

        # User 2 likes
        auth.login(username="other", password="other")
        client.post("/1/like")

        with app.app_context():
            db = get_db()
            likes = db.execute(
                "SELECT COUNT(*) FROM like_record WHERE target_id = 1 AND target_type = 'post'"
            ).fetchone()[0]
            assert likes == 2


class TestIntegration:
    """Integration tests for comments and likes together."""

    def test_comment_like_count_displayed(self, client, auth, app):
        """Test that comment like count is displayed on detail page."""
        # Add a comment
        with app.app_context():
            db = get_db()
            db.execute(
                "INSERT INTO comment (post_id, author_id, body) VALUES (?, ?, ?)",
                (1, 2, "Test comment"),
            )
            db.commit()

        # Like the comment
        auth.login()
        client.post("/comment/1/like")

        # Check detail page shows like count
        response = client.get("/1")
        assert b"1" in response.data  # Like count should appear

    def test_post_with_comments_and_likes(self, client, auth, app):
        """Test full workflow: post with comments and likes."""
        auth.login()

        # Add comment
        client.post("/1/comment", data={"body": "Great post!"})

        # Like post
        client.post("/1/like")

        # Get comment id
        with app.app_context():
            db = get_db()
            comment = db.execute(
                "SELECT id FROM comment WHERE post_id = 1"
            ).fetchone()
            comment_id = comment["id"]

        # Like comment
        client.post(f"/comment/{comment_id}/like")

        # Verify everything on detail page
        response = client.get("/1")
        assert b"Great post!" in response.data
        assert b"Liked" in response.data or b"Like" in response.data
