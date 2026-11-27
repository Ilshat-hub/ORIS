import secrets
import sqlite3
from functools import wraps
from pathlib import Path

from cachelib.file import FileSystemCache
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash


app = Flask(__name__)
folder = Path(__file__).resolve().parent
app.config.update(
    SECRET_KEY=secrets.token_hex(32),
    DATABASE=str(folder / 'ideas.db'),
    SESSION_TYPE='cachelib',
    SESSION_CACHELIB=FileSystemCache(str(folder / 'sessions')),
    SESSION_PERMANENT=False,
    SESSION_COOKIE_SAMESITE='Lax',
    MAX_CONTENT_LENGTH=1024 * 1024,
)
Session(app)


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'], timeout=5)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
        # Обычный lower в SQLite не учитывает русские буквы.
        g.db.create_function('lower', 1, lambda text: text.casefold())
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    with get_db() as db:
        db.executescript((folder / 'schema.sql').read_text(encoding='utf-8'))


@app.before_request
def load_user():
    g.user = None
    if session.get('user_id') is not None:
        g.user = get_db().execute(
            'SELECT id, username FROM users WHERE id = ?', (session['user_id'],)
        ).fetchone()
        if g.user is None:
            session.clear()
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(32)
    if request.method == 'POST':
        token = request.form.get('csrf_token', '')
        if not secrets.compare_digest(token.encode('utf-8'), session['csrf_token'].encode('utf-8')):
            abort(400, description='Форма устарела. Обновите страницу и попробуйте ещё раз.')


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped


def find_idea(idea_id):
    if idea_id < 1 or idea_id > 9223372036854775807:
        abort(404)
    idea = get_db().execute('''
        SELECT ideas.*, categories.name AS category_name
        FROM ideas JOIN categories ON ideas.category_id = categories.id
        WHERE ideas.id = ? AND ideas.user_id = ?
    ''', (idea_id, g.user['id'])).fetchone()
    if idea is None:
        abort(404, description='Идея не найдена.')
    return idea


@app.route('/register', methods=['GET', 'POST'])
def register():
    if g.user is not None:
        return redirect(url_for('index'))
    errors = []
    username = ''
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not 3 <= len(username) <= 30:
            errors.append('Логин должен содержать от 3 до 30 символов.')
        if not 8 <= len(password) <= 128 or not password.strip():
            errors.append('Пароль должен содержать от 8 до 128 символов и не состоять из пробелов.')
        if not errors:
            try:
                with get_db() as db:
                    db.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)',
                               (username, generate_password_hash(password)))
            except sqlite3.IntegrityError:
                errors.append('Такой логин уже занят.')
            else:
                flash('Регистрация завершена. Теперь войдите.')
                return redirect(url_for('login'))
    return render_template('register.html', errors=errors, username=username)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if g.user is not None:
        return redirect(url_for('index'))
    errors = []
    username = ''
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = get_db().execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        if not user or not 8 <= len(password) <= 128 or not check_password_hash(user['password_hash'], password):
            errors.append('Неверный логин или пароль.')
        else:
            session.clear()
            session['user_id'] = user['id']
            app.session_interface.regenerate(session)
            return redirect(url_for('index'))
    return render_template('login.html', errors=errors, username=username)


@app.route('/logout', methods=['POST'])
@login_required
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/')
@login_required
def index():
    search = request.args.get('search', '').strip()
    sort = request.args.get('sort', '')
    order = {'title': 'lower(ideas.title), ideas.id',
             'title_desc': 'lower(ideas.title) DESC, ideas.id'}.get(sort, 'ideas.id')
    ideas = get_db().execute('''
        SELECT ideas.*, categories.name AS category_name
        FROM ideas JOIN categories ON ideas.category_id = categories.id
        WHERE ideas.user_id = ? AND instr(lower(ideas.title), lower(?)) > 0
        ORDER BY ''' + order, (g.user['id'], search)).fetchall()
    return render_template('index.html', ideas=ideas, search=search, sort=sort)


@app.route('/ideas/<int:idea_id>')
@login_required
def detail(idea_id):
    return render_template('detail.html', idea=find_idea(idea_id))


def idea_form(idea=None):
    db = get_db()
    categories = db.execute('SELECT * FROM categories ORDER BY id').fetchall()
    title = idea['title'] if idea else ''
    description = idea['description'] if idea else ''
    category_id = str(idea['category_id']) if idea else ''
    errors = []
    if request.method == 'POST':
        title = request.form.get('title', '')
        description = request.form.get('description', '')
        category_id = request.form.get('category_id', '')
        if not title.strip() or len(title) > 100:
            errors.append('Введите название от 1 до 100 символов, не только пробелы.')
        if not description.strip() or len(description) > 2000:
            errors.append('Введите описание от 1 до 2000 символов, не только пробелы.')
        if category_id not in [str(category['id']) for category in categories]:
            errors.append('Выберите существующую категорию.')
        if not errors:
            with db:
                if idea is None:
                    cursor = db.execute('''
                        INSERT INTO ideas (title, description, category_id, user_id)
                        VALUES (?, ?, ?, ?)
                    ''', (title.strip(), description.strip(), int(category_id), g.user['id']))
                    idea_id = cursor.lastrowid
                else:
                    cursor = db.execute('''
                        UPDATE ideas SET title = ?, description = ?, category_id = ?
                        WHERE id = ? AND user_id = ?
                    ''', (title.strip(), description.strip(), int(category_id), idea['id'], g.user['id']))
                    if cursor.rowcount == 0:
                        abort(404, description='Идея уже удалена.')
                    idea_id = idea['id']
            flash('Идея сохранена.')
            return redirect(url_for('detail', idea_id=idea_id))
    return render_template('idea_form.html', idea=idea, title=title, description=description,
                           category_id=category_id, categories=categories, errors=errors)


@app.route('/ideas/add', methods=['GET', 'POST'])
@login_required
def add_idea():
    return idea_form()


@app.route('/ideas/<int:idea_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_idea(idea_id):
    return idea_form(find_idea(idea_id))


@app.route('/ideas/<int:idea_id>/delete', methods=['POST'])
@login_required
def delete_idea(idea_id):
    find_idea(idea_id)
    with get_db() as db:
        cursor = db.execute('DELETE FROM ideas WHERE id = ? AND user_id = ?', (idea_id, g.user['id']))
        if cursor.rowcount == 0:
            abort(404, description='Идея уже удалена.')
    flash('Идея удалена.')
    return redirect(url_for('index'))


@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(405)
@app.errorhandler(413)
def request_error(error):
    messages = {400: 'Некорректный запрос. Обновите страницу.', 404: 'Страница не найдена.',
                405: 'Этот способ запроса не поддерживается.', 413: 'Отправлено слишком много данных.'}
    return render_template('error.html', code=error.code, message=messages[error.code]), error.code


@app.errorhandler(sqlite3.Error)
def database_error(error):
    app.logger.error('Ошибка SQLite: %s', error)
    return render_template('error.html', code=503,
                           message='База данных временно недоступна. Попробуйте позже.'), 503


with app.app_context():
    init_db()


if __name__ == '__main__':
    app.run()
