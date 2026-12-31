import os
import uuid
import sqlite3
import re

from flask import (
    Flask,
    request,
    jsonify,
    render_template,
    send_from_directory
)
from werkzeug.utils import secure_filename

app = Flask(__name__)

# Project directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Database configuration
DATABASE = os.environ.get(
    "DATABASE_PATH",
    os.path.join(BASE_DIR, "database.db")
)

# Photo upload configuration
UPLOAD_FOLDER = os.environ.get(
    "UPLOAD_FOLDER",
    os.path.join(BASE_DIR, "static", "uploads")
)

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.dirname(DATABASE), exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# Database connection
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# Initialise database
def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL,
            item_type TEXT NOT NULL,
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            contact TEXT NOT NULL,
            status TEXT DEFAULT 'Open',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(items)"
        ).fetchall()
    ]

    if "image_filename" not in columns:
        conn.execute(
            "ALTER TABLE items ADD COLUMN image_filename TEXT"
        )

    conn.commit()
    conn.close()


# Homepage
@app.route("/")
def home():
    return render_template("index.html")


# Serve uploaded photos
@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        filename
    )


# Get reports with search and filters
@app.route("/api/items", methods=["GET"])
def get_items():

    keyword = request.args.get("search", "").strip()
    item_type = request.args.get("type", "").strip()
    category = request.args.get("category", "").strip()

    conn = get_db()

    query = "SELECT * FROM items WHERE 1=1"
    params = []

    if keyword:
        query += """
            AND (
                item_name LIKE ?
                OR description LIKE ?
                OR location LIKE ?
            )
        """

        term = f"%{keyword}%"
        params.extend([term, term, term])

    if item_type in ("Lost", "Found"):
        query += " AND item_type = ?"
        params.append(item_type)

    if category:
        query += " AND category = ?"
        params.append(category)

    query += " ORDER BY id DESC"

    items = conn.execute(query, params).fetchall()
    conn.close()

    result = []

    for item in items:
        item_data = dict(item)

        item_data["image_url"] = (
            f"/uploads/{item_data['image_filename']}"
            if item_data["image_filename"]
            else None
        )

        result.append(item_data)

    return jsonify(result)


# Submit a lost or found report
@app.route("/api/items", methods=["POST"])
def add_item():

    data = request.form

    required = [
        "item_name",
        "item_type",
        "category",
        "location",
        "description",
        "contact"
    ]

    if any(not data.get(field, "").strip() for field in required):
        return jsonify({
            "error": "Please fill in all fields."
        }), 400

    if data["item_type"] not in ("Lost", "Found"):
        return jsonify({
            "error": "Invalid report type."
        }), 400

    if not re.fullmatch(
        r"[0-9+()\-\s]{7,20}",
        data["contact"].strip()
    ):
        return jsonify({
            "error": "Enter a valid contact number."
        }), 400

    # Optional photo upload
    photo = request.files.get("photo")
    image_filename = None

    if photo and photo.filename:

        if not allowed_file(photo.filename):
            return jsonify({
                "error": "Only JPG, JPEG, PNG and WEBP images are allowed."
            }), 400

        safe_name = secure_filename(photo.filename)

        if "." not in safe_name:
            return jsonify({
                "error": "Invalid photo filename."
            }), 400

        extension = safe_name.rsplit(".", 1)[1].lower()

        image_filename = f"{uuid.uuid4().hex}.{extension}"

        photo.save(
            os.path.join(
                app.config["UPLOAD_FOLDER"],
                image_filename
            )
        )

    conn = get_db()

    conn.execute("""
        INSERT INTO items (
            item_name,
            item_type,
            category,
            location,
            description,
            contact,
            image_filename
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        data["item_name"].strip(),
        data["item_type"],
        data["category"],
        data["location"].strip(),
        data["description"].strip(),
        data["contact"].strip(),
        image_filename
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "message": "Report submitted successfully!"
    }), 201


# Mark an item as returned
@app.route("/api/items/<int:item_id>/return", methods=["PATCH"])
def mark_returned(item_id):

    conn = get_db()

    result = conn.execute(
        """
        UPDATE items
        SET status = 'Returned'
        WHERE id = ?
        """,
        (item_id,)
    )

    conn.commit()
    updated = result.rowcount
    conn.close()

    if updated == 0:
        return jsonify({
            "error": "Item not found."
        }), 404

    return jsonify({
        "message": "Item marked as returned."
    })


# Dashboard statistics
@app.route("/api/stats", methods=["GET"])
def get_stats():

    conn = get_db()

    total = conn.execute(
        "SELECT COUNT(*) FROM items"
    ).fetchone()[0]

    lost = conn.execute(
        """
        SELECT COUNT(*) FROM items
        WHERE item_type = 'Lost' AND status = 'Open'
        """
    ).fetchone()[0]

    found = conn.execute(
        """
        SELECT COUNT(*) FROM items
        WHERE item_type = 'Found' AND status = 'Open'
        """
    ).fetchone()[0]

    returned = conn.execute(
        """
        SELECT COUNT(*) FROM items
        WHERE status = 'Returned'
        """
    ).fetchone()[0]

    conn.close()

    return jsonify({
        "total": total,
        "lost": lost,
        "found": found,
        "returned": returned
    })


# Handle oversized photo uploads
@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "error": "Photo is too large. Maximum size is 5 MB."
    }), 413


# Initialise database when the application starts
init_db()


# Run locally
if __name__ == "__main__":
    app.run(debug=False)