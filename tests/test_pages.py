"""Every page opens for a signed-in admin, and the default admin isn't recreated.
Run: uv run --with pytest pytest tests (uses its own in-memory database)."""
import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ.setdefault("SECRET_KEY", "test")

import pytest  # noqa: E402

from app import app, db, seed_admin  # noqa: E402
from models import User  # noqa: E402

PAGES = ["/dashboard", "/users", "/academic_years", "/year_levels", "/students", "/events",
         "/attendance_dashboard", "/attendance_history", "/export_attendance"]


@pytest.fixture
def admin():
    client = app.test_client()
    assert client.post("/", data={"username": "admin", "password": "admin123"}).status_code == 302
    return client


@pytest.mark.parametrize("path", PAGES)
def test_every_page_opens(admin, path):
    assert admin.get(path).status_code == 200


def test_signed_out_goes_to_sign_in():
    assert app.test_client().get("/students").headers["Location"].endswith("/")


def test_a_renamed_admin_is_not_replaced_by_admin123():
    with app.app_context():
        user = User.query.filter_by(username="admin").one()
        user.username = "cit-admin"
        db.session.commit()
        try:
            seed_admin()
            assert User.query.filter_by(username="admin").first() is None
        finally:
            user.username = "admin"
            db.session.commit()
