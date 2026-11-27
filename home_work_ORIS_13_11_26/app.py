from flask import Flask, render_template, request, redirect, url_for, abort

app = Flask(__name__)

ideas = [
    {
        "id": 1,
        "title": "Learn Flask",
        "description": "Some description",
    },
    {
        "id": 2,
        "title": "Create a portfolio",
        "description": "Make a personal website",
    }
]


@app.route("/")
def index():
    search = request.args.get("search", "").strip()
    sort = request.args.get("sort", "")
    found_ideas = []
    for idea in ideas:
        if search.lower() in idea["title"].lower():
            found_ideas.append(idea)

    if sort == "title":
        found_ideas.sort(key=lambda idea: idea["title"].lower())
    elif sort == "title_desc":
        found_ideas.sort(key=lambda idea: idea["title"].lower(), reverse=True)

    return render_template("index.html", ideas=found_ideas, search=search, sort=sort)


def find_idea(idea_id):
    for idea in ideas:
        if idea["id"] == idea_id:
            return idea
    abort(404)


def validate_idea(title, description):
    errors = []
    if not title.strip():
        errors.append("Введите название идеи.")
    elif len(title) > 100:
        errors.append("Название должно содержать не больше 100 символов.")
    if not description.strip():
        errors.append("Введите описание идеи.")
    elif len(description) > 2000:
        errors.append("Описание должно содержать не больше 2000 символов.")
    return errors


@app.route("/ideas/<int:idea_id>")
def detail(idea_id):
    idea = find_idea(idea_id)

    return render_template("detail.html", idea=idea)


@app.route("/ideas/add", methods=["GET", "POST"])
def add_idea():
    if request.method == "POST":
        title = request.form.get("title", "")
        description = request.form.get("description", "")
        errors = validate_idea(title, description)

        if errors:
            return render_template("add.html", errors=errors, title=title, description=description)

        new_idea = {
            "id": len(ideas) + 1,
            "title": title.strip(),
            "description": description.strip(),
        }

        ideas.append(new_idea)
        return redirect(url_for("index"))

    return render_template("add.html")


@app.route("/ideas/<int:idea_id>/edit", methods=["GET", "POST"])
def edit_idea(idea_id):
    idea = find_idea(idea_id)
    title = idea["title"]
    description = idea["description"]
    errors = []

    if request.method == "POST":
        title = request.form.get("title", "")
        description = request.form.get("description", "")
        errors = validate_idea(title, description)
        if not errors:
            idea["title"] = title.strip()
            idea["description"] = description.strip()
            return redirect(url_for("detail", idea_id=idea_id))

    return render_template("edit.html", idea=idea, title=title,
                           description=description, errors=errors)


if __name__ == "__main__":
    app.run(debug=True)
