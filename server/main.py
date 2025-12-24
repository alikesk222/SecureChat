import asyncio
import os
import ssl
from typing import Set, Tuple, Optional
import argparse
import aiosqlite

from common.framing import read_message, write_message
from server.auth_db import init_db, get_or_create_user, create_session, store_room_message, get_recent_room_messages
from encryption.crypto_handler import CryptoHandler, RoomCryptoManager

# Loglama ve güvenlik modülleri
try:
    from utils.logger import setup_logger, security_log, connection_log
    from security.anomaly_detector import AnomalyDetector, RateLimiter
    LOGGING_ENABLED = True
except ImportError:
    LOGGING_ENABLED = False
    print("[!] Loglama modülleri yüklenemedi, basit mod aktif")


class ChatServer:
    def __init__(self, host: str, port: int, use_tls: bool = False, certfile: str | None = None, keyfile: str | None = None, db_path: str | None = None):
        self.host = host
        self.port = port
        self.use_tls = use_tls
        self.certfile = certfile
        self.keyfile = keyfile
        self.clients: Set[asyncio.StreamWriter] = set()
        self.usernames: dict[asyncio.StreamWriter, str] = {}
        self.user_ids: dict[asyncio.StreamWriter, int] = {}
        self.db_path = db_path or os.getenv("CHAT_DB", "chat.db")
        self.db: aiosqlite.Connection | None = None
        # Room management
        self.rooms: dict[str, set[asyncio.StreamWriter]] = {}
        self.user_rooms: dict[asyncio.StreamWriter, set[str]] = {}
        # Rate limiting
        self.msg_timestamps: dict[asyncio.StreamWriter, list[float]] = {}
        self.auth_attempts: dict[str, list[float]] = {}
        # IDS: protocol error counters
        self.err_timestamps: dict[asyncio.StreamWriter, list[float]] = {}
        self.msg_rate_limit: tuple[int, float] = (5, 2.0)  # limit per window
        # E2E Encryption
        self.client_crypto: dict[asyncio.StreamWriter, CryptoHandler] = {}
        self.room_crypto = RoomCryptoManager()
        # Oda şifreleri
        self.room_passwords: dict[str, str] = {}  # room_name -> password_hash

    def _ssl_context(self) -> ssl.SSLContext | None:
        if not self.use_tls:
            return None
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        if not (self.certfile and self.keyfile):
            raise RuntimeError("TLS etkin fakat sertifika/key belirtilmedi")
        ctx.load_cert_chain(certfile=self.certfile, keyfile=self.keyfile)
        ctx.options |= ssl.OP_NO_TLSv1 | ssl.OP_NO_TLSv1_1
        if hasattr(ssl, "TLSVersion"):
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        return ctx

    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.clients.add(writer)
        addr = writer.get_extra_info("peername")
        try:
            while True:
                try:
                    msg = await read_message(reader)
                except asyncio.IncompleteReadError:
                    break
                except Exception:
                    break

                mtype = msg.get("type")
                # Require authentication first
                if writer not in self.usernames:
                    if mtype == "crypto.handshake":
                        # E2E şifreleme el sıkışması - public key gönder
                        crypto = CryptoHandler()
                        self.client_crypto[writer] = crypto
                        await write_message(writer, {
                            "type": "crypto.pubkey",
                            "public_key": crypto.get_public_key_b64()
                        })
                        continue
                    elif mtype == "crypto.session":
                        # Client'tan şifreli session key al
                        encrypted_key = msg.get("session_key", "")
                        crypto = self.client_crypto.get(writer)
                        if crypto and crypto.accept_session(encrypted_key):
                            await write_message(writer, {"type": "crypto.ready"})
                        else:
                            await write_message(writer, {"type": "error", "error": "ERR_CRYPTO"})
                        continue
                    elif mtype == "auth.login":
                        username = str(msg.get("username", "")).strip()
                        if not username:
                            await write_message(writer, {"type": "error", "error": "ERR_AUTH"})
                            continue
                        # Throttle abusive auth attempts per IP
                        if not await self._allow_auth(writer):
                            await write_message(writer, {"type": "error", "error": "ERR_RATE_LIMIT"})
                            continue
                        assert self.db is not None
                        user_id = await get_or_create_user(self.db, username)
                        session_id = await create_session(self.db, user_id)
                        self.usernames[writer] = username
                        self.user_ids[writer] = user_id
                        # Initialize room set
                        self.user_rooms[writer] = set()
                        # Auto-join default room
                        await self._join_room(writer, "general")
                        # E2E şifreleme durumunu bildir
                        crypto = self.client_crypto.get(writer)
                        is_encrypted = crypto is not None and crypto.is_session_established()
                        await write_message(writer, {
                            "type": "auth.ok",
                            "username": username,
                            "user_id": user_id,
                            "session_id": session_id,
                            "encrypted": is_encrypted
                        })
                        continue
                    else:
                        await write_message(writer, {"type": "error", "error": "ERR_AUTH"})
                        continue

                if mtype == "message.public":
                    # Backward compatibility: broadcast to all
                    sender = self.usernames.get(writer, "?")
                    if not self._allow_message(writer):
                        await write_message(writer, {"type": "error", "error": "ERR_RATE_LIMIT"})
                        continue
                    await self.broadcast({
                        "type": "message.public",
                        "from": sender,
                        "payload": msg.get("payload")
                    }, exclude=writer)
                elif mtype == "room.join":
                    room = str(msg.get("room", "")).strip()
                    password = msg.get("password", "")
                    if not room:
                        await write_message(writer, {"type": "error", "error": "ERR_FORMAT"})
                        continue
                    # Oda şifresi kontrolü
                    if room in self.room_passwords:
                        if not password or not self._verify_room_password(room, password):
                            await write_message(writer, {"type": "error", "error": "ERR_ROOM_PASSWORD"})
                            continue
                    added = await self._join_room(writer, room)
                    await write_message(writer, {"type": "room.ok", "room": room})
                    # Send recent history only if this is a fresh join
                    if added:
                        assert self.db is not None
                        items = await get_recent_room_messages(self.db, room, limit=20)
                        # items: list of (username, content, ts) newest-first
                        items.reverse()
                        await write_message(writer, {"type": "history.room", "room": room, "items": [
                            {"from": u, "payload": c, "ts": t} for (u, c, t) in items
                        ]})
                elif mtype == "room.leave":
                    room = str(msg.get("room", "")).strip()
                    if not room:
                        await write_message(writer, {"type": "error", "error": "ERR_FORMAT"})
                        continue
                    await self._leave_room(writer, room)
                    await write_message(writer, {"type": "room.ok", "room": room, "left": True})
                elif mtype == "room.list":
                    rooms = [
                        {
                            "name": r, 
                            "count": len(m),
                            "has_password": r in self.room_passwords
                        } 
                        for r, m in self.rooms.items()
                    ]
                    await write_message(writer, {"type": "room.list", "rooms": rooms})
                elif mtype == "room.create":
                    # Oda oluştur (isteğe bağlı şifre ile)
                    room = str(msg.get("room", "")).strip()
                    password = msg.get("password", "")
                    if not room:
                        await write_message(writer, {"type": "error", "error": "ERR_FORMAT"})
                        continue
                    # Oda zaten varsa hata
                    if room in self.rooms and len(self.rooms[room]) > 0:
                        await write_message(writer, {"type": "error", "error": "ERR_ROOM_EXISTS"})
                        continue
                    # Oda oluştur
                    self.rooms.setdefault(room, set())
                    if password:
                        self._set_room_password(room, password)
                    # Oluşturanı odaya ekle
                    await self._join_room(writer, room)
                    await write_message(writer, {"type": "room.created", "room": room, "has_password": bool(password)})
                elif mtype == "message.room":
                    room = str(msg.get("room", "")).strip()
                    if not room:
                        await write_message(writer, {"type": "error", "error": "ERR_FORMAT"})
                        continue
                    if room not in self.user_rooms.get(writer, set()):
                        await write_message(writer, {"type": "error", "error": "ERR_FORBIDDEN"})
                        continue
                    if not self._allow_message(writer):
                        await write_message(writer, {"type": "error", "error": "ERR_RATE_LIMIT"})
                        continue
                    sender = self.usernames.get(writer, "?")
                    payload = msg.get("payload", "")
                    is_encrypted = msg.get("encrypted", False)
                    
                    # Mesajı diğer kullanıcılara ilet (şifreli olarak)
                    await self.broadcast_room(room, {
                        "type": "message.room",
                        "room": room,
                        "from": sender,
                        "payload": payload,
                        "encrypted": is_encrypted
                    }, exclude=writer)
                    
                    # Store in history (şifreli mesajları da kaydet)
                    try:
                        assert self.db is not None
                        uid = self.user_ids.get(writer)
                        if uid is not None:
                            await store_room_message(self.db, room, uid, str(payload))
                    except Exception:
                        pass
                elif mtype == "crypto.room_key":
                    # Oda anahtarı paylaşımı
                    room = str(msg.get("room", "")).strip()
                    room_key = msg.get("room_key", "")
                    if room and room_key:
                        # Oda anahtarını kaydet ve diğer üyelere dağıt
                        if not self.room_crypto.has_room_key(room):
                            self.room_crypto.set_room_key(room, room_key)
                        # Odadaki diğer kullanıcılara anahtarı gönder
                        await self.broadcast_room(room, {
                            "type": "crypto.room_key",
                            "room": room,
                            "room_key": room_key
                        }, exclude=writer)
                elif mtype == "presence.get":
                    room = str(msg.get("room", "")).strip()
                    if not room:
                        await write_message(writer, {"type": "error", "error": "ERR_FORMAT"})
                        continue
                    # Only allow presence query for rooms the user is in
                    if room not in self.user_rooms.get(writer, set()):
                        await write_message(writer, {"type": "error", "error": "ERR_FORBIDDEN"})
                        continue
                    users = self._room_usernames(room)
                    await write_message(writer, {"type": "presence.list", "room": room, "users": users})
                elif mtype == "admin.kick":
                    # naive admin: only allow if username == 'admin'
                    if self.usernames.get(writer) != "admin":
                        await write_message(writer, {"type": "error", "error": "ERR_FORBIDDEN"})
                        continue
                    target = str(msg.get("username", "")).strip()
                    room = str(msg.get("room", "")).strip()
                    await self._admin_kick(target, room or None)
                    await write_message(writer, {"type": "admin.ok", "action": "kick", "username": target, "room": room or "*"})
                elif mtype == "admin.rate":
                    if self.usernames.get(writer) != "admin":
                        await write_message(writer, {"type": "error", "error": "ERR_FORBIDDEN"})
                        continue
                    try:
                        limit = int(msg.get("limit"))
                        window = float(msg.get("window"))
                        self.msg_rate_limit = (max(1, limit), max(0.5, window))
                        await write_message(writer, {"type": "admin.ok", "action": "rate", "limit": self.msg_rate_limit[0], "window": self.msg_rate_limit[1]})
                    except Exception:
                        await write_message(writer, {"type": "error", "error": "ERR_FORMAT"})
                else:
                    await write_message(writer, {"type": "error", "error": "ERR_FORMAT"})
                    if not self._ids_track_error(writer):
                        # too many errors, disconnect
                        break
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
            self.clients.discard(writer)
            self.usernames.pop(writer, None)
            self.user_ids.pop(writer, None)
            self.client_crypto.pop(writer, None)  # Crypto session temizle
            # Leave all rooms
            for room in list(self.user_rooms.get(writer, set())):
                await self._leave_room(writer, room, notify=True)
            self.user_rooms.pop(writer, None)

    async def broadcast(self, obj, exclude: asyncio.StreamWriter | None):
        dead: list[asyncio.StreamWriter] = []
        for w in list(self.clients):
            if exclude is not None and w is exclude:
                continue
            try:
                await write_message(w, obj)
            except Exception:
                dead.append(w)
        for w in dead:
            try:
                w.close()
                await w.wait_closed()
            except Exception:
                pass
            self.clients.discard(w)

    async def start(self):
        # Initialize database
        self.db = await aiosqlite.connect(self.db_path)
        await init_db(self.db)

        ssl_ctx = self._ssl_context()
        server = await asyncio.start_server(self.handle_client, self.host, self.port, ssl=ssl_ctx)
        addrs = ", ".join(str(sock.getsockname()) for sock in server.sockets or [])
        async with server:
            await server.serve_forever()

    async def _join_room(self, writer: asyncio.StreamWriter, room: str) -> bool:
        members = self.rooms.setdefault(room, set())
        if writer in members:
            return False
        members.add(writer)
        self.user_rooms.setdefault(writer, set()).add(room)
        # notify others in room
        sender = self.usernames.get(writer, "?")
        await self.broadcast_room(room, {"type": "system.join", "room": room, "username": sender}, exclude=writer)
        return True

    async def _leave_room(self, writer: asyncio.StreamWriter, room: str, notify: bool = False):
        members = self.rooms.get(room)
        if not members:
            return
        if writer in members:
            members.remove(writer)
            self.user_rooms.get(writer, set()).discard(room)
            if notify:
                sender = self.usernames.get(writer, "?")
                await self.broadcast_room(room, {"type": "system.leave", "room": room, "username": sender}, exclude=writer)
            if not members:
                # cleanup empty room
                self.rooms.pop(room, None)

    async def broadcast_room(self, room: str, obj, exclude: asyncio.StreamWriter | None):
        members = self.rooms.get(room, set())
        dead: list[asyncio.StreamWriter] = []
        for w in list(members):
            if exclude is not None and w is exclude:
                continue
            try:
                await write_message(w, obj)
            except Exception:
                dead.append(w)
        for w in dead:
            try:
                w.close()
                await w.wait_closed()
            except Exception:
                pass
            members.discard(w)

    def _room_usernames(self, room: str) -> list[str]:
        members = self.rooms.get(room, set())
        return [self.usernames.get(w, "?") for w in members]

    def _set_room_password(self, room: str, password: str):
        """Oda şifresi ayarla (hash'li)"""
        from server.auth_db import hash_password
        self.room_passwords[room] = hash_password(password)

    def _verify_room_password(self, room: str, password: str) -> bool:
        """Oda şifresini doğrula"""
        from server.auth_db import verify_password
        stored_hash = self.room_passwords.get(room)
        if not stored_hash:
            return True  # Şifre yoksa izin ver
        return verify_password(password, stored_hash)

    def _allow_message(self, writer: asyncio.StreamWriter) -> bool:
        import time
        now = time.time()
        limit, window = self.msg_rate_limit
        arr = self.msg_timestamps.setdefault(writer, [])
        # purge old
        arr[:] = [t for t in arr if now - t <= window]
        if len(arr) >= limit:
            return False
        arr.append(now)
        return True

    async def _allow_auth(self, writer: asyncio.StreamWriter) -> bool:
        import time, asyncio as aio
        now = time.time()
        peer = writer.get_extra_info("peername")
        ip = str((peer[0] if isinstance(peer, tuple) else peer))
        arr = self.auth_attempts.setdefault(ip, [])
        arr[:] = [t for t in arr if now - t <= 60.0]
        if len(arr) >= 10:
            # delay response to slow brute-force
            await aio.sleep(1.0)
            return False
        arr.append(now)
        return True

    async def _admin_kick(self, target_username: str, room: str | None):
        # find writers to kick
        to_kick: list[asyncio.StreamWriter] = []
        if room:
            members = self.rooms.get(room, set())
            for w in list(members):
                if self.usernames.get(w) == target_username:
                    to_kick.append(w)
        else:
            for w, name in list(self.usernames.items()):
                if name == target_username:
                    to_kick.append(w)
        for w in to_kick:
            try:
                await write_message(w, {"type": "system", "message": "You have been kicked by admin."})
            except Exception:
                pass
            try:
                w.close()
                await w.wait_closed()
            except Exception:
                pass

    def _ids_track_error(self, writer: asyncio.StreamWriter) -> bool:
        import time
        now = time.time()
        arr = self.err_timestamps.setdefault(writer, [])
        arr[:] = [t for t in arr if now - t <= 10.0]
        arr.append(now)
        # allow up to 8 errors per 10s
        return len(arr) <= 8


async def main():
    parser = argparse.ArgumentParser(description="Secure TCP Chat Server")
    parser.add_argument("--host", default=os.getenv("CHAT_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("CHAT_PORT", "8765")))
    parser.add_argument("--tls", action="store_true", default=os.getenv("CHAT_TLS", "false").lower() in {"1", "true", "yes"})
    parser.add_argument("--cert", default=os.getenv("CHAT_TLS_CERT"))
    parser.add_argument("--key", default=os.getenv("CHAT_TLS_KEY"))
    args = parser.parse_args()

    host = args.host
    port = args.port
    use_tls = args.tls
    certfile = args.cert
    keyfile = args.key
    srv = ChatServer(host, port, use_tls=use_tls, certfile=certfile, keyfile=keyfile)
    await srv.start()


if __name__ == "__main__":
    asyncio.run(main())
