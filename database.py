import sqlite3
from datetime import datetime, timezone


class Database:
    """Simple SQLite database for tracking usage and premium servers."""

    def __init__(self, db_path: str = "bot_data.db"):
        self.db_path = db_path
        self._create_tables()

    def _get_connection(self):
        """Get a database connection."""
        return sqlite3.connect(self.db_path)

    def _create_tables(self):
        """Create necessary tables if they don't exist."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Table for tracking daily usage per server
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usage (
                guild_id INTEGER PRIMARY KEY,
                count INTEGER DEFAULT 0,
                date TEXT
            )
        """)

        # Table for premium servers
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS premium (
                guild_id INTEGER PRIMARY KEY,
                activated_at TEXT
            )
        """)

        # Table for premium keys
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS premium_keys (
                key TEXT PRIMARY KEY,
                used INTEGER DEFAULT 0,
                used_by INTEGER,
                used_at TEXT
            )
        """)

        conn.commit()
        conn.close()

    def _get_today(self) -> str:
        """Get today's date as string."""
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # ----- Usage Tracking -----
    def get_usage(self, guild_id: int) -> int:
        """Get today's usage count for a server."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT count, date FROM usage WHERE guild_id = ?",
            (guild_id,)
        )
        row = cursor.fetchone()
        conn.close()

        if row is None:
            return 0

        count, date = row
        # Reset if it's a new day
        if date != self._get_today():
            self._reset_usage(guild_id)
            return 0

        return count

    def increment_usage(self, guild_id: int):
        """Increment usage count for a server."""
        conn = self._get_connection()
        cursor = conn.cursor()
        today = self._get_today()

        # Check if record exists
        cursor.execute("SELECT date FROM usage WHERE guild_id = ?", (guild_id,))
        row = cursor.fetchone()

        if row is None:
            # New record
            cursor.execute(
                "INSERT INTO usage (guild_id, count, date) VALUES (?, 1, ?)",
                (guild_id, today)
            )
        elif row[0] != today:
            # New day, reset
            cursor.execute(
                "UPDATE usage SET count = 1, date = ? WHERE guild_id = ?",
                (today, guild_id)
            )
        else:
            # Same day, increment
            cursor.execute(
                "UPDATE usage SET count = count + 1 WHERE guild_id = ?",
                (guild_id,)
            )

        conn.commit()
        conn.close()

    def _reset_usage(self, guild_id: int):
        """Reset usage for a server."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE usage SET count = 0, date = ? WHERE guild_id = ?",
            (self._get_today(), guild_id)
        )
        conn.commit()
        conn.close()

    def reset_all_usage(self):
        """Reset all usage counts (called at midnight UTC for cleanup)."""
        conn = self._get_connection()
        cursor = conn.cursor()
        today = self._get_today()
        # Delete records from previous days to save space
        cursor.execute("DELETE FROM usage WHERE date < ?", (today,))
        conn.commit()
        conn.close()

    # ----- Premium Management -----
    def is_premium(self, guild_id: int) -> bool:
        """Check if a server has premium."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM premium WHERE guild_id = ?", (guild_id,))
        row = cursor.fetchone()
        conn.close()
        return row is not None

    def add_premium(self, guild_id: int):
        """Add premium to a server."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO premium (guild_id, activated_at) VALUES (?, ?)",
            (guild_id, datetime.now(timezone.utc).isoformat())
        )
        conn.commit()
        conn.close()

    def remove_premium(self, guild_id: int):
        """Remove premium from a server."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM premium WHERE guild_id = ?", (guild_id,))
        conn.commit()
        conn.close()

    # ----- Premium Keys -----
    def add_key(self, key: str):
        """Add a new premium key."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO premium_keys (key) VALUES (?)",
            (key,)
        )
        conn.commit()
        conn.close()

    def activate_premium(self, guild_id: int, key: str) -> bool:
        """Try to activate premium with a key. Returns True if successful."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Check if key exists and is unused
        cursor.execute(
            "SELECT used FROM premium_keys WHERE key = ?",
            (key,)
        )
        row = cursor.fetchone()

        if row is None or row[0] == 1:
            conn.close()
            return False

        # Mark key as used
        cursor.execute(
            "UPDATE premium_keys SET used = 1, used_by = ?, used_at = ? WHERE key = ?",
            (guild_id, datetime.now(timezone.utc).isoformat(), key)
        )

        # Add premium to server
        cursor.execute(
            "INSERT OR REPLACE INTO premium (guild_id, activated_at) VALUES (?, ?)",
            (guild_id, datetime.now(timezone.utc).isoformat())
        )

        conn.commit()
        conn.close()
        return True

    # ----- Admin/Stats -----
    def get_stats(self) -> dict:
        """Get basic stats about usage."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM premium")
        premium_count = cursor.fetchone()[0]

        cursor.execute("SELECT SUM(count) FROM usage WHERE date = ?", (self._get_today(),))
        today_usage = cursor.fetchone()[0] or 0

        cursor.execute("SELECT COUNT(*) FROM usage")
        total_servers = cursor.fetchone()[0]

        conn.close()

        return {
            "premium_servers": premium_count,
            "uses_today": today_usage,
            "total_servers": total_servers
        }


# ----- Helper script to add keys manually -----
if __name__ == "__main__":
    import sys

    db = Database()

    if len(sys.argv) < 2:
        print("Usage:")
        print("  python database.py add-key YOUR_KEY_HERE")
        print("  python database.py add-premium SERVER_ID")
        print("  python database.py stats")
        exit(1)

    command = sys.argv[1]

    if command == "add-key" and len(sys.argv) >= 3:
        key = sys.argv[2]
        db.add_key(key)
        print(f"Added key: {key}")

    elif command == "add-premium" and len(sys.argv) >= 3:
        guild_id = int(sys.argv[2])
        db.add_premium(guild_id)
        print(f"Added premium to server: {guild_id}")

    elif command == "stats":
        stats = db.get_stats()
        print(f"Premium servers: {stats['premium_servers']}")
        print(f"Uses today: {stats['uses_today']}")
        print(f"Total servers seen: {stats['total_servers']}")

    else:
        print("Unknown command")
