import aiosqlite
import bcrypt
import hashlib
import base64
from pathlib import Path
from typing import Optional, Tuple, List
from datetime import datetime
import secrets

# Şifreleme için sabit anahtar (production'da environment variable olmalı)
ENCRYPTION_KEY = "SecureChatAnonymousKey2024"

DB_SCHEMA = """
PRAGMA journal_mode=WAL;

-- Kullanıcılar tablosu (anonim ama kalıcı)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    username_hash TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

-- Oturumlar
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    token TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT,
    FOREIGN KEY(user_id) REFERENCES users(id)
);

-- Kalıcı Odalar
CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    name_hash TEXT NOT NULL,
    owner_id INTEGER NOT NULL,
    password_hash TEXT,
    port INTEGER NOT NULL,
    is_private INTEGER DEFAULT 1,
    is_encrypted INTEGER DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    is_deleted INTEGER DEFAULT 0,
    FOREIGN KEY(owner_id) REFERENCES users(id)
);

-- Oda Üyelikleri
CREATE TABLE IF NOT EXISTS room_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    role TEXT DEFAULT 'member',
    joined_at TEXT NOT NULL,
    is_banned INTEGER DEFAULT 0,
    UNIQUE(room_id, user_id),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

-- Mesajlar
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room TEXT NOT NULL,
    from_user_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(from_user_id) REFERENCES users(id)
);

CREATE INDEX IF NOT EXISTS idx_messages_room_created ON messages(room, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_rooms_room_id ON rooms(room_id);
CREATE INDEX IF NOT EXISTS idx_room_members_room ON room_members(room_id);
CREATE INDEX IF NOT EXISTS idx_room_members_user ON room_members(user_id);
"""

def encrypt_for_display(text: str) -> str:
    """
    Metni anonim görüntüleme için şifrele
    Format: ilk 2 karakter + *** + hash'in ilk 4 karakteri
    """
    if not text:
        return "***"
    
    hash_val = hashlib.sha256(f"{ENCRYPTION_KEY}:{text}".encode()).hexdigest()[:6]
    
    if len(text) <= 3:
        return f"***{hash_val}"
    
    return f"{text[:2]}***{hash_val}"


def hash_text(text: str) -> str:
    """Metin için tek yönlü hash oluştur"""
    return hashlib.sha256(f"{ENCRYPTION_KEY}:{text}".encode()).hexdigest()


def generate_room_id() -> str:
    """Benzersiz oda ID'si oluştur"""
    return secrets.token_urlsafe(12)

async def init_db(conn: aiosqlite.Connection) -> None:
    await conn.executescript(DB_SCHEMA)
    await conn.commit()
    
    # Eski veritabanı için migration - password_hash kolonu ekle
    try:
        await conn.execute("SELECT password_hash FROM users LIMIT 1")
    except Exception:
        try:
            await conn.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
            await conn.commit()
        except Exception:
            pass  # Kolon zaten var

async def get_or_create_user(conn: aiosqlite.Connection, username: str, password: str | None = None) -> int:
    """Kullanıcı getir veya oluştur (geriye uyumlu)"""
    cur = await conn.execute("SELECT id FROM users WHERE username = ?", (username,))
    row = await cur.fetchone()
    if row:
        return int(row[0])
    now = datetime.utcnow().isoformat()
    password_hash = hash_password(password) if password else None
    cur = await conn.execute(
        "INSERT INTO users(username, password_hash, created_at) VALUES(?, ?, ?)",
        (username, password_hash, now)
    )
    await conn.commit()
    return int(cur.lastrowid)


async def register_user(conn: aiosqlite.Connection, username: str, password: str) -> int | None:
    """
    Yeni kullanıcı kaydı (şifre zorunlu, min 15 karakter)
    
    Returns:
        user_id veya None (kullanıcı zaten varsa veya şifre zayıfsa)
    """
    # Şifre uzunluk kontrolü
    if len(password) < 15:
        return None
    
    cur = await conn.execute("SELECT id FROM users WHERE username = ?", (username,))
    if await cur.fetchone():
        return None  # Kullanıcı zaten var
    
    now = datetime.utcnow().isoformat()
    password_hash = hash_password(password)
    username_hash = hash_text(username)  # Anonim görüntüleme için hash
    
    cur = await conn.execute(
        "INSERT INTO users(username, username_hash, password_hash, created_at) VALUES(?, ?, ?, ?)",
        (username, username_hash, password_hash, now)
    )
    await conn.commit()
    return int(cur.lastrowid)


async def authenticate_user(conn: aiosqlite.Connection, username: str, password: str) -> int | None:
    """
    Kullanıcı kimlik doğrulama
    
    Returns:
        user_id veya None (başarısızsa)
    """
    cur = await conn.execute(
        "SELECT id, password_hash FROM users WHERE username = ?",
        (username,)
    )
    row = await cur.fetchone()
    if not row:
        return None
    
    user_id, password_hash = row
    
    # Şifre hash'i yoksa (eski kullanıcı), doğrudan kabul et
    if password_hash is None:
        return int(user_id)
    
    # Şifre doğrula
    if verify_password(password, password_hash):
        return int(user_id)
    
    return None


async def update_password(conn: aiosqlite.Connection, user_id: int, new_password: str) -> bool:
    """Kullanıcı şifresini güncelle"""
    password_hash = hash_password(new_password)
    cur = await conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (password_hash, user_id)
    )
    await conn.commit()
    return cur.rowcount > 0

async def create_session(conn: aiosqlite.Connection, user_id: int) -> str:
    """Yeni oturum oluştur ve güvenli token döndür"""
    now = datetime.utcnow().isoformat()
    session_token = generate_session_token()
    cur = await conn.execute(
        "INSERT INTO sessions(user_id, created_at) VALUES(?, ?)",
        (user_id, now)
    )
    await conn.commit()
    # Session ID + token kombinasyonu
    return f"{cur.lastrowid}:{session_token}"


# ═══════════════════════════════════════════════════════════════════════════════
# Password Hashing Functions (bcrypt)
# ═══════════════════════════════════════════════════════════════════════════════

def hash_password(password: str) -> str:
    """
    Şifreyi bcrypt ile hash'le
    
    Args:
        password: Düz metin şifre
        
    Returns:
        bcrypt hash string
    """
    salt = bcrypt.gensalt(rounds=12)  # OWASP önerisi: 10-12 rounds
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def verify_password(password: str, password_hash: str) -> bool:
    """
    Şifreyi hash ile doğrula
    
    Args:
        password: Düz metin şifre
        password_hash: bcrypt hash
        
    Returns:
        True eğer şifre doğruysa
    """
    try:
        return bcrypt.checkpw(
            password.encode('utf-8'),
            password_hash.encode('utf-8')
        )
    except Exception:
        return False


def generate_session_token(length: int = 32) -> str:
    """Güvenli rastgele session token oluştur"""
    return secrets.token_urlsafe(length)

async def store_room_message(conn: aiosqlite.Connection, room: str, from_user_id: int, content: str) -> int:
    now = datetime.utcnow().isoformat()
    cur = await conn.execute(
        "INSERT INTO messages(room, from_user_id, content, created_at) VALUES(?, ?, ?, ?)",
        (room, from_user_id, content, now),
    )
    await conn.commit()
    return int(cur.lastrowid)

async def get_recent_room_messages(conn: aiosqlite.Connection, room: str, limit: int = 20) -> list[tuple[str, str, str]]:
    sql = (
        "SELECT u.username, m.content, m.created_at FROM messages m "
        "JOIN users u ON u.id = m.from_user_id "
        "WHERE m.room = ? ORDER BY m.created_at DESC LIMIT ?"
    )
    cur = await conn.execute(sql, (room, limit))
    rows = await cur.fetchall()
    # return newest-first; caller may reverse
    return [(str(r[0]), str(r[1]), str(r[2])) for r in rows]


# ═══════════════════════════════════════════════════════════════════════════════
# Room Management Functions (Kalıcı Oda Yönetimi)
# ═══════════════════════════════════════════════════════════════════════════════

async def create_room(
    conn: aiosqlite.Connection,
    name: str,
    owner_id: int,
    password: str,
    port: int,
    is_private: bool = True
) -> dict | None:
    """
    Yeni kalıcı oda oluştur
    
    Returns:
        Oda bilgileri veya None (başarısızsa)
    """
    # Şifre kontrolü (min 15 karakter)
    if len(password) < 15:
        return None
    
    room_id = generate_room_id()
    name_hash = hash_text(name)
    password_hash = hash_password(password)
    now = datetime.utcnow().isoformat()
    
    try:
        cur = await conn.execute(
            """INSERT INTO rooms(room_id, name, name_hash, owner_id, password_hash, port, is_private, created_at)
               VALUES(?, ?, ?, ?, ?, ?, ?, ?)""",
            (room_id, name, name_hash, owner_id, password_hash, port, 1 if is_private else 0, now)
        )
        await conn.commit()
        
        # Sahibi otomatik üye yap
        await add_room_member(conn, room_id, owner_id, role='owner')
        
        return {
            "room_id": room_id,
            "name": name,
            "owner_id": owner_id,
            "port": port,
            "is_private": is_private
        }
    except Exception as e:
        print(f"Oda oluşturma hatası: {e}")
        return None


async def get_room(conn: aiosqlite.Connection, room_id: str) -> dict | None:
    """Oda bilgilerini getir"""
    cur = await conn.execute(
        "SELECT room_id, name, owner_id, password_hash, port, is_private, created_at FROM rooms WHERE room_id = ? AND is_deleted = 0",
        (room_id,)
    )
    row = await cur.fetchone()
    if not row:
        return None
    
    return {
        "room_id": row[0],
        "name": row[1],
        "owner_id": row[2],
        "has_password": row[3] is not None,
        "port": row[4],
        "is_private": bool(row[5]),
        "created_at": row[6]
    }


async def get_room_by_name(conn: aiosqlite.Connection, name: str) -> dict | None:
    """İsme göre oda bul"""
    cur = await conn.execute(
        "SELECT room_id, name, owner_id, password_hash, port, is_private, created_at FROM rooms WHERE name = ? AND is_deleted = 0",
        (name,)
    )
    row = await cur.fetchone()
    if not row:
        return None
    
    return {
        "room_id": row[0],
        "name": row[1],
        "owner_id": row[2],
        "has_password": row[3] is not None,
        "port": row[4],
        "is_private": bool(row[5]),
        "created_at": row[6]
    }


async def delete_room(conn: aiosqlite.Connection, room_id: str, user_id: int) -> bool:
    """
    Odayı sil (sadece sahip silebilir)
    
    Returns:
        True if successful
    """
    # Sahiplik kontrolü
    cur = await conn.execute(
        "SELECT owner_id FROM rooms WHERE room_id = ? AND is_deleted = 0",
        (room_id,)
    )
    row = await cur.fetchone()
    if not row or row[0] != user_id:
        return False
    
    # Soft delete
    now = datetime.utcnow().isoformat()
    await conn.execute(
        "UPDATE rooms SET is_deleted = 1, updated_at = ? WHERE room_id = ?",
        (now, room_id)
    )
    await conn.commit()
    return True


async def verify_room_password(conn: aiosqlite.Connection, room_id: str, password: str) -> bool:
    """Oda şifresini doğrula"""
    cur = await conn.execute(
        "SELECT password_hash FROM rooms WHERE room_id = ? AND is_deleted = 0",
        (room_id,)
    )
    row = await cur.fetchone()
    if not row or not row[0]:
        return False
    
    return verify_password(password, row[0])


async def add_room_member(conn: aiosqlite.Connection, room_id: str, user_id: int, role: str = 'member') -> bool:
    """Odaya üye ekle"""
    now = datetime.utcnow().isoformat()
    try:
        await conn.execute(
            "INSERT OR REPLACE INTO room_members(room_id, user_id, role, joined_at) VALUES(?, ?, ?, ?)",
            (room_id, user_id, role, now)
        )
        await conn.commit()
        return True
    except:
        return False


async def remove_room_member(conn: aiosqlite.Connection, room_id: str, user_id: int) -> bool:
    """Odadan üye çıkar"""
    cur = await conn.execute(
        "DELETE FROM room_members WHERE room_id = ? AND user_id = ?",
        (room_id, user_id)
    )
    await conn.commit()
    return cur.rowcount > 0


async def is_room_member(conn: aiosqlite.Connection, room_id: str, user_id: int) -> bool:
    """Kullanıcı oda üyesi mi?"""
    cur = await conn.execute(
        "SELECT 1 FROM room_members WHERE room_id = ? AND user_id = ? AND is_banned = 0",
        (room_id, user_id)
    )
    return await cur.fetchone() is not None


async def get_user_rooms(conn: aiosqlite.Connection, user_id: int) -> List[dict]:
    """Kullanıcının üye olduğu odaları getir"""
    cur = await conn.execute(
        """SELECT r.room_id, r.name, r.port, r.owner_id, rm.role 
           FROM rooms r
           JOIN room_members rm ON r.room_id = rm.room_id
           WHERE rm.user_id = ? AND r.is_deleted = 0 AND rm.is_banned = 0""",
        (user_id,)
    )
    rows = await cur.fetchall()
    return [
        {
            "room_id": r[0],
            "name": r[1],
            "port": r[2],
            "owner_id": r[3],
            "role": r[4],
            "is_member": True
        }
        for r in rows
    ]


async def get_all_rooms(conn: aiosqlite.Connection, user_id: int | None = None) -> List[dict]:
    """
    Tüm aktif odaları getir
    Üye olunmayan odaların ismi ve portu gizli
    """
    cur = await conn.execute(
        "SELECT room_id, name, port, owner_id FROM rooms WHERE is_deleted = 0"
    )
    rows = await cur.fetchall()
    
    # Kullanıcının üye olduğu odaları bul
    user_room_ids = set()
    if user_id:
        member_cur = await conn.execute(
            "SELECT room_id FROM room_members WHERE user_id = ? AND is_banned = 0",
            (user_id,)
        )
        user_room_ids = {r[0] for r in await member_cur.fetchall()}
    
    result = []
    for r in rows:
        room_id, name, port, owner_id = r
        is_member = room_id in user_room_ids
        
        if is_member:
            # Üye - tüm bilgileri göster
            result.append({
                "room_id": room_id,
                "name": name,
                "port": port,
                "owner_id": owner_id,
                "is_member": True,
                "encrypted_name": None
            })
        else:
            # Üye değil - şifreli göster, port gizle
            result.append({
                "room_id": room_id,
                "name": None,  # Gizli
                "port": None,  # Gizli
                "owner_id": None,  # Gizli
                "is_member": False,
                "encrypted_name": encrypt_for_display(name)
            })
    
    return result


async def update_room_port(conn: aiosqlite.Connection, room_id: str, new_port: int) -> bool:
    """Oda portunu güncelle"""
    now = datetime.utcnow().isoformat()
    cur = await conn.execute(
        "UPDATE rooms SET port = ?, updated_at = ? WHERE room_id = ? AND is_deleted = 0",
        (new_port, now, room_id)
    )
    await conn.commit()
    return cur.rowcount > 0


async def update_room_password(conn: aiosqlite.Connection, room_id: str, new_password: str) -> bool:
    """Oda şifresini güncelle"""
    if len(new_password) < 15:
        return False
    
    now = datetime.utcnow().isoformat()
    password_hash = hash_password(new_password)
    cur = await conn.execute(
        "UPDATE rooms SET password_hash = ?, updated_at = ? WHERE room_id = ? AND is_deleted = 0",
        (password_hash, now, room_id)
    )
    await conn.commit()
    return cur.rowcount > 0


async def get_user_display_name(conn: aiosqlite.Connection, user_id: int) -> str:
    """Kullanıcı adını şifreli olarak getir (admin panel için)"""
    cur = await conn.execute(
        "SELECT username FROM users WHERE id = ?",
        (user_id,)
    )
    row = await cur.fetchone()
    if not row:
        return "***"
    
    return encrypt_for_display(row[0])


async def get_all_users_encrypted(conn: aiosqlite.Connection) -> List[dict]:
    """Tüm kullanıcıları şifreli olarak getir (admin panel için)"""
    cur = await conn.execute(
        "SELECT id, username, created_at FROM users WHERE is_active = 1"
    )
    rows = await cur.fetchall()
    
    return [
        {
            "id": r[0],
            "username_encrypted": encrypt_for_display(r[1]),
            "created_at": r[2]
        }
        for r in rows
    ]
