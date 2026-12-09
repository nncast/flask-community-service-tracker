import hashlib
import mimetypes
import os
import secrets
from flask import Flask, g, request, url_for
from flask_migrate import Migrate
from werkzeug.security import generate_password_hash
from icons import icon
from models import db, User, AcademicYear, Semester, YearLevel, Student, Event, EventAttendance, EventAttendanceHistory

# Python takes these from the Windows registry, where .js can be text/plain: with
# X-Content-Type-Options: nosniff (below) browsers then refuse to run the app's scripts.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")

# ----------------- 1. Create app -----------------
app = Flask(__name__)


def load_secret_key():
    """Use SECRET_KEY from the environment, otherwise a random key saved in the
    instance folder so sessions survive restarts without a hardcoded secret."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    os.makedirs(app.instance_path, exist_ok=True)
    key_file = os.path.join(app.instance_path, "secret_key")
    if not os.path.exists(key_file):
        with open(key_file, "w") as f:
            f.write(secrets.token_hex(32))
    with open(key_file) as f:
        return f.read().strip()


# ----------------- 2. Configure app -----------------
app.secret_key = load_secret_key()
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///dbcs.db')   # tests use their own
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'   # blocks cross-site form posts from reusing the session

# Security headers (what securityheaders.com grades). Scripts run only from this app; an inline
# one needs this request's nonce, so a script slipped into a page (a student's name) doesn't.
@app.before_request
def make_csp_nonce():
    g.csp_nonce = secrets.token_urlsafe(16)


@app.context_processor
def csp_nonce():
    return {"csp_nonce": g.get("csp_nonce", "")}


@app.after_request
def security_headers(response):
    headers = {
        "Content-Security-Policy": "; ".join([
            "default-src 'self'",
            f"script-src 'self' 'nonce-{g.get('csp_nonce', '')}'",
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data:",
            "font-src 'self' data:",
            "connect-src 'self'",
            "object-src 'none'",
            "base-uri 'self'",
            "form-action 'self'",
            "frame-ancestors 'self'",
        ]),
        "X-Frame-Options": "SAMEORIGIN",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    }
    if request.is_secure:
        headers["Strict-Transport-Security"] = "max-age=31536000"
    for name, value in headers.items():
        response.headers.setdefault(name, value)
    return response


# ----------------- 3. Initialize extensions -----------------
db.init_app(app)
migrate = Migrate(app, db)
app.jinja_env.globals["icon"] = icon


@app.template_global()
def script_url(path):
    """A script in static/, as the browser gets it: its obfuscated copy (node scripts/obfuscate.mjs)
    while that was made from the current source, else the source itself. ?v= is the file's
    modified time, so browsers don't keep an old copy."""
    use = path
    minified = path[:-3] + ".min.js"
    try:
        with open(os.path.join(app.static_folder, minified), encoding="utf-8") as f:
            header = f.readline()
        with open(os.path.join(app.static_folder, path), encoding="utf-8") as f:     # reads CRLF as LF, like the script
            digest = hashlib.sha1(f.read().encode("utf-8")).hexdigest()
        if f"sha1:{digest}" in header:
            use = minified
    except OSError:
        pass
    return url_for("static", filename=use, v=int(os.path.getmtime(os.path.join(app.static_folder, use))))

# ----------------- 4. Import routes after app creation -----------------
from routes import *

# ----------------- 5. Create tables and default admin -----------------
def seed_admin():
    """admin / admin123, only for an empty database: checking for the name "admin"
    recreated it at the next start whenever the first admin had been renamed."""
    if User.query.first() is None:
        db.session.add(User(username="admin", password=generate_password_hash("admin123"),
                            role="admin", status="active"))
        db.session.commit()


with app.app_context():
    db.create_all()
    seed_admin()

# ----------------- 6. Run app -----------------
if __name__ == "__main__":
    app.run(debug=True)
