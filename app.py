from flask import Flask, render_template, request, session, redirect, url_for
import sqlite3
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
import os

# 🔥 Dynamic key → auto logout on server restart
app = Flask(__name__)
app.secret_key = os.urandom(24)

# ================= DATABASE =================

def init_db():
    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    # Users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )
    """)

    # Sugar records table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        sugar INTEGER,
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ================= LOAD DATASET =================

data = pd.read_csv("data/diet_data.csv")

X = data[["sugar_value"]]
y_type = data["type"]
y_risk = data["risk"]
y_diet = data["diet"]
y_exercise = data["exercise"]

type_model = RandomForestClassifier(n_estimators=100)
risk_model = RandomForestClassifier(n_estimators=100)
diet_model = RandomForestClassifier(n_estimators=100)
exercise_model = RandomForestClassifier(n_estimators=100)

type_model.fit(X, y_type)
risk_model.fit(X, y_risk)
diet_model.fit(X, y_diet)
exercise_model.fit(X, y_exercise)

# ================= REGISTER =================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        try:
            cursor.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, password)
            )
            conn.commit()
        except:
            return "Username already exists!"

        conn.close()
        return redirect(url_for("login"))

    return render_template("register.html")

# ================= LOGIN (HOME PAGE) =================

@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():

    # If already logged in → go to chatbot
    if "user" in session:
        return redirect(url_for("chat"))

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        )

        user = cursor.fetchone()
        conn.close()

        if user:
            session["user"] = username
            return redirect(url_for("chat"))
        else:
            return "Invalid credentials!"

    return render_template("login.html")

# ================= LOGOUT =================

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))

# ================= CHATBOT =================

@app.route("/chat", methods=["GET", "POST"])
def chat():

    # 🔒 Require login
    if "user" not in session:
        return redirect(url_for("login"))

    if "history" not in session:
        session["history"] = []

    response = None

    if request.method == "POST":

        sugar = int(request.form["sugar"])

        # 💾 Save sugar to database
        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO records (username, sugar) VALUES (?, ?)",
            (session["user"], sugar)
        )

        conn.commit()
        conn.close()

        # Session history (last 7 values)
        session["history"].append(sugar)
        if len(session["history"]) > 7:
            session["history"].pop(0)

        # BMI inputs
        weight = request.form.get("weight", "").strip()
        height = request.form.get("height", "").strip()

        bmi = None
        bmi_status = None
        advice = None

        if weight != "" and height != "":
            weight = float(weight)
            height = float(height)

            bmi = round(weight / (height * height), 2)

            if bmi < 18.5:
                bmi_status = "Underweight"
                advice = "Increase nutritious food intake"
            elif bmi < 25:
                bmi_status = "Normal"
                advice = "Maintain healthy lifestyle"
            elif bmi < 30:
                bmi_status = "Overweight"
                advice = "Exercise regularly and control diet"
            else:
                bmi_status = "Obese"
                advice = "Strict diet control and daily physical activity"

        response = {
            "type": type_model.predict([[sugar]])[0],
            "risk": risk_model.predict([[sugar]])[0],
            "diet": diet_model.predict([[sugar]])[0],
            "exercise": exercise_model.predict([[sugar]])[0],
            "history": session["history"],
            "bmi": bmi,
            "bmi_status": bmi_status,
            "advice": advice
        }

    return render_template("chat.html", response=response)

# ================= WEEKLY REPORT =================

@app.route("/report")
def report():

    if "user" not in session:
        return redirect(url_for("login"))

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT sugar, date
        FROM records
        WHERE username = ?
        ORDER BY date DESC
        LIMIT 7
    """, (session["user"],))

    data = cursor.fetchall()
    conn.close()

    return render_template("report.html", data=data)

# ================= RUN =================

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0")