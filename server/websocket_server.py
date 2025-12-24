"""
WebSocket Server - Dışarıdan erişim için
Web tarayıcı üzerinden chat'e katılım sağlar
Admin yönetim paneli desteği ile
"""

import asyncio
import json
import os
from typing import Set, Dict, Any, Optional
from datetime import datetime

try:
    import websockets
    from websockets.server import serve, WebSocketServerProtocol
    WEBSOCKETS_AVAILABLE = True
except ImportError:
    WEBSOCKETS_AVAILABLE = False
    print("[!] websockets modülü yüklü değil. pip install websockets")

import aiosqlite
from server.auth_db import init_db, get_or_create_user, create_session, store_room_message, get_recent_room_messages, hash_password, verify_password
from server.admin_manager import AdminManager, PasswordAnalyzer, SecurityLevel


class WebSocketChatServer:
    """WebSocket tabanlı chat sunucusu"""
    
    def __init__(self, host: str = "0.0.0.0", port: int = 8766, db_path: str = "chat.db", admin_password: str = "admin123"):
        self.host = host
        self.port = port
        self.db_path = db_path
        self.db: Optional[aiosqlite.Connection] = None
        
        # Client yönetimi
        self.clients: Set[WebSocketServerProtocol] = set()
        self.usernames: Dict[WebSocketServerProtocol, str] = {}
        self.user_ids: Dict[WebSocketServerProtocol, int] = {}
        
        # Oda yönetimi
        self.rooms: Dict[str, Set[WebSocketServerProtocol]] = {}
        self.user_rooms: Dict[WebSocketServerProtocol, Set[str]] = {}
        self.room_passwords: Dict[str, str] = {}
        self.room_passwords_plain: Dict[str, str] = {}  # Güvenlik analizi için
        self.room_owners: Dict[str, str] = {}  # room_name -> owner_username
        self.room_ports: Dict[str, int] = {}   # room_name -> port
        
        # Rate limiting
        self.msg_timestamps: Dict[WebSocketServerProtocol, list] = {}
        self.msg_rate_limit = (10, 5.0)  # 5 saniyede 10 mesaj
        
        # Admin yönetimi
        self.admin_manager = AdminManager(self)
        self.admin_manager.set_admin_password(admin_password)
        
        # Başarısız giriş izleme
        self.failed_room_logins: Dict[str, Dict[str, int]] = {}  # room -> {ip: count}
        
        # Aktif kullanıcı takibi (çoklu giriş engeli için)
        self.active_users: Dict[int, Dict] = {}  # user_id -> {ws, ip, login_time}

    
    async def handle_client(self, websocket: WebSocketServerProtocol):
        """WebSocket client bağlantısını yönet"""
        self.clients.add(websocket)
        addr = websocket.remote_address
        print(f"[+] WebSocket bağlantısı: {addr}")
        
        try:
            async for message in websocket:
                try:
                    msg = json.loads(message)
                    await self._process_message(websocket, msg)
                except json.JSONDecodeError:
                    await self._send(websocket, {"type": "error", "error": "ERR_FORMAT"})
                except Exception as e:
                    print(f"[!] Mesaj işleme hatası: {e}")
                    await self._send(websocket, {"type": "error", "error": str(e)})
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            await self._cleanup_client(websocket)
            print(f"[-] WebSocket bağlantısı kapandı: {addr}")
    
    async def _process_message(self, ws: WebSocketServerProtocol, msg: Dict[str, Any]):
        """Gelen mesajı işle"""
        mtype = msg.get("type", "")
        
        # Admin mesajları (auth gerektirmez)
        if mtype.startswith("admin."):
            await self._process_admin_message(ws, msg)
            return
        
        # Auth kontrolü
        if ws not in self.usernames:
            # Kayıt
            if mtype == "auth.register":
                username = str(msg.get("username", "")).strip()
                password = str(msg.get("password", ""))
                
                if not username or not password:
                    await self._send(ws, {"type": "auth.error", "error": "Kullanıcı adı ve şifre gerekli"})
                    return
                
                if len(password) < 15:
                    await self._send(ws, {"type": "auth.error", "error": "Şifre en az 15 karakter olmalı"})
                    return
                
                assert self.db is not None
                from server.auth_db import register_user, encrypt_for_display
                user_id = await register_user(self.db, username, password)
                
                if user_id is None:
                    await self._send(ws, {"type": "auth.error", "error": "Kullanıcı adı zaten kullanımda veya şifre zayıf"})
                    return
                
                await self._send(ws, {"type": "auth.registered", "message": "Kayıt başarılı"})
                return
            
            # Giriş
            elif mtype == "auth.login":
                username = str(msg.get("username", "")).strip()
                password = str(msg.get("password", ""))
                
                if not username or not password:
                    await self._send(ws, {"type": "auth.error", "error": "Kullanıcı adı ve şifre gerekli"})
                    return
                
                assert self.db is not None
                from server.auth_db import authenticate_user, create_session, encrypt_for_display
                user_id = await authenticate_user(self.db, username, password)
                
                if user_id is None:
                    await self._send(ws, {"type": "auth.error", "error": "Geçersiz kullanıcı adı veya şifre"})
                    return
                
                # Çoklu IP girişi kontrolü
                current_ip = ws.remote_address[0] if ws.remote_address else "unknown"
                
                if user_id in self.active_users:
                    existing = self.active_users[user_id]
                    existing_ip = existing.get("ip", "")
                    
                    if existing_ip != current_ip:
                        await self._send(ws, {
                            "type": "auth.error", 
                            "error": f"Bu hesap zaten başka bir cihazdan ({existing_ip[:8]}...) giriş yapmış. Önce oradan çıkış yapın."
                        })
                        print(f"[SECURITY] Çoklu IP girişi engellendi: {username} - Mevcut: {existing_ip}, Yeni: {current_ip}")
                        return
                
                session_id = await create_session(self.db, user_id)
                
                self.usernames[ws] = username
                self.user_ids[ws] = user_id
                self.user_rooms[ws] = set()
                
                # Aktif kullanıcı olarak kaydet
                from datetime import datetime
                self.active_users[user_id] = {
                    "ws": ws,
                    "ip": current_ip,
                    "login_time": datetime.now().isoformat()
                }
                
                # Şifreli kullanıcı adı (anonim görüntüleme)
                username_display = encrypt_for_display(username)
                
                print(f"[AUTH] Giriş başarılı: {username} IP: {current_ip}")
                
                await self._send(ws, {
                    "type": "auth.ok",
                    "username": username,
                    "username_display": username_display,
                    "user_id": user_id,
                    "session_id": session_id
                })
                return
            
            # Çıkış
            elif mtype == "auth.logout":
                # Bu durumda ws zaten authenticated değil ama logout mesajı için işlem yap
                pass
            
            else:
                await self._send(ws, {"type": "error", "error": "ERR_AUTH"})
            return
        
        # Authenticated mesajlar
        if mtype == "room.join":
            room_id = str(msg.get("room_id", "")).strip()
            password = msg.get("password", "")
            
            if not room_id:
                await self._send(ws, {"type": "error", "error": "ERR_FORMAT"})
                return
            
            from server.auth_db import get_room, verify_room_password, add_room_member, is_room_member, encrypt_for_display
            
            # Oda bilgilerini al
            room_info = await get_room(self.db, room_id)
            if not room_info:
                await self._send(ws, {"type": "error", "error": "ERR_ROOM_NOT_FOUND"})
                return
            
            user_id = self.user_ids[ws]
            
            # Zaten üye mi?
            is_member = await is_room_member(self.db, room_id, user_id)
            
            if not is_member:
                # Şifre kontrolü (sadece yeni üyeler için)
                if room_info["has_password"]:
                    if not password:
                        await self._send(ws, {"type": "error", "error": "ERR_ROOM_PASSWORD"})
                        return
                    
                    if not await verify_room_password(self.db, room_id, password):
                        # Başarısız giriş denemesi - tehdit kaydı
                        source_ip = ws.remote_address[0] if ws.remote_address else "unknown"
                        room_name = room_info["name"]
                        self.admin_manager.record_failed_login(room_name, source_ip)
                        print(f"[SECURITY] Başarısız oda girişi: {room_name} IP: {source_ip}")
                        
                        await self._send(ws, {"type": "error", "error": "ERR_ROOM_PASSWORD"})
                        return
                
                # Üye olarak ekle
                await add_room_member(self.db, room_id, user_id)
            
            # Bellek içi oda yönetimi
            room_name = room_info["name"]
            self.rooms.setdefault(room_name, set())
            self.rooms[room_name].add(ws)
            self.user_rooms[ws].add(room_name)
            
            # Oda sahibi mi?
            is_owner = room_info["owner_id"] == user_id
            
            await self._send(ws, {
                "type": "room.joined",
                "room_id": room_id,
                "name": room_name,
                "port": room_info["port"],
                "is_owner": is_owner,
                "is_member": True
            })
            
            # Geçmiş mesajlar
            items = await get_recent_room_messages(self.db, room_name, limit=20)
            items.reverse()
            from server.auth_db import encrypt_for_display
            await self._send(ws, {
                "type": "history.room",
                "room_id": room_id,
                "items": [{"from_display": encrypt_for_display(u), "payload": c, "ts": t} for (u, c, t) in items]
            })
            
            # Diğer üyelere bildir
            for other_ws in self.rooms[room_name]:
                if other_ws != ws:
                    await self._send(other_ws, {
                        "type": "system.join",
                        "room_id": room_id,
                        "username_display": encrypt_for_display(self.usernames[ws])
                    })
        
        elif mtype == "room.create":
            name = str(msg.get("name", "")).strip()
            password = msg.get("password", "")
            
            if not name:
                await self._send(ws, {"type": "error", "error": "ERR_FORMAT"})
                return
            
            if not password or len(password) < 15:
                await self._send(ws, {"type": "error", "error": "ERR_WEAK_PASSWORD"})
                return
            
            from server.auth_db import create_room, get_room_by_name
            
            # İsim kontrolü
            existing = await get_room_by_name(self.db, name)
            if existing:
                await self._send(ws, {"type": "error", "error": "ERR_ROOM_EXISTS"})
                return
            
            user_id = self.user_ids[ws]
            port = self.admin_manager.find_available_port()
            
            room_data = await create_room(
                self.db,
                name=name,
                owner_id=user_id,
                password=password,
                port=port
            )
            
            if not room_data:
                await self._send(ws, {"type": "error", "error": "ERR_CREATE_FAILED"})
                return
            
            room_id = room_data["room_id"]
            
            # Bellek içi yapı
            self.rooms.setdefault(name, set())
            self.rooms[name].add(ws)
            self.user_rooms[ws].add(name)
            self.room_passwords[name] = True  # Şifreli
            self.room_owners[name] = self.usernames[ws]
            self.room_ports[name] = port
            
            # Admin manager'a kaydet
            self.admin_manager.register_room(
                room_name=name,
                owner=self.usernames[ws],
                port=port,
                has_password=True,
                password=password
            )
            
            await self._send(ws, {
                "type": "room.created",
                "room_id": room_id,
                "room": name,
                "port": port,
                "is_owner": True
            })
        
        elif mtype == "room.delete":
            room_id = str(msg.get("room_id", "")).strip()
            
            if not room_id:
                await self._send(ws, {"type": "error", "error": "ERR_FORMAT"})
                return
            
            from server.auth_db import delete_room, get_room
            
            user_id = self.user_ids[ws]
            room_info = await get_room(self.db, room_id)
            
            if not room_info:
                await self._send(ws, {"type": "error", "error": "ERR_ROOM_NOT_FOUND"})
                return
            
            if room_info["owner_id"] != user_id:
                await self._send(ws, {"type": "error", "error": "ERR_NOT_OWNER"})
                return
            
            success = await delete_room(self.db, room_id, user_id)
            
            if success:
                room_name = room_info["name"]
                # Bellek içi yapıyı temizle
                if room_name in self.rooms:
                    del self.rooms[room_name]
                if room_name in self.room_passwords:
                    del self.room_passwords[room_name]
                if room_name in self.room_owners:
                    del self.room_owners[room_name]
                
                await self._send(ws, {"type": "room.deleted", "room_id": room_id})
            else:
                await self._send(ws, {"type": "error", "error": "ERR_DELETE_FAILED"})
        
        elif mtype == "room.leave":
            # Odadan ayrıl (herkes yapabilir)
            room_id = str(msg.get("room_id", "")).strip()
            
            if not room_id:
                await self._send(ws, {"type": "error", "error": "ERR_FORMAT"})
                return
            
            from server.auth_db import get_room, remove_room_member, encrypt_for_display
            
            user_id = self.user_ids[ws]
            room_info = await get_room(self.db, room_id)
            
            if not room_info:
                await self._send(ws, {"type": "error", "error": "ERR_ROOM_NOT_FOUND"})
                return
            
            room_name = room_info["name"]
            
            # Oda sahibi ayrılamaz (odayı silmeli)
            if room_info["owner_id"] == user_id:
                await self._send(ws, {"type": "error", "error": "Oda sahibi ayrılamaz. Odayı silmelisiniz."})
                return
            
            # Veritabanından üyelikten çıkar
            await remove_room_member(self.db, room_id, user_id)
            
            # Bellek içi yapıyı güncelle
            if room_name in self.rooms:
                self.rooms[room_name].discard(ws)
            if ws in self.user_rooms:
                self.user_rooms[ws].discard(room_name)
            
            # Diğer üyelere bildir
            username_display = encrypt_for_display(self.usernames.get(ws, "?"))
            await self._broadcast_room(room_name, {
                "type": "system.leave",
                "room_id": room_id,
                "username_display": username_display
            })
            
            await self._send(ws, {"type": "room.left", "room_id": room_id, "name": room_name})
            print(f"[ROOM] Kullanıcı odadan ayrıldı: {self.usernames.get(ws)} -> {room_name}")
        
        elif mtype == "room.list":
            from server.auth_db import get_all_rooms
            user_id = self.user_ids[ws]
            rooms = await get_all_rooms(self.db, user_id)
            await self._send(ws, {"type": "room.list", "rooms": rooms})
        
        elif mtype == "room.settings":
            # Oda ayarlarını değiştir (sadece sahip yapabilir)
            room = str(msg.get("room", "")).strip()
            if not room:
                await self._send(ws, {"type": "error", "error": "ERR_FORMAT"})
                return
            
            # Sahiplik kontrolü
            owner = self.room_owners.get(room)
            current_user = self.usernames.get(ws, "")
            if owner != current_user:
                await self._send(ws, {"type": "error", "error": "ERR_NOT_OWNER"})
                return
            
            # Ayarları güncelle
            new_password = msg.get("password")
            new_port = msg.get("port")
            
            if new_password is not None:
                if new_password:
                    self._set_room_password(room, new_password)
                else:
                    self.room_passwords.pop(room, None)
            
            if new_port is not None:
                self.room_ports[room] = int(new_port)
            
            # Başarılı yanıt
            await self._send(ws, {
                "type": "room.settings.ok",
                "room": room,
                "has_password": room in self.room_passwords,
                "port": self.room_ports.get(room, 8766)
            })
            
            # Odadaki herkese bildir
            await self._broadcast_room(room, {
                "type": "room.updated",
                "room": room,
                "has_password": room in self.room_passwords,
                "port": self.room_ports.get(room, 8766)
            }, exclude=None)
        
        elif mtype == "room.info":
            # Oda bilgilerini getir
            room = str(msg.get("room", "")).strip()
            if room and room in self.rooms:
                current_user = self.usernames.get(ws, "")
                await self._send(ws, {
                    "type": "room.info",
                    "room": room,
                    "owner": self.room_owners.get(room, ""),
                    "port": self.room_ports.get(room, 8766),
                    "has_password": room in self.room_passwords,
                    "members": len(self.rooms.get(room, set())),
                    "is_owner": self.room_owners.get(room) == current_user
                })
        
        elif mtype == "message.room":
            room_id = msg.get("room_id")
            room = str(msg.get("room", "")).strip()
            payload = msg.get("payload", "")
            
            # room_id veya room ile çalış
            target_room = None
            if room_id:
                from server.auth_db import get_room
                room_info = await get_room(self.db, room_id)
                if room_info:
                    target_room = room_info["name"]
            elif room:
                target_room = room
            
            if not target_room:
                await self._send(ws, {"type": "error", "error": "ERR_FORMAT"})
                return
            
            if target_room not in self.user_rooms.get(ws, set()):
                await self._send(ws, {"type": "error", "error": "ERR_FORBIDDEN"})
                return
            
            if not self._allow_message(ws):
                await self._send(ws, {"type": "error", "error": "ERR_RATE_LIMIT"})
                return
            
            sender = self.usernames.get(ws, "?")
            from server.auth_db import encrypt_for_display
            sender_display = encrypt_for_display(sender)
            
            # Broadcast (şifreli kullanıcı adı ile)
            await self._broadcast_room(target_room, {
                "type": "message.room",
                "room_id": room_id,
                "room": target_room,
                "from": sender,
                "from_display": sender_display,
                "payload": payload
            }, exclude=ws)
            
            # Store
            try:
                uid = self.user_ids.get(ws)
                if uid is not None:
                    await store_room_message(self.db, target_room, uid, str(payload))
            except:
                pass
        
        elif mtype == "presence.get":
            room = str(msg.get("room", "")).strip()
            if room and room in self.user_rooms.get(ws, set()):
                users = self._room_usernames(room)
                await self._send(ws, {"type": "presence.list", "room": room, "users": users})
    
    async def _send(self, ws: WebSocketServerProtocol, msg: Dict[str, Any]):
        """Mesaj gönder"""
        try:
            await ws.send(json.dumps(msg, ensure_ascii=False))
        except:
            pass
    
    async def _join_room(self, ws: WebSocketServerProtocol, room: str) -> bool:
        """Odaya katıl"""
        members = self.rooms.setdefault(room, set())
        if ws in members:
            return False
        members.add(ws)
        self.user_rooms.setdefault(ws, set()).add(room)
        
        sender = self.usernames.get(ws, "?")
        await self._broadcast_room(room, {
            "type": "system.join",
            "room": room,
            "username": sender
        }, exclude=ws)
        return True
    
    async def _broadcast_room(self, room: str, msg: Dict[str, Any], exclude: Optional[WebSocketServerProtocol] = None):
        """Odadaki herkese mesaj gönder"""
        members = self.rooms.get(room, set())
        for ws in list(members):
            if exclude and ws is exclude:
                continue
            try:
                await ws.send(json.dumps(msg, ensure_ascii=False))
            except:
                members.discard(ws)
    
    async def _cleanup_client(self, ws: WebSocketServerProtocol):
        """Client temizliği"""
        self.clients.discard(ws)
        
        # Aktif kullanıcı kaydını temizle
        user_id = self.user_ids.get(ws)
        if user_id and user_id in self.active_users:
            if self.active_users[user_id].get("ws") == ws:
                del self.active_users[user_id]
                print(f"[AUTH] Kullanıcı çıkış yaptı: user_id={user_id}")
        
        self.usernames.pop(ws, None)
        self.user_ids.pop(ws, None)
        
        # Odalardan çık
        for room in list(self.user_rooms.get(ws, set())):
            members = self.rooms.get(room, set())
            members.discard(ws)
            if not members:
                self.rooms.pop(room, None)
        self.user_rooms.pop(ws, None)
    
    def _room_usernames(self, room: str) -> list:
        members = self.rooms.get(room, set())
        return [self.usernames.get(ws, "?") for ws in members]
    
    def _set_room_password(self, room: str, password: str):
        self.room_passwords[room] = hash_password(password)
    
    def _verify_room_password(self, room: str, password: str) -> bool:
        stored = self.room_passwords.get(room)
        if not stored:
            return True
        return verify_password(password, stored)
    
    def _allow_message(self, ws: WebSocketServerProtocol) -> bool:
        import time
        now = time.time()
        limit, window = self.msg_rate_limit
        arr = self.msg_timestamps.setdefault(ws, [])
        arr[:] = [t for t in arr if now - t <= window]
        if len(arr) >= limit:
            return False
        arr.append(now)
        return True
    
    async def _process_admin_message(self, ws: WebSocketServerProtocol, msg: Dict[str, Any]):
        """Admin mesajlarını işle"""
        mtype = msg.get("type", "")
        session = msg.get("session", "")
        
        # Admin login
        if mtype == "admin.login":
            password = msg.get("password", "")
            if self.admin_manager.verify_admin_password(password):
                session_id = self.admin_manager.create_admin_session()
                await self._send(ws, {
                    "type": "admin.ok",
                    "session_id": session_id
                })
                print(f"[ADMIN] Admin girişi başarılı: {ws.remote_address}")
            else:
                await self._send(ws, {
                    "type": "admin.error",
                    "error": "Geçersiz admin şifresi"
                })
                print(f"[ADMIN] Admin girişi başarısız: {ws.remote_address}")
            return
        
        # Session kontrolü (diğer admin işlemler için)
        if not self.admin_manager.validate_admin_session(session):
            await self._send(ws, {
                "type": "admin.error",
                "error": "Geçersiz admin oturumu"
            })
            return
        
        # Admin stats
        if mtype == "admin.get_stats":
            # Önce odaları senkronize et
            self._sync_rooms_to_admin()
            stats = self.admin_manager.get_dashboard_stats()
            await self._send(ws, {
                "type": "admin.stats",
                "stats": stats
            })
        
        # Admin rooms
        elif mtype == "admin.get_rooms":
            self._sync_rooms_to_admin()
            rooms = self.admin_manager.get_all_rooms_status()
            await self._send(ws, {
                "type": "admin.rooms",
                "rooms": rooms
            })
        
        # Admin threats
        elif mtype == "admin.get_threats":
            threats = self.admin_manager.get_active_threats()
            await self._send(ws, {
                "type": "admin.threats",
                "threats": threats
            })
        
        # Admin migrations
        elif mtype == "admin.get_migrations":
            migrations = self.admin_manager.get_pending_migrations()
            await self._send(ws, {
                "type": "admin.migrations",
                "migrations": migrations
            })
        
        # Password analysis
        elif mtype == "admin.analyze_password":
            password = msg.get("password", "")
            level, score, suggestions = PasswordAnalyzer.analyze(password)
            await self._send(ws, {
                "type": "admin.password_analysis",
                "score": score,
                "level": level.value,
                "suggestions": suggestions
            })
        
        # Start migration
        elif mtype == "admin.start_migration":
            room = msg.get("room", "")
            reason = msg.get("reason", "Güvenlik tehdidi")
            
            if room not in self.rooms:
                await self._send(ws, {
                    "type": "admin.error",
                    "error": "Oda bulunamadı"
                })
                return
            
            migration = await self.admin_manager.initiate_migration(room, reason)
            if migration:
                await self._send(ws, {
                    "type": "admin.migration_started",
                    "room": room,
                    "new_port": migration.new_port
                })
                print(f"[ADMIN] Port göçü başlatıldı: {room} -> Port {migration.new_port}")
            else:
                await self._send(ws, {
                    "type": "admin.error",
                    "error": "Göç başlatılamadı"
                })
        
        # Complete migration
        elif mtype == "admin.complete_migration":
            room = msg.get("room", "")
            password = msg.get("password", "")
            
            success = await self.admin_manager.complete_migration(room, password)
            if success:
                # Şifreyi güncelle
                self._set_room_password(room, password)
                self.room_passwords_plain[room] = password
                
                await self._send(ws, {
                    "type": "admin.migration_complete",
                    "room": room
                })
                print(f"[ADMIN] Port göçü tamamlandı: {room}")
            else:
                await self._send(ws, {
                    "type": "admin.error",
                    "error": "Göç tamamlanamadı. Şifre güvenliği yetersiz (min 40 puan)."
                })
        
        # Resolve threat
        elif mtype == "admin.resolve_threat":
            index = msg.get("index", -1)
            self.admin_manager.resolve_threat(index)
            await self._send(ws, {
                "type": "admin.threat_resolved",
                "index": index
            })
        
        # Logout
        elif mtype == "admin.logout":
            self.admin_manager.invalidate_admin_session(session)
            await self._send(ws, {"type": "admin.logged_out"})
    
    def _sync_rooms_to_admin(self):
        """Mevcut odaları admin manager'a senkronize et"""
        for room_name, members in self.rooms.items():
            owner = self.room_owners.get(room_name, "")
            port = self.room_ports.get(room_name, self.port)
            has_password = room_name in self.room_passwords
            password = self.room_passwords_plain.get(room_name, "")
            
            if room_name not in self.admin_manager.room_security:
                self.admin_manager.register_room(
                    room_name=room_name,
                    owner=owner,
                    port=port,
                    has_password=has_password,
                    password=password if password else None
                )
            
            # Üye sayısını güncelle
            self.admin_manager.update_room_members(room_name, len(members))

    
    async def start(self):
        """Sunucuyu başlat"""
        if not WEBSOCKETS_AVAILABLE:
            print("[!] websockets modülü yüklenemedi!")
            return
        
        # Database
        self.db = await aiosqlite.connect(self.db_path)
        await init_db(self.db)
        
        # Default odalar
        self.rooms["general"] = set()
        self.rooms["random"] = set()
        
        print(f"""
╔══════════════════════════════════════════════════════════════╗
║             🌐 SecureChat WebSocket Server                    ║
╠══════════════════════════════════════════════════════════════╣
║  Host: {self.host:<15} Port: {self.port:<10}                ║
║  Web Client: http://localhost:{self.port}                      ║
╚══════════════════════════════════════════════════════════════╝
        """)
        
        async with serve(self.handle_client, self.host, self.port):
            await asyncio.Future()  # Run forever


async def run_websocket_server(host: str = "0.0.0.0", port: int = 8766):
    """WebSocket sunucusunu çalıştır"""
    server = WebSocketChatServer(host=host, port=port)
    await server.start()


if __name__ == "__main__":
    asyncio.run(run_websocket_server())
