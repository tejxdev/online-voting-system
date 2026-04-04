from flask import Flask, render_template, request, redirect, session, flash
from db_config import get_db_connection, get_db_config
import cv2
import numpy as np
import base64
import json

face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
if face_cascade.empty():
    print("Error: Haar cascade not loaded!")
else:
    print("Haar cascade loaded successfully.")

app = Flask(__name__)
app.secret_key = "secret"

app.config['ADMIN_USERNAME'] = 'admin'
app.config['ADMIN_PASSWORD'] = 'admin123'

# Email config (replace with your SMTP details)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USERNAME'] = 'yourgmail@gmail.com'  # Replace
app.config['MAIL_PASSWORD'] = 'yourapppassword'     # Replace with app password

import smtplib
from email.mime.text import MIMEText

def send_otp_email(to_email, otp):
    msg = MIMEText(f"Your OTP for registration is: {otp}")
    msg['Subject'] = 'Voting System OTP'
    msg['From'] = app.config['MAIL_USERNAME']
    msg['To'] = to_email

    try:
        server = smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
        server.starttls()
        server.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
        server.sendmail(app.config['MAIL_USERNAME'], to_email, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print('Email send error:', e)
        return False

# SQLite database file will be auto-created by sqlite3. No separate database creation step needed.
def ensure_users_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                aadhaar TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE,
                face_encoding TEXT,
                voted INTEGER DEFAULT 0
            )
        """)
        conn.commit()
    except Exception as e:
        print('Error creating users table:', e)
    finally:
        conn.close()


def column_exists(table, column):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("PRAGMA table_info(%s)" % table)
        columns = [row['name'] for row in cursor.fetchall()]
        return column in columns
    except Exception as e:
        print('column_exists error:', e)
        return False
    finally:
        conn.close()

def ensure_aadhaar_column():
    if column_exists('users', 'aadhaar'):
        return
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN aadhaar VARCHAR(12) UNIQUE")
        conn.commit()
    except Exception as e:
        print('ensure_aadhaar_column:', e)
    finally:
        conn.close()


def ensure_face_encoding_column():
    if column_exists('users', 'face_encoding'):
        return
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN face_encoding LONGTEXT")
        conn.commit()
    except Exception as e:
        print('ensure_face_encoding_column:', e)
    finally:
        conn.close()


def ensure_email_column():
    if column_exists('users', 'email'):
        return
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN email VARCHAR(255) UNIQUE")
        conn.commit()
    except Exception as e:
        print('ensure_email_column:', e)
    finally:
        conn.close()

def ensure_voted_column():
    if column_exists('users', 'voted'):
        return
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN voted TINYINT(1) DEFAULT 0")
        conn.commit()
    except Exception as e:
        print('ensure_voted_column:', e)
    finally:
        conn.close()

# remove duplicate ensure_face_encoding_column function here (won't be called)

def ensure_candidates_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                votes INTEGER DEFAULT 0
            )
        """)
        
        # Insert sample candidates if table is empty
        cursor.execute("SELECT COUNT(*) as count FROM candidates")
        if cursor.fetchone()['count'] == 0:
            sample_candidates = [
                ('Candidate A',),
                ('Candidate B',),
                ('Candidate C',),
                ('Candidate D',),
            ]
            cursor.executemany("INSERT INTO candidates (name, votes) VALUES (?, 0)", sample_candidates)
            print("Sample candidates added!")
        
        conn.commit()
    except Exception as e:
        print('Error creating candidates table:', e)
    finally:
        conn.close()


def ensure_vote_history_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS votes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                candidate_id INTEGER NOT NULL,
                voted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE
            )
        """)
        conn.commit()
    except Exception as e:
        print('Error creating votes table:', e)
    finally:
        conn.close()

ensure_users_table()
ensure_candidates_table()
ensure_aadhaar_column()
ensure_face_encoding_column()
ensure_voted_column()
ensure_email_column()
ensure_vote_history_table()

@app.route('/')
def home():
    return redirect('/login')

def is_valid_aadhaar(aadhaar):
    return aadhaar.isdigit() and len(aadhaar) == 12

import random

# Register
@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        aadhaar = request.form['aadhaar'].strip()

        if not username or not password or not aadhaar:
            error = 'All fields are required.'
        elif not is_valid_aadhaar(aadhaar):
            error = 'Aadhaar must be 12 digits.'
        else:
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                cursor.execute("INSERT INTO users (username, password, aadhaar, voted) VALUES (?, ?, ?, ?)",
                               (username, password, aadhaar, 0))
                conn.commit()
                flash('Registration successful. Please login.', 'success')
                return redirect('/login')
            except Exception as e:
                conn.rollback()
                print('Error inserting user:', e)
                error = 'Registration failed (duplicate or DB error).'
            finally:
                conn.close()

    return render_template('register.html', error=error)

# OTP routes removed, direct registration now

# Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form['username'].strip().lower()
        password = request.form['password']

        admin_user = app.config.get('ADMIN_USERNAME', 'admin')
        admin_pass = app.config.get('ADMIN_PASSWORD', 'admin123')
        if username == admin_user and password == admin_pass:
            session['admin'] = True
            return redirect('/admin')

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE LOWER(TRIM(username))=? AND password=?", (username, password))
        user = cursor.fetchone()
        conn.close()

        if user:
            session['user'] = user['id']
            return redirect('/vote')
        else:
            error = 'Wrong username or password.'

    return render_template('login.html', error=error)




@app.route('/debug-users', methods=['GET'])
def debug_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, password, aadhaar, voted FROM users')
    users = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return {'users': users}

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# Vote Page
@app.route('/vote', methods=['GET', 'POST'])
def vote():
    if 'user' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cursor = conn.cursor()

    # Always check DB status to prevent client-side bypass
    cursor.execute("SELECT voted FROM users WHERE id=?", (session['user'],))
    user = cursor.fetchone()
    if not user:
        conn.close()
        session.clear()
        return redirect('/login')

    message = None
    message_type = None

    if user['voted']:
        conn.close()
        return render_template('vote.html', already_voted=True)

    if request.method == 'POST':
        candidate_id = request.form.get('candidate')
        if not candidate_id:
            cursor.execute("SELECT * FROM candidates")
            candidates = cursor.fetchall()
            conn.close()
            message = 'Please select a candidate.'
            message_type = 'error'
            return render_template('vote.html', candidates=candidates, message=message, message_type=message_type)

        cursor.execute("UPDATE candidates SET votes = votes + 1 WHERE id=?", (candidate_id,))
        cursor.execute("UPDATE users SET voted=1 WHERE id=?", (session['user'],))
        cursor.execute("INSERT INTO votes (user_id, candidate_id) VALUES (?, ?)", (session['user'], candidate_id))
        conn.commit()

        session['voted'] = True
        flash('Vote Submitted Successfully!', 'success')
        conn.close()
        return redirect('/vote')

    cursor.execute("SELECT * FROM candidates")
    candidates = cursor.fetchall()
    conn.close()

    return render_template('vote.html', candidates=candidates)

# Result Page (Admin)
@app.route('/result')
def result():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM candidates")
    data = cursor.fetchall()
    conn.close()

    labels = [c['name'] for c in data]
    votes = [c['votes'] for c in data]

    return render_template('result.html', data=data, labels=labels, votes=votes)

@app.route('/result-data')
def result_data():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM candidates")
    data = cursor.fetchall()
    conn.close()

    labels = [c['name'] for c in data]
    votes = [c['votes'] for c in data]

    return {'labels': labels, 'votes': votes, 'data': data}

# Admin required decorator
from functools import wraps

def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('admin'):
            return redirect('/login')
        return f(*args, **kwargs)
    return wrapper

# Admin dashboard
@app.route('/admin')
@admin_required
def admin_dashboard():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM candidates")
    candidates = cursor.fetchall()
    conn.close()
    return render_template('admin_dashboard.html', candidates=candidates)


# Audit log for admin
@app.route('/admin/audit')
@admin_required
def audit_log():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT v.id, u.username AS voter, c.name AS candidate, v.voted_at
        FROM votes v
        JOIN users u ON v.user_id = u.id
        JOIN candidates c ON v.candidate_id = c.id
        ORDER BY v.voted_at DESC
    """)
    audit_entries = cursor.fetchall()
    conn.close()
    return render_template('audit.html', audit_entries=audit_entries)


# Add candidate
@app.route('/admin/candidate/add', methods=['GET', 'POST'])
@admin_required
def add_candidate():
    if request.method == 'POST':
        name = request.form['name'].strip()
        if name:
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                cursor.execute("INSERT INTO candidates (name) VALUES (?)", (name,))
                conn.commit()
            except Exception as e:
                conn.rollback()
            conn.close()
            return redirect('/admin')
    return render_template('admin_candidate_add.html')

# Delete candidate
@app.route('/admin/candidate/delete/<int:candidate_id>')
@admin_required
def delete_candidate(candidate_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM candidates WHERE id=?", (candidate_id,))
    conn.commit()
    conn.close()
    return redirect('/admin')

# Edit candidate name (admin)
@app.route('/candidate/edit/<int:candidate_id>', methods=['GET', 'POST'])
@admin_required
def edit_candidate(candidate_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    if request.method == 'POST':
        new_name = request.form['name'].strip()
        if not new_name:
            conn.close()
            return "Candidate name cannot be empty", 400

        cursor.execute("UPDATE candidates SET name=? WHERE id=?", (new_name, candidate_id))
        conn.commit()
        conn.close()
        return redirect('/result')

    cursor.execute("SELECT * FROM candidates WHERE id=?", (candidate_id,))
    candidate = cursor.fetchone()
    conn.close()

    if not candidate:
        return "Candidate not found", 404

    return render_template('candidate_edit.html', candidate=candidate)

if __name__ == '__main__':
    print("Starting Flask server...")
    app.run(debug=True)