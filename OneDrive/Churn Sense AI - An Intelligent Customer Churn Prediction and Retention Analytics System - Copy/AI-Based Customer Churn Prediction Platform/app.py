import os
import sqlite3
from functools import wraps

import joblib
import numpy as np
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "churn-sense-ai-dev-secret-change-in-production")

model = joblib.load("churn_model.pkl")


def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            tenure INTEGER,
            monthly_charges REAL,
            total_charges REAL,
            contract_type INTEGER,
            support_calls INTEGER,
            churn_prediction TEXT,
            probability REAL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)
    conn.commit()
    conn.close()


def migrate_db():
    conn = get_db()
    columns = [
        row[1] for row in conn.execute("PRAGMA table_info(customers)").fetchall()
    ]
    if columns and "user_id" not in columns:
        conn.execute("ALTER TABLE customers ADD COLUMN user_id INTEGER")
        conn.commit()
    conn.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


init_db()
migrate_db()


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Username and password are required.", "danger")
            return render_template("login.html")

        conn = get_db()
        user = conn.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(url_for("index"))

        flash("Invalid username or password.", "danger")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not all([username, email, password, confirm]):
            flash("All fields are required.", "danger")
            return render_template("register.html")

        if len(username) < 3:
            flash("Username must be at least 3 characters.", "danger")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("register.html")

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        conn = get_db()
        existing = conn.execute(
            "SELECT id FROM users WHERE username = ? OR email = ?",
            (username, email),
        ).fetchone()

        if existing:
            conn.close()
            flash("Username or email already exists. Try logging in.", "danger")
            return render_template("register.html")

        conn.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, generate_password_hash(password)),
        )
        conn.commit()
        conn.close()

        flash("Account created! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    conn = get_db()
    stats = conn.execute(
        """
        SELECT
            COUNT(*) AS total_predictions,
            SUM(CASE WHEN churn_prediction = 'Yes' THEN 1 ELSE 0 END) AS churn_count
        FROM customers WHERE user_id = ?
        """,
        (session["user_id"],),
    ).fetchone()
    conn.close()
    return render_template("index.html", stats=stats)


@app.route("/predict", methods=["GET", "POST"])
@login_required
def predict():
    result = None
    probability = None

    if request.method == "POST":
        tenure = int(request.form["tenure"])
        monthly = float(request.form["monthly"])
        total = float(request.form["total"])
        contract = int(request.form["contract"])
        calls = int(request.form["calls"])

        features = np.array([[tenure, monthly, total, contract, calls]])
        prediction = model.predict(features)[0]
        probability = round(float(model.predict_proba(features)[0][1]) * 100, 2)
        result = "Yes" if prediction == 1 else "No"

        conn = get_db()
        conn.execute(
            """
            INSERT INTO customers
            (user_id, tenure, monthly_charges, total_charges, contract_type,
             support_calls, churn_prediction, probability)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (session["user_id"], tenure, monthly, total, contract, calls, result, probability / 100),
        )
        conn.commit()
        conn.close()

    return render_template("predict.html", result=result, probability=probability)


@app.route("/customers")
@login_required
def customers():
    conn = get_db()
    data = conn.execute(
        "SELECT * FROM customers WHERE user_id = ? ORDER BY id DESC",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    return render_template("customers.html", data=data)


if __name__ == "__main__":
    app.run(debug=True)
