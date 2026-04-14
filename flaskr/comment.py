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

bp = Blueprint("comment", __name__)


def get_comment(id, check_post_author=False):
    comment = (
        get_db()
        .execute(
            "SELECT c.id, c.body, c.created, c.author_id, c.post_id, p.author_id as post_author_id"
            " FROM comment c"
            " JOIN post p ON c.post_id = p.id"
            " WHERE c.id = ?",
            (id,),
        )
        .fetchone()
    )

    if comment is None:
        abort(404, f"Comment id {id} doesn't exist.")

    if check_post_author and comment["post_author_id"] != g.user["id"]:
        abort(403)

    return comment


def get_like_counts(posts_or_comments, object_type):
    db = get_db()
    ids = [item["id"] for item in posts_or_comments]
    if not ids:
        return {}

    placeholders = ",".join("?" * len(ids))
    likes = db.execute(
        f"SELECT object_id, COUNT(*) as count FROM likes WHERE object_type = ? AND object_id IN ({placeholders}) GROUP BY object_id",
        [object_type] + ids,
    ).fetchall()

    return {like["object_id"]: like["count"] for like in likes}


def get_user_likes(posts_or_comments, object_type, user_id):
    if user_id is None:
        return set()

    db = get_db()
    ids = [item["id"] for item in posts_or_comments]
    if not ids:
        return set()

    placeholders = ",".join("?" * len(ids))
    likes = db.execute(
        f"SELECT object_id FROM likes WHERE object_type = ? AND object_id IN ({placeholders}) AND user_id = ?",
        [object_type] + ids + [user_id],
    ).fetchall()

    return {like["object_id"] for like in likes}


@bp.route("/<int:post_id>/comment", methods=("POST",))
@login_required
def create_comment(post_id):
    body = request.form.get("body", "").strip()
    error = None

    if not body:
        error = "Comment body is required."

    if error is not None:
        flash(error)
    else:
        db = get_db()
        post = db.execute("SELECT id FROM post WHERE id = ?", (post_id,)).fetchone()
        if post is None:
            abort(404, f"Post id {post_id} doesn't exist.")

        db.execute(
            "INSERT INTO comment (post_id, author_id, body) VALUES (?, ?, ?)",
            (post_id, g.user["id"], body),
        )
        db.commit()
        flash("Comment created successfully.")

    return redirect(url_for("blog.post_detail", id=post_id))


@bp.route("/<int:id>/delete_comment", methods=("POST",))
@login_required
def delete_comment(id):
    comment = get_comment(id, check_post_author=True)
    post_id = comment["post_id"]
    db = get_db()
    db.execute("DELETE FROM comment WHERE id = ?", (id,))
    db.commit()
    flash("Comment deleted successfully.")
    return redirect(url_for("blog.post_detail", id=post_id))


@bp.route("/<string:object_type>/<int:object_id>/like", methods=("POST",))
@login_required
def toggle_like(object_type, object_id):
    if object_type not in ("post", "comment"):
        abort(400, "Invalid object type.")

    db = get_db()

    if object_type == "post":
        obj = db.execute("SELECT id FROM post WHERE id = ?", (object_id,)).fetchone()
    else:
        obj = db.execute("SELECT id FROM comment WHERE id = ?", (object_id,)).fetchone()

    if obj is None:
        abort(404, f"{object_type.capitalize()} id {object_id} doesn't exist.")

    existing_like = db.execute(
        "SELECT id FROM likes WHERE user_id = ? AND object_type = ? AND object_id = ?",
        (g.user["id"], object_type, object_id),
    ).fetchone()

    if existing_like:
        db.execute(
            "DELETE FROM likes WHERE id = ?",
            (existing_like["id"],),
        )
        db.commit()
        flash("Like removed.")
    else:
        db.execute(
            "INSERT INTO likes (user_id, object_type, object_id) VALUES (?, ?, ?)",
            (g.user["id"], object_type, object_id),
        )
        db.commit()
        flash("Liked successfully.")

    if object_type == "post":
        return redirect(url_for("blog.post_detail", id=object_id))
    else:
        comment = db.execute("SELECT post_id FROM comment WHERE id = ?", (object_id,)).fetchone()
        return redirect(url_for("blog.post_detail", id=comment["post_id"]))
