from flask import Blueprint
from flask import flash
from flask import g
from flask import redirect
from flask import render_template
from flask import request
from flask import url_for
from werkzeug.exceptions import abort

from .auth import login_required
from .db import get_db

bp = Blueprint("blog", __name__)


def get_post(id, check_author=True):
    """Get a post and its author by id.

    Checks that the id exists and optionally that the current user is
    the author.

    :param id: id of post to get
    :param check_author: require the current user to be the author
    :return: the post with author information
    :raise 404: if a post with the given id doesn't exist
    :raise 403: if the current user isn't the author
    """
    post = (
        get_db()
        .execute(
            "SELECT p.id, title, body, created, author_id, username"
            " FROM post p JOIN user u ON p.author_id = u.id"
            " WHERE p.id = ?",
            (id,),
        )
        .fetchone()
    )

    if post is None:
        abort(404, f"Post id {id} doesn't exist.")

    if check_author and post["author_id"] != g.user["id"]:
        abort(403)

    return post


def get_comments(post_id):
    """Get all comments for a post, ordered by created DESC."""
    db = get_db()
    comments = db.execute(
        "SELECT c.id, c.body, c.created, c.author_id, c.post_id, u.username,"
        " (SELECT COUNT(*) FROM like_record WHERE target_id = c.id AND target_type = 'comment') AS like_count"
        " FROM comment c JOIN user u ON c.author_id = u.id"
        " WHERE c.post_id = ?"
        " ORDER BY c.created DESC",
        (post_id,),
    ).fetchall()
    return comments


def get_comment(id):
    """Get a comment by id."""
    comment = (
        get_db()
        .execute(
            "SELECT c.id, c.body, c.created, c.author_id, c.post_id, u.username"
            " FROM comment c JOIN user u ON c.author_id = u.id"
            " WHERE c.id = ?",
            (id,),
        )
        .fetchone()
    )
    return comment


def get_post_like_count(post_id):
    """Get like count for a post."""
    db = get_db()
    result = db.execute(
        "SELECT COUNT(*) FROM like_record WHERE target_id = ? AND target_type = 'post'",
        (post_id,),
    ).fetchone()
    return result[0] if result else 0


def has_user_liked(user_id, target_id, target_type):
    """Check if user has liked a target."""
    db = get_db()
    result = db.execute(
        "SELECT id FROM like_record WHERE user_id = ? AND target_id = ? AND target_type = ?",
        (user_id, target_id, target_type),
    ).fetchone()
    return result is not None


@bp.route("/")
def index():
    """Show all the posts, most recent first."""
    db = get_db()
    posts = db.execute(
        "SELECT p.id, title, body, created, author_id, username,"
        " (SELECT COUNT(*) FROM like_record WHERE target_id = p.id AND target_type = 'post') AS like_count"
        " FROM post p JOIN user u ON p.author_id = u.id"
        " ORDER BY created DESC"
    ).fetchall()
    return render_template("blog/index.html", posts=posts)


@bp.route("/<int:id>")
def detail(id):
    """Show a post detail with comments."""
    post = (
        get_db()
        .execute(
            "SELECT p.id, title, body, created, author_id, username"
            " FROM post p JOIN user u ON p.author_id = u.id"
            " WHERE p.id = ?",
            (id,),
        )
        .fetchone()
    )

    if post is None:
        abort(404, f"Post id {id} doesn't exist.")

    comments = get_comments(id)
    like_count = get_post_like_count(id)
    user_liked = False
    if g.user:
        user_liked = has_user_liked(g.user["id"], id, "post")

    return render_template(
        "blog/detail.html",
        post=post,
        comments=comments,
        like_count=like_count,
        user_liked=user_liked,
        has_user_liked=has_user_liked,
    )


@bp.route("/create", methods=("GET", "POST"))
@login_required
def create():
    """Create a new post for the current user."""
    if request.method == "POST":
        title = request.form["title"]
        body = request.form["body"]
        error = None

        if not title:
            error = "Title is required."

        if error is not None:
            flash(error)
        else:
            db = get_db()
            db.execute(
                "INSERT INTO post (title, body, author_id) VALUES (?, ?, ?)",
                (title, body, g.user["id"]),
            )
            db.commit()
            return redirect(url_for("blog.index"))

    return render_template("blog/create.html")


@bp.route("/<int:id>/update", methods=("GET", "POST"))
@login_required
def update(id):
    """Update a post if the current user is the author."""
    post = get_post(id)

    if request.method == "POST":
        title = request.form["title"]
        body = request.form["body"]
        error = None

        if not title:
            error = "Title is required."

        if error is not None:
            flash(error)
        else:
            db = get_db()
            db.execute(
                "UPDATE post SET title = ?, body = ? WHERE id = ?", (title, body, id)
            )
            db.commit()
            return redirect(url_for("blog.index"))

    return render_template("blog/update.html", post=post)


@bp.route("/<int:id>/delete", methods=("POST",))
@login_required
def delete(id):
    """Delete a post.

    Ensures that the post exists and that the logged in user is the
    author of the post.
    """
    get_post(id)
    db = get_db()
    db.execute("DELETE FROM post WHERE id = ?", (id,))
    db.commit()
    return redirect(url_for("blog.index"))


@bp.route("/<int:post_id>/comment", methods=("POST",))
@login_required
def add_comment(post_id):
    """Add a comment to a post."""
    body = request.form["body"].strip()
    error = None

    if not body:
        error = "Comment body is required."

    if error is not None:
        flash(error)
    else:
        db = get_db()
        db.execute(
            "INSERT INTO comment (post_id, author_id, body) VALUES (?, ?, ?)",
            (post_id, g.user["id"], body),
        )
        db.commit()
        flash("Comment added successfully.")

    return redirect(url_for("blog.detail", id=post_id))


@bp.route("/<int:post_id>/comment/<int:comment_id>/delete", methods=("POST",))
@login_required
def delete_comment(post_id, comment_id):
    """Delete a comment.

    Only the post author can delete comments on their post.
    """
    post = get_post(post_id, check_author=False)
    comment = get_comment(comment_id)

    if comment is None or comment["post_id"] != post_id:
        abort(404, "Comment not found.")

    # Only post author can delete comments
    if post["author_id"] != g.user["id"]:
        abort(403)

    db = get_db()
    db.execute("DELETE FROM comment WHERE id = ?", (comment_id,))
    db.commit()
    flash("Comment deleted successfully.")
    return redirect(url_for("blog.detail", id=post_id))


@bp.route("/<int:post_id>/like", methods=("POST",))
@login_required
def like_post(post_id):
    """Like or unlike a post."""
    db = get_db()

    # Check if post exists
    post = (
        db.execute("SELECT id FROM post WHERE id = ?", (post_id,)).fetchone()
    )
    if post is None:
        abort(404, "Post not found.")

    # Check if already liked
    existing = db.execute(
        "SELECT id FROM like_record WHERE user_id = ? AND target_id = ? AND target_type = ?",
        (g.user["id"], post_id, "post"),
    ).fetchone()

    if existing:
        # Unlike
        db.execute(
            "DELETE FROM like_record WHERE id = ?", (existing["id"],)
        )
        db.commit()
        flash("Unliked post.")
    else:
        # Like
        db.execute(
            "INSERT INTO like_record (user_id, target_id, target_type) VALUES (?, ?, ?)",
            (g.user["id"], post_id, "post"),
        )
        db.commit()
        flash("Liked post.")

    return redirect(url_for("blog.detail", id=post_id))


@bp.route("/comment/<int:comment_id>/like", methods=("POST",))
@login_required
def like_comment(comment_id):
    """Like or unlike a comment."""
    db = get_db()

    # Check if comment exists
    comment = db.execute("SELECT id, post_id FROM comment WHERE id = ?", (comment_id,)).fetchone()
    if comment is None:
        abort(404, "Comment not found.")

    # Check if already liked
    existing = db.execute(
        "SELECT id FROM like_record WHERE user_id = ? AND target_id = ? AND target_type = ?",
        (g.user["id"], comment_id, "comment"),
    ).fetchone()

    if existing:
        # Unlike
        db.execute(
            "DELETE FROM like_record WHERE id = ?", (existing["id"],)
        )
        db.commit()
        flash("Unliked comment.")
    else:
        # Like
        db.execute(
            "INSERT INTO like_record (user_id, target_id, target_type) VALUES (?, ?, ?)",
            (g.user["id"], comment_id, "comment"),
        )
        db.commit()
        flash("Liked comment.")

    return redirect(url_for("blog.detail", id=comment["post_id"]))
