from app.blueprints.admin import bp as admin_bp
from app.blueprints.auth import bp as auth_bp
from app.blueprints.calls import bp as calls_bp
from app.blueprints.pages import bp as pages_bp
from app.blueprints.profile import bp as profile_bp
from app.blueprints.transcripts import bp as transcripts_bp

ALL_BLUEPRINTS = (pages_bp, auth_bp, profile_bp, calls_bp, transcripts_bp, admin_bp)
