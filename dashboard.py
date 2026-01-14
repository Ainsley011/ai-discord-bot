"""
Flask Web Dashboard for Discord Bot
====================================
Admin dashboard to manage the Discord bot:
- View all servers the bot is in
- Manage premium servers
- Add premium keys
- View usage statistics
"""

from flask import Flask, render_template, request, redirect, url_for, flash, session
from functools import wraps
import os
import secrets
from datetime import datetime, timezone
from dotenv import load_dotenv
from database import Database

# Load environment variables
load_dotenv()

# Initialize Flask app
app = Flask(__name__)
app.secret_key = os.getenv("DASHBOARD_SECRET_KEY", secrets.token_hex(32))

# Dashboard credentials from environment
DASHBOARD_USERNAME = os.getenv("DASHBOARD_USERNAME", "admin")
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "changeme")

# Initialize database
db = Database()


# ============================================================
# AUTHENTICATION
# ============================================================

def login_required(f):
    """Decorator to require login for protected routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


@app.route("/login", methods=["GET", "POST"])
def login():
    """Login page for dashboard access."""
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if username == DASHBOARD_USERNAME and password == DASHBOARD_PASSWORD:
            session["logged_in"] = True
            session["login_time"] = datetime.now(timezone.utc).isoformat()
            flash("Successfully logged in!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid credentials", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Log out and clear session."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ============================================================
# DASHBOARD ROUTES
# ============================================================

@app.route("/")
@login_required
def dashboard():
    """Main dashboard page with overview stats."""
    stats = db.get_stats()

    # Get premium server count
    conn = db._get_connection()
    cursor = conn.cursor()

    # Get all premium servers
    cursor.execute("SELECT guild_id, activated_at FROM premium")
    premium_servers = cursor.fetchall()

    # Get today's usage by server
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cursor.execute(
        "SELECT guild_id, count FROM usage WHERE date = ? ORDER BY count DESC LIMIT 10",
        (today,)
    )
    top_usage = cursor.fetchall()

    # Get total keys
    cursor.execute("SELECT COUNT(*) FROM premium_keys")
    total_keys = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM premium_keys WHERE used = 1")
    used_keys = cursor.fetchone()[0]

    conn.close()

    return render_template(
        "dashboard.html",
        stats=stats,
        premium_servers=premium_servers,
        top_usage=top_usage,
        total_keys=total_keys,
        used_keys=used_keys,
        unused_keys=total_keys - used_keys
    )


@app.route("/servers")
@login_required
def servers():
    """View all servers with their status."""
    conn = db._get_connection()
    cursor = conn.cursor()

    # Get all servers from usage table (servers that have used the bot)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cursor.execute("""
        SELECT u.guild_id, u.count, u.date,
               CASE WHEN p.guild_id IS NOT NULL THEN 1 ELSE 0 END as is_premium
        FROM usage u
        LEFT JOIN premium p ON u.guild_id = p.guild_id
        ORDER BY u.count DESC
    """)
    servers_data = cursor.fetchall()

    # Get premium servers that might not have used bot today
    cursor.execute("""
        SELECT p.guild_id, p.activated_at
        FROM premium p
        WHERE p.guild_id NOT IN (SELECT guild_id FROM usage WHERE date = ?)
    """, (today,))
    additional_premium = cursor.fetchall()

    conn.close()

    return render_template(
        "servers.html",
        servers=servers_data,
        additional_premium=additional_premium
    )


@app.route("/premium")
@login_required
def premium():
    """Manage premium servers and keys."""
    conn = db._get_connection()
    cursor = conn.cursor()

    # Get all premium servers
    cursor.execute("SELECT guild_id, activated_at FROM premium ORDER BY activated_at DESC")
    premium_servers = cursor.fetchall()

    # Get all keys
    cursor.execute("""
        SELECT key, used, used_by, used_at
        FROM premium_keys
        ORDER BY used ASC, used_at DESC
    """)
    all_keys = cursor.fetchall()

    conn.close()

    return render_template(
        "premium.html",
        premium_servers=premium_servers,
        keys=all_keys
    )


@app.route("/premium/add-key", methods=["POST"])
@login_required
def add_key():
    """Add a new premium key."""
    key = request.form.get("key", "").strip()

    if not key:
        flash("Please enter a key", "error")
        return redirect(url_for("premium"))

    # Check if key already exists
    conn = db._get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM premium_keys WHERE key = ?", (key,))

    if cursor.fetchone():
        flash(f"Key '{key}' already exists", "error")
    else:
        db.add_key(key)
        flash(f"Key '{key}' added successfully!", "success")

    conn.close()
    return redirect(url_for("premium"))


@app.route("/premium/add-server", methods=["POST"])
@login_required
def add_premium_server():
    """Manually add premium to a server."""
    guild_id = request.form.get("guild_id", "").strip()

    if not guild_id:
        flash("Please enter a server ID", "error")
        return redirect(url_for("premium"))

    try:
        guild_id = int(guild_id)
        db.add_premium(guild_id)
        flash(f"Premium added to server {guild_id}", "success")
    except ValueError:
        flash("Invalid server ID (must be a number)", "error")

    return redirect(url_for("premium"))


@app.route("/premium/remove/<int:guild_id>", methods=["POST"])
@login_required
def remove_premium(guild_id):
    """Remove premium from a server."""
    db.remove_premium(guild_id)
    flash(f"Premium removed from server {guild_id}", "success")
    return redirect(url_for("premium"))


@app.route("/keys/generate", methods=["POST"])
@login_required
def generate_keys():
    """Generate multiple random premium keys."""
    count = request.form.get("count", 1, type=int)
    prefix = request.form.get("prefix", "PREMIUM").strip()

    if count < 1 or count > 50:
        flash("Please generate between 1 and 50 keys", "error")
        return redirect(url_for("premium"))

    generated = []
    for _ in range(count):
        key = f"{prefix}-{secrets.token_hex(4).upper()}-{secrets.token_hex(4).upper()}"
        db.add_key(key)
        generated.append(key)

    flash(f"Generated {count} new keys!", "success")
    return redirect(url_for("premium"))


# ============================================================
# RUN SERVER
# ============================================================

if __name__ == "__main__":
    print("=" * 50)
    print("Discord Bot Dashboard")
    print("=" * 50)
    print(f"Username: {DASHBOARD_USERNAME}")
    print(f"Password: {'*' * len(DASHBOARD_PASSWORD)}")
    print("=" * 50)
    print("Starting server on http://localhost:5000")
    print("=" * 50)

    # Run with debug=False in production!
    app.run(host="0.0.0.0", port=5000, debug=True)
