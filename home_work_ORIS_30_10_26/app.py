import json
import os
from flask import Flask, jsonify, request, abort

app = Flask(__name__)

NOTES_FILE = "notes.json"
notes = []


def load_notes():
    global notes
    if os.path.exists(NOTES_FILE):
        try:
            with open(NOTES_FILE, "r", encoding="utf-8") as file:
                notes = json.load(file)
        except (json.JSONDecodeError, OSError):
            notes = []


def save_notes():
    with open(NOTES_FILE, "w", encoding="utf-8") as file:
        json.dump(notes, file, ensure_ascii=False, indent=2)


def find_note(note_id):
    return next((note for note in notes if note["id"] == note_id), None)


def valid_note_body(data):
    return (
        isinstance(data, dict)
        and isinstance(data.get("author"), str)
        and bool(data["author"].strip())
        and isinstance(data.get("text"), str)
        and bool(data["text"].strip())
    )


load_notes()


@app.get("/")
def index():
    return "<h1>Гостевая книга</h1>"


@app.route("/notes", methods=["GET", "DELETE"])
def list_notes():
    if request.method == "DELETE":
        author = request.args.get("author", "")
        if not author.strip():
            return jsonify(error="author is required"), 400
        old_count = len(notes)
        notes[:] = [note for note in notes if note["author"] != author]
        deleted = old_count - len(notes)
        if deleted:
            save_notes()
        return jsonify(deleted=deleted)

    try:
        limit = int(request.args.get("limit", 10))
        offset = int(request.args.get("offset", 0))
    except ValueError:
        return jsonify(error="limit and offset must be integers"), 400

    if not 1 <= limit <= 100:
        return jsonify(error="limit must be from 1 to 100"), 400
    if offset < 0:
        return jsonify(error="offset must be 0 or greater"), 400

    author = request.args.get("author")
    sort_by = request.args.get("sort", "id")
    order = request.args.get("order", "asc")
    if sort_by not in ("id", "likes"):
        return jsonify(error="sort must be 'id' or 'likes'"), 400
    if order not in ("asc", "desc"):
        return jsonify(error="order must be 'asc' or 'desc'"), 400

    result = notes
    if author is not None:
        result = [note for note in result if note["author"] == author]
    result = sorted(result, key=lambda note: note[sort_by], reverse=(order == "desc"))
    return jsonify(result[offset:offset + limit])


@app.post("/notes")
def create_note():
    data = request.get_json(silent=True)
    if not valid_note_body(data):
        return jsonify(error="author and text must be non-empty strings"), 400

    next_id = max((note["id"] for note in notes), default=0) + 1
    note = {
        "id": next_id,
        "author": data["author"].strip(),
        "text": data["text"].strip(),
        "likes": 0
    }
    notes.append(note)
    save_notes()
    return jsonify(note), 201


@app.get("/notes/<int:note_id>")
def get_note(note_id):
    note = find_note(note_id)
    if note is None:
        abort(404)
    return jsonify(note)


@app.put("/notes/<int:note_id>")
def replace_note(note_id):
    note = find_note(note_id)
    if note is None:
        abort(404)
    data = request.get_json(silent=True)
    if not valid_note_body(data):
        return jsonify(error="author and text must be non-empty strings"), 400

    note["author"] = data["author"].strip()
    note["text"] = data["text"].strip()
    save_notes()
    return jsonify(note)


@app.patch("/notes/<int:note_id>")
def edit_note(note_id):
    note = find_note(note_id)
    if note is None:
        abort(404)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("text"), str) or not data["text"].strip():
        return jsonify(error="field 'text' (non-empty string) is required"), 400

    note["text"] = data["text"].strip()
    save_notes()
    return jsonify(note)


@app.post("/notes/<int:note_id>/like")
def like_note(note_id):
    note = find_note(note_id)
    if note is None:
        abort(404)
    note["likes"] += 1
    save_notes()
    return jsonify(note)


@app.get("/authors")
def authors_stats():
    stats = {}
    for note in notes:
        author = note["author"]
        if author not in stats:
            stats[author] = {"author": author, "notes": 0, "likes": 0}
        stats[author]["notes"] += 1
        stats[author]["likes"] += note["likes"]
    return jsonify(sorted(stats.values(), key=lambda row: row["author"]))


@app.delete("/notes/<int:note_id>")
def delete_note(note_id):
    note = find_note(note_id)
    if note is None:
        abort(404)
    notes.remove(note)
    save_notes()
    return "", 204


@app.errorhandler(404)
def not_found(error):
    return jsonify(error="not found"), 404


@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify(error="method not allowed"), 405


if __name__ == "__main__":
    app.run(debug=True)