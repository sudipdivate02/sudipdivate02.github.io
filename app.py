import os
import json
import re
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

app = Flask(__name__)

# --- CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_FILE = os.path.join(BASE_DIR, 'database.json')

# Lock CORS to local deployment or Live Server environments
# --- NEW CONFIGURATION ---
# This explicitly allows your current Live Server port (5502) along with 5500
ALLOWED_ORIGIN = os.environ.get('ALLOWED_ORIGIN', 'http://127.0.0.1:5502')
CORS(app, origins=[ALLOWED_ORIGIN, "http://127.0.0.1:5500", "http://localhost:5500", "http://localhost:5502"])

# Input limits (characters)
MAX_NAME_LEN    = 100
MAX_EMAIL_LEN   = 254  
MAX_MESSAGE_LEN = 2000

EMAIL_RE = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')


def load_database() -> list:
    """Load existing entries from database.json. Returns an empty list if missing or corrupt."""
    if not os.path.exists(DATABASE_FILE):
        return []
    try:
        with open(DATABASE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        print("⚠️  Warning: database.json is corrupt or unreadable. Starting fresh.")
        return []


def save_database(entries: list) -> None:
    """Write the full entries list back to database.json atomically."""
    tmp_path = DATABASE_FILE + '.tmp'
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, DATABASE_FILE)


# --- ROUTE: SERVE RESUME ---
@app.route('/resume.pdf')
def serve_resume():
    """Serves resume.pdf from the project root directory."""
    try:
        return send_from_directory(BASE_DIR, 'resume.pdf')
    except FileNotFoundError:
        return jsonify({"error": "Resume not found on server"}), 404


# --- ROUTE: CONTACT API ---
@app.route('/api/contact', methods=['POST'])
def contact():
    # 1. Parse body
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"status": "ERROR", "message": "Request body must be JSON"}), 400

    name    = data.get('name',    '').strip()
    email   = data.get('email',   '').strip()
    message = data.get('message', '').strip()

    # 2. Server-side validation
    errors = []

    if not name:
        errors.append("Name is required.")
    elif len(name) > MAX_NAME_LEN:
        errors.append(f"Name must be under {MAX_NAME_LEN} characters.")

    if not email:
        errors.append("Email is required.")
    elif len(email) > MAX_EMAIL_LEN:
        errors.append(f"Email must be under {MAX_EMAIL_LEN} characters.")
    elif not EMAIL_RE.match(email):
        errors.append("Email address is not valid.")

    if not message:
        errors.append("Message is required.")
    elif len(message) > MAX_MESSAGE_LEN:
        errors.append(f"Message must be under {MAX_MESSAGE_LEN} characters.")

    if errors:
        return jsonify({"status": "ERROR", "message": " | ".join(errors)}), 422

    # 3. Build log entry
    log_entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sender":    name,
        "email":     email,
        "payload":   message
    }

    # 4. Persist to database.json
    try:
        entries = load_database()
        entries.append(log_entry)
        save_database(entries)

        print(f"✔️  Transmission logged from {name} <{email}> at {log_entry['timestamp']}")
        return jsonify({"status": "SUCCESS", "message": "Transmission received"}), 200

    except OSError as e:
        print(f"❌ File system error: {e}")
        return jsonify({"status": "ERROR", "message": "Server storage error"}), 500
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return jsonify({"status": "ERROR", "message": "Internal server error"}), 500


# --- EXECUTION ---
if __name__ == '__main__':
    debug_mode = os.environ.get('FLASK_DEBUG', '1') == '1'
    port       = int(os.environ.get('FLASK_PORT', 5000))

    print(f"🚀 Server starting on http://127.0.0.1:{port}  [debug={debug_mode}]")
    print(f"📁 Database: {DATABASE_FILE}")
    print(f"🌐 CORS origin target: {ALLOWED_ORIGIN}")

    app.run(host='127.0.0.1', port=port, debug=debug_mode)