
import hmac
import json
import os
from pathlib import Path
import secrets
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from pydantic import ValidationError
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import check_password_hash

from schemas.artwork_schema import ArtworkDescriptionRequest
from services.ai_service import (
    AIConfigurationError,
    ArtworkDescriptionError,
    generate_artwork_description,
)

project_root = Path(__file__).resolve().parents[1]
load_dotenv(dotenv_path=project_root / ".env")

app = Flask(__name__, static_folder=None)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///portfolio.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

ARTIST_PASSWORD_HASH = os.getenv("ARTIST_PASSWORD_HASH", "").strip()

db = SQLAlchemy(app)


# Artwork database table
class Artwork(db.Model):
    __tablename__ = "artworks"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    image = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(80), nullable=False)
    medium = db.Column(db.String(120), nullable=False)
    year = db.Column(db.String(4), nullable=True)
    dimensions = db.Column(db.Text, nullable=False, default="")
    notes = db.Column(db.Text, nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "image": self.image,
            "category": self.category,
            "medium": self.medium,
            "year": self.year,
            "dimensions": self.dimensions,
            "notes": self.notes,
            "description": self.description,
        }


# Load starter artwork into the database
def init_seed_data():
    if db.session.query(Artwork.id).first() is not None:
        return

    seed_file = Path(__file__).with_name("mock_data.json")

    with seed_file.open(encoding="utf-8") as file:
        seed_data = json.load(file)

    for artwork in seed_data["artworks"]:
        db.session.add(
            Artwork(
                id=artwork["id"],
                title=artwork["title"],
                image=artwork["image"],
                category=artwork["category"],
                medium=artwork["medium"],
                year=artwork["year"],
                dimensions=artwork.get("dimensions", ""),
                notes=artwork["notes"],
                description=artwork["description"]
            )
        )

    db.session.commit()


def migrate_artwork_dimensions():
    columns = {
        column["name"] for column in inspect(db.engine).get_columns("artworks")
    }

    if "dimensions" not in columns:
        with db.engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE artworks "
                    "ADD COLUMN dimensions TEXT NOT NULL DEFAULT ''"
                )
            )


def authentication_is_configured():
    secret_key = app.config.get("SECRET_KEY")
    return (
        isinstance(secret_key, str)
        and len(secret_key) >= 32
        and bool(ARTIST_PASSWORD_HASH)
    )


def get_csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def csrf_token_is_valid():
    expected_token = session.get("csrf_token")
    supplied_token = (
        request.headers.get("X-CSRF-Token")
        or request.form.get("csrf_token", "")
    )
    return (
        isinstance(expected_token, str)
        and bool(supplied_token)
        and hmac.compare_digest(expected_token, supplied_token)
    )


def artist_api_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if (
            not authentication_is_configured()
            or not session.get("artist_authenticated")
        ):
            return jsonify({"error": "Artist authentication is required"}), 401

        if not csrf_token_is_valid():
            return jsonify({"error": "A valid CSRF token is required"}), 403

        return view(*args, **kwargs)

    return wrapped_view


def render_login(error=None, status=200):
    token = get_csrf_token() if authentication_is_configured() else ""
    return render_template("login.html", csrf_token=token, error=error), status


# Frontend website routes
@app.route("/")
def index():
    return send_from_directory("../frontend", "index.html"), 200


@app.route("/index.html")
def gallery_page():
    return send_from_directory("../frontend", "index.html"), 200


@app.route("/artist.html")
def artist_page():
    if not authentication_is_configured() or not session.get("artist_authenticated"):
        return redirect(url_for("login"))

    return render_template("artist.html", csrf_token=get_csrf_token()), 200


@app.route("/login", methods=["GET", "POST"])
def login():
    if not authentication_is_configured():
        return render_login(
            "Artist login is unavailable because authentication is not configured.",
            503,
        )

    if request.method == "GET":
        return render_login()

    if not csrf_token_is_valid():
        return render_login(
            "Your login request could not be verified. Please try again.",
            400,
        )

    password = request.form.get("password", "")
    try:
        password_matches = check_password_hash(ARTIST_PASSWORD_HASH, password)
    except (TypeError, ValueError):
        return render_login(
            "Artist login is unavailable because authentication is not configured.",
            503,
        )

    if not password_matches:
        return render_login("Incorrect password.", 401)

    session.clear()
    session["artist_authenticated"] = True
    get_csrf_token()
    return redirect(url_for("artist_page"))


@app.route("/logout", methods=["POST"])
def logout():
    if not session.get("artist_authenticated"):
        return redirect(url_for("login"))

    if not csrf_token_is_valid():
        return "A valid CSRF token is required.", 403

    session.clear()
    return redirect(url_for("index"))


@app.route("/style.css")
def styles():
    return send_from_directory("../frontend", "style.css"), 200


@app.route("/app.js")
def javascript():
    return send_from_directory("../frontend", "app.js"), 200


@app.route("/images/<path:filename>")
def images(filename):
    return send_from_directory("../frontend/images", filename), 200


# POST - Generate an artwork description without saving artwork
@app.route("/api/artworks/generate-description", methods=["POST"])
@artist_api_required
def generate_description():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    try:
        artwork_request = ArtworkDescriptionRequest.model_validate(data)
    except ValidationError:
        return jsonify({"error": "Invalid artwork description information"}), 400

    try:
        description = generate_artwork_description(artwork_request)
    except AIConfigurationError:
        return jsonify({"error": "AI description generation is not configured"}), 503
    except ArtworkDescriptionError:
        return jsonify({"error": "Could not generate an artwork description"}), 502

    return jsonify(description.model_dump()), 200


# GET - Retrieve all artwork
@app.route("/api/artworks", methods=["GET"])
def get_artworks():
    artworks = db.session.query(Artwork).order_by(Artwork.id).all()
    return jsonify([artwork.to_dict() for artwork in artworks]), 200


# POST - Add new artwork
@app.route("/api/artworks", methods=["POST"])
@artist_api_required
def create_artwork():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    title = data.get("title")
    medium = data.get("medium")
    category = data.get("category")
    image = data.get("image")

    if not isinstance(title, str) or not title.strip():
        return jsonify({"error": "Title is required"}), 400

    if not isinstance(medium, str) or not medium.strip():
        return jsonify({"error": "Medium is required"}), 400

    if not isinstance(category, str) or not category.strip():
        return jsonify({"error": "Category is required"}), 400

    if not isinstance(image, str) or not image.strip():
        return jsonify({"error": "Image is required"}), 400

    year = data.get("year", "")
    dimensions = data.get("dimensions", "")
    notes = data.get("notes", "")
    description = data.get("description", "")

    if (
        not isinstance(year, str)
        or not isinstance(dimensions, str)
        or not isinstance(notes, str)
        or not isinstance(description, str)
    ):
        return jsonify({"error": "Invalid artwork information"}), 400

    if year.strip():
        if not year.isdigit() or len(year) != 4 or int(year) < 1900 or int(year) > 2026:
            return jsonify({"error": "Invalid year"}), 400

    artwork = Artwork(
        title=title.strip(),
        medium=medium.strip(),
        category=category.strip(),
        image=image.strip(),
        year=year.strip(),
        dimensions=dimensions.strip(),
        notes=notes.strip(),
        description=description.strip()
    )

    db.session.add(artwork)

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Could not save artwork"}), 500

    return jsonify(artwork.to_dict()), 201


# PUT - Update existing artwork
@app.route("/api/artworks/<int:artwork_id>", methods=["PUT"])
@artist_api_required
def update_artwork(artwork_id):
    artwork = db.session.get(Artwork, artwork_id)

    if artwork is None:
        return jsonify({"error": "Artwork not found"}), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    for field in ["title", "medium", "category", "image"]:
        value = data.get(field)

        if not isinstance(value, str) or not value.strip():
            return jsonify({"error": field + " is required"}), 400

    year = data.get("year", "")
    dimensions = data.get("dimensions", artwork.dimensions or "")
    notes = data.get("notes", "")
    description = data.get("description", "")

    if (
        not isinstance(year, str)
        or not isinstance(dimensions, str)
        or not isinstance(notes, str)
        or not isinstance(description, str)
    ):
        return jsonify({"error": "Invalid artwork information"}), 400

    if year.strip():
        if not year.isdigit() or len(year) != 4 or int(year) < 1900 or int(year) > 2026:
            return jsonify({"error": "Invalid year"}), 400

    artwork.title = data["title"].strip()
    artwork.medium = data["medium"].strip()
    artwork.category = data["category"].strip()
    artwork.image = data["image"].strip()
    artwork.year = year.strip()
    artwork.dimensions = dimensions.strip()
    artwork.notes = notes.strip()
    artwork.description = description.strip()

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Could not update artwork"}), 500

    return jsonify(artwork.to_dict()), 200


# DELETE - Remove artwork
@app.route("/api/artworks/<int:artwork_id>", methods=["DELETE"])
@artist_api_required
def delete_artwork(artwork_id):
    artwork = db.session.get(Artwork, artwork_id)

    if artwork is None:
        return jsonify({"error": "Artwork not found"}), 404

    db.session.delete(artwork)

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Could not delete artwork"}), 500

    return "", 204


with app.app_context():
    database_file = Path(app.instance_path) / "portfolio.db"
    first_run = not database_file.exists()

    db.create_all()
    migrate_artwork_dimensions()

    if first_run:
        init_seed_data()


if __name__ == "__main__":
    app.run(debug=True)
