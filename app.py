from flask import Flask, render_template, request, redirect, url_for, session
from text_cleaner import TextCleaner
import joblib
import pandas as pd
import mysql.connector
import hashlib

app = Flask(__name__)
app.secret_key = "hybrid_analyzer_secret_key_2024"

model = joblib.load("hybrid_sentiment_analyzer_model.pkl")

# ── MySQL Config ──────────────────────────────────────────────────────────────

DB_CONFIG = {
    "host":     "localhost",
    "user":     "root",           # your MySQL Workbench username
    "password": "aRV@6t4&2", 
    "database": "hybrid_analyzer_db"
}

# ── DB Helpers ────────────────────────────────────────────────────────────────

def get_connection():
    return mysql.connector.connect(**DB_CONFIG)

def init_db():
    """Creates the database and users table if they don't exist yet."""
    conn = mysql.connector.connect(
        host=DB_CONFIG["host"],
        user=DB_CONFIG["user"],
        password=DB_CONFIG["password"]
    )
    cursor = conn.cursor()
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']}")
    cursor.execute(f"USE {DB_CONFIG['database']}")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id       INT          AUTO_INCREMENT PRIMARY KEY,
            email    VARCHAR(255) UNIQUE NOT NULL,
            password VARCHAR(64)  NOT NULL
        )
    """)
    conn.commit()
    cursor.close()
    conn.close()

init_db()

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def get_user(email: str):
    conn   = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
    user   = cursor.fetchone()
    cursor.close()
    conn.close()
    return user

def create_user(email: str, password: str):
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (email, password) VALUES (%s, %s)",
        (email, hash_password(password))
    )
    conn.commit()
    cursor.close()
    conn.close()

# ── Auth Routes ───────────────────────────────────────────────────────────────

@app.route("/")
def home():
    if "user" not in session:
        return redirect(url_for("login"))
    return redirect(url_for("analyze"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user" in session:
        return redirect(url_for("analyze"))

    error      = None
    active_tab = "login"

    if request.method == "POST":
        action   = request.form.get("action")
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if action == "register":
            active_tab = "register"
            if get_user(email):
                error = "An account with this email already exists. Please log in."
            else:
                create_user(email, password)
                session["user"] = email
                return redirect(url_for("analyze"))

        elif action == "login":
            active_tab = "login"
            user = get_user(email)
            if user and user["password"] == hash_password(password):
                session["user"] = email
                return redirect(url_for("analyze"))
            else:
                error = "Incorrect email or password. Please try again."

    return render_template("login.html", error=error, active_tab=active_tab)


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))


# ── Analyzer Route ────────────────────────────────────────────────────────────

@app.route("/analyze")
def analyze():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("index.html", user=session["user"])


@app.route("/predict", methods=["POST"])
def predict():
    if "user" not in session:
        return redirect(url_for("login"))

    vote        = int(request.form["vote"])
    verified    = int(request.form["verified"])
    review_text = request.form["review"]

    data = pd.DataFrame([{
        "vote":       vote,
        "verified":   verified,
        "reviewText": review_text
    }])

    prediction = model.predict(data)[0]
    result = "Positive Sentiment 😄" if prediction == 1 else "Negative Sentiment 😠"
    return render_template("index.html", result=result, user=session["user"])


if __name__ == "__main__":
    app.run(debug=True)