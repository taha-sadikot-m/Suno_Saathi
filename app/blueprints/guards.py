from functools import wraps

from flask import redirect, request, session, url_for

ADMIN_SESSION_KEY = "admin_authenticated"


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get(ADMIN_SESSION_KEY):
            return redirect(url_for("admin.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped
