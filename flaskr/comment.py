from flask import Blueprint
from flask import flash
from flask import g
from flask import redirect
from flask import request
from flask import url_for
from werkzeug.exceptions import abort

from .auth import login_required
from .db import get_db

bp = Blueprint("comment", __name__, url_prefix="/comment")


def get_comment(id, check_post_author=True):
    comment = (
        get_db()
        .execute(
            "SELECT c.id, c.post_id, c.author_id, c.created, c.body, p.author_id AS post_author_id"
            " FROM comment c JOIN post p ON c.post_id = p.id"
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


@bp.route("/<int:post_id>/create", methods=("POST",))
@login_required
def create(post_id):
    body = request.form["body"].strip()
    error = None

    if not body:
        error = "Comment content is required."

    if error is not None:
        flash(error)
    else:
        db = get_db()
        db.execute(
            "INSERT INTO comment (post_id, author_id, body) VALUES (?, ?, ?)",
            (post_id, g.user["id"], body),
        )
        db.commit()
        flash("Comment published successfully!")

    return redirect(url_for("blog.detail", id=post_id))


@bp.route("/<int:id>/delete", methods=("POST",))
@login_required
def delete(id):
    comment = get_comment(id)
    post_id = comment["post_id"]
    db = get_db()
    db.execute("DELETE FROM comment WHERE id = ?", (id,))
    db.commit()
    flash("Comment deleted successfully!")
    return redirect(url_for("blog.detail", id=post_id))
