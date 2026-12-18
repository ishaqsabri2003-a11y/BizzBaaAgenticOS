import hashlib
import secrets
from database.database import DatabaseManager


class AuthService:
    def __init__(self, db: DatabaseManager):
        self.db = db
        self.current_user: dict | None = None
        self._ensure_default_admin()

    def _hash_password(self, password: str, salt: str | None = None) -> str:
        salt = salt or secrets.token_hex(16)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000)
        return f"{salt}${dk.hex()}"

    def _verify_password(self, password: str, stored_hash: str) -> bool:
        try:
            salt, _ = stored_hash.split("$", 1)
            return secrets.compare_digest(self._hash_password(password, salt), stored_hash)
        except ValueError:
            return False

    def _ensure_default_admin(self):
        if not self.db.fetch_one("SELECT id FROM users WHERE username = ?", ("admin",)):
            self.register("admin", "admin", role="Administrator")

    def register(self, username: str, password: str, role: str = "Standard User") -> tuple[bool, str]:
        if len(username.strip()) < 3 or len(password) < 4:
            return False, "Username (>=3 chars) and password (>=4 chars) required."
        if self.db.fetch_one("SELECT id FROM users WHERE username = ?", (username,)):
            return False, "User already exists."
        pw_hash = self._hash_password(password)
        cur = self.db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            (username, pw_hash, role),
        )
        self.db.execute("INSERT INTO user_settings (user_id) VALUES (?)", (cur.lastrowid,))
        self.db.log_event(username, "REGISTER", f"Account created with role {role}")
        return True, "Registration successful."

    def login(self, username: str, password: str) -> tuple[bool, str]:
        row = self.db.fetch_one("SELECT * FROM users WHERE username = ?", (username,))
        if not row or not self._verify_password(password, row["password_hash"]):
            self.db.log_event(username, "AUTH_FAIL", "Invalid login attempt")
            return False, "Invalid username or password."
        self.current_user = dict(row)
        self.db.log_event(username, "LOGIN", "Session started")
        return True, f"Welcome back, {username}"