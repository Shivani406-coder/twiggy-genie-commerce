
import os, sqlite3, json, hashlib, secrets, math, uuid
from pathlib import Path
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = os.getenv("DATABASE_PATH", str(ROOT / "twiggy.db"))
def connect():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init_db():
    c=connect()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
      full_name TEXT NOT NULL, address TEXT NOT NULL, city TEXT NOT NULL,
      diet TEXT NOT NULL DEFAULT 'veg', allergens TEXT NOT NULL DEFAULT '[]',
      default_budget REAL NOT NULL DEFAULT 500, token TEXT UNIQUE NOT NULL
    );
    CREATE TABLE IF NOT EXISTS carts(
      user_id TEXT NOT NULL, dish_id TEXT NOT NULL, quantity INTEGER NOT NULL,
      PRIMARY KEY(user_id,dish_id), FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS orders(
      id TEXT PRIMARY KEY, user_id TEXT NOT NULL, items TEXT NOT NULL,
      total REAL NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
      eta_minutes INTEGER NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS confirmations(
      id TEXT PRIMARY KEY, user_id TEXT NOT NULL, cart_json TEXT NOT NULL,
      total REAL NOT NULL, expires_at TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0
    );
    """)
    c.commit(); c.close()

def hash_password(password, salt=None):
    salt=salt or secrets.token_hex(16)
    digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt.encode(),180000).hex()
    return salt+"$"+digest
def verify_password(password, stored):
    try:
        salt,digest=stored.split("$",1)
        return secrets.compare_digest(hash_password(password,salt).split("$",1)[1],digest)
    except Exception: return False
def user_by_token(token):
    c=connect(); row=c.execute("SELECT * FROM users WHERE token=?",(token,)).fetchone(); c.close()
    return dict(row) if row else None
def public_user(u):
    return {k:u[k] for k in ["id","email","full_name","address","city","diet","default_budget"]} | {"allergens":json.loads(u["allergens"])}
def create_user(data):
    c=connect()
    uid=str(uuid.uuid4()); token=secrets.token_urlsafe(32)
    try:
        c.execute("""INSERT INTO users(id,email,password_hash,full_name,address,city,diet,allergens,default_budget,token)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",(uid,data["email"].lower(),hash_password(data["password"]),data["full_name"],data["address"],data["city"],data.get("diet","veg"),json.dumps(data.get("allergens",[])),float(data.get("default_budget",500)),token))
        c.commit()
        row=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
        return dict(row)
    finally: c.close()
def login(email,password):
    c=connect(); row=c.execute("SELECT * FROM users WHERE email=?",(email.lower(),)).fetchone(); c.close()
    if row and verify_password(password,row["password_hash"]): return dict(row)
    return None
def update_profile(uid,data):
    c=connect()
    c.execute("""UPDATE users SET full_name=?,address=?,city=?,diet=?,allergens=?,default_budget=? WHERE id=?""",
      (data["full_name"],data["address"],data["city"],data["diet"],json.dumps(data["allergens"]),float(data["default_budget"]),uid))
    c.commit(); row=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone(); c.close(); return dict(row)
