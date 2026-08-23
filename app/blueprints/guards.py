from functools import wraps

from flask import flash, redirect, request, session, url_for
from flask_login import current_user, login_required

ADMIN_SESSION_KEY = "admin_authenticated"


def verified_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_verified:
            flash("Verify your email to continue.", "info")
            return redirect(url_for("auth.verify_email"))
        return view(*args, **kwargs)

    return wrapped


def onboarding_required(view):
    @wraps(view)
    @verified_required
    def wrapped(*args, **kwargs):
        if not current_user.onboarding_completed:
            flash("Complete your call profile to continue.", "info")
            return redirect(
                url_for("profile.onboarding", next=request.full_path.rstrip("?"))
            )
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get(ADMIN_SESSION_KEY):
            return redirect(url_for("admin.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped
