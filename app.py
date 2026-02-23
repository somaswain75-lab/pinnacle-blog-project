from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3

app = Flask(__name__)
app.secret_key = "supersecretkey"

# Create database and table if not exists
def init_db():
    conn = sqlite3.connect("blog.db")
    cursor = conn.cursor()

    # Posts table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            user_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    """)

    # Likes table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            post_id INTEGER,
            UNIQUE(user_id, post_id),
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(post_id) REFERENCES posts(id)
        )
    """)

# Comments table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            user_id INTEGER,
            post_id INTEGER,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(post_id) REFERENCES posts(id)
        )
    """)
    conn.commit()
    conn.close()

# Run this function when app starts
init_db()


@app.route("/")
def home():
    conn = sqlite3.connect("blog.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT posts.id, posts.title, posts.content, posts.user_id, 
            users.username, posts.created_at,
            COUNT(likes.id) as like_count
    FROM posts
    JOIN users ON posts.user_id = users.id
    LEFT JOIN likes ON posts.id = likes.post_id
    GROUP BY posts.id
    ORDER BY posts.id DESC
""")
    posts = cursor.fetchall()
    conn.close()

    return render_template("index.html", posts=posts)

@app.route("/post/<int:post_id>")
def show_post(post_id):

    conn = sqlite3.connect("blog.db")
    cursor = conn.cursor()

    # Get post with author
    cursor.execute("""
    SELECT posts.id, posts.title, posts.content, posts.user_id, 
           users.username, posts.created_at
    FROM posts
    JOIN users ON posts.user_id = users.id
    WHERE posts.id=?
""", (post_id,))
    post = cursor.fetchone()

    # Get comments with usernames
    cursor.execute("""
        SELECT comments.content, users.username
        FROM comments
        JOIN users ON comments.user_id = users.id
        WHERE comments.post_id=?
        ORDER BY comments.id DESC
    """, (post_id,))

    comments = cursor.fetchall()

    conn.close()

    return render_template("post.html", post=post, comments=comments)


@app.route("/create", methods=["GET", "POST"])
def create_post():

    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        title = request.form["title"]
        content = request.form["content"]
        user_id = session["user_id"]


        conn = sqlite3.connect("blog.db")
        cursor = conn.cursor()

        cursor.execute(
    "INSERT INTO posts (title, content, user_id) VALUES (?, ?, ?)",
    (title, content, user_id)
)

        conn.commit()
        conn.close()

        return redirect("/")

    return render_template("create.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        conn = sqlite3.connect("blog.db")
        cursor = conn.cursor()

        try:
            cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                           (username, hashed_password))
            conn.commit()
        except:
            return "Username already exists!"

        conn.close()

        return redirect("/login")

    return render_template("register.html")
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("blog.db")
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE username=?", (username,))
        user = cursor.fetchone()

        conn.close()

        if user and check_password_hash(user[2], password):
            session["user_id"] = user[0]
            return redirect("/")
        else:
            return "Invalid username or password"

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user_id", None)
    return redirect("/")

@app.route("/edit/<int:post_id>", methods=["GET", "POST"])
def edit(post_id):
    if "user_id" not in session:
        return redirect("/login")

    conn = sqlite3.connect("blog.db")
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM posts WHERE id=? AND user_id=?",
        (post_id, session["user_id"])
    )
    post = cursor.fetchone()

    if not post:
        conn.close()
        return "Unauthorized Access"

    if request.method == "POST":
        title = request.form["title"]
        content = request.form["content"]

        cursor.execute(
            "UPDATE posts SET title=?, content=? WHERE id=?",
            (title, content, post_id),
        )
        conn.commit()
        conn.close()
        return redirect("/")

    conn.close()
    return render_template("edit.html", post=post)    

@app.route("/delete/<int:post_id>", methods=["POST"])
def delete(post_id):
    if "user_id" not in session:
        return redirect("/login")

    conn = sqlite3.connect("blog.db")
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM posts WHERE id=? AND user_id=?",
        (post_id, session["user_id"])
    )

    conn.commit()
    conn.close()

    return redirect("/")

@app.route("/like/<int:post_id>", methods=["POST"])
def like(post_id):
    if "user_id" not in session:
        return redirect("/login")

    conn = sqlite3.connect("blog.db")
    cursor = conn.cursor()

    try:
        cursor.execute(
            "INSERT INTO likes (user_id, post_id) VALUES (?, ?)",
            (session["user_id"], post_id)
        )
        conn.commit()
    except:
        pass  # prevents duplicate like error

    conn.close()
    return redirect("/")

@app.route("/comment/<int:post_id>", methods=["POST"])
def comment(post_id):
    if "user_id" not in session:
        return redirect("/login")

    content = request.form["content"]

    conn = sqlite3.connect("blog.db")
    cursor = conn.cursor()

    cursor.execute("""
    SELECT comments.content, users.username, comments.created_at
    FROM comments
    JOIN users ON comments.user_id = users.id
    WHERE comments.post_id=?
    ORDER BY comments.id DESC
""", (post_id,))
    
    conn.commit()
    conn.close()

    return redirect(f"/post/{post_id}")

if __name__ == "__main__":
    app.run(debug=True)