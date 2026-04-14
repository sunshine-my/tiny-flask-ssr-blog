from flask import Blueprint
from flask import flash
from flask import g
from flask import redirect
from flask import request
from flask import url_for
from werkzeug.exceptions import abort

from .auth import login_required
from .db import get_db

bp = Blueprint("like", __name__, url_prefix="/like")


def validate_target(target_type, target_id):
    db = get_db()
    if target_type == "post":
        target = db.execute("SELECT id FROM post WHERE id = ?", (target_id,)).fetchone()
    elif target_type == "comment":
        target = db.execute("SELECT id FROM comment WHERE id = ?", (target_id,)).fetchone()
    else:
        abort(400, "Invalid target type.")

    if target is None:
        abort(404, f"{target_type.capitalize()} id {target_id} doesn't exist.")


@bp.route("/toggle", methods=("POST",))
@login_required
def toggle():
    target_type = request.form["target_type"]
    target_id = request.form["target_id"]
    redirect_url = request.form.get("redirect_url", url_for("blog.index"))

    validate_target(target_type, target_id)

    db = get_db()
    existing_like = db.execute(
        "SELECT id FROM `like` WHERE user_id = ? AND target_type = ? AND target_id = ?",
        (g.user["id"], target_type, target_id),
    ).fetchone()

    if existing_like:
        db.execute(
            "DELETE FROM `like` WHERE id = ?",
            (existing_like["id"],),
        )
        flash("Like removed successfully!")
    else:
        db.execute(
            "INSERT INTO `like` (user_id, target_type, target_id) VALUES (?, ?, ?)",
            (g.user["id"], target_type, target_id),
        )
        flash("Liked successfully!")

    db.commit()
    return redirect(redirect_url)


def get_like_count(target_type, target_id):
    db = get_db()
    result = db.execute(
        "SELECT COUNT(*) as count FROM `like` WHERE target_type = ? AND target_id = ?",
        (target_type, target_id),
    ).fetchone()
    return result["count"]


def has_liked(user_id, target_type, target_id):
    if user_id is None:
        return False
    db = get_db()
    result = db.execute(
        "SELECT id FROM `like` WHERE user_id = ? AND target_type = ? AND target_id = ?",
        (user_id, target_type, target_id),
    ).fetchone()
    return result is not None
