"""
Chatroom Yönetim Sistemi
Port bazlı özel odalar, moderatör yetkileri ve davet sistemi
"""

import hashlib
import secrets
import time
import asyncio
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Callable
from datetime import datetime
from enum import Enum

from encryption.aes import AESCipher, generate_room_key


class UserRole(Enum):
    """Kullanıcı rolleri"""
    GUEST = "guest"
    MEMBER = "member"
    MODERATOR = "moderator"
    OWNER = "owner"


class RoomStatus(Enum):
    """Oda durumu"""
    ACTIVE = "active"
    LOCKED = "locked"
    MIGRATING = "migrating"
    CLOSED = "closed"


@dataclass
class RoomMember:
    """Oda üyesi"""
    username: str
    role: UserRole
    joined_at: datetime = field(default_factory=datetime.now)
    is_muted: bool = False
    is_banned: bool = False


@dataclass
class InviteCode:
    """Davet kodu"""
    code: str
    room_id: str
    created_by: str
    created_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    max_uses: int = 0  # 0 = sınırsız
    uses: int = 0
    
    def is_valid(self) -> bool:
        if self.expires_at and datetime.now() > self.expires_at:
            return False
        if self.max_uses > 0 and self.uses >= self.max_uses:
            return False
        return True


@dataclass
class ChatRoom:
    """Gelişmiş Chatroom"""
    room_id: str
    name: str
    host: str
    port: int
    owner: str
    
    # Güvenlik
    password_hash: Optional[str] = None
    encryption_key: str = field(default_factory=generate_room_key)
    is_encrypted: bool = True
    
    # Üyeler
    members: Dict[str, RoomMember] = field(default_factory=dict)
    banned_users: Set[str] = field(default_factory=set)
    
    # Davet kodları
    invite_codes: Dict[str, InviteCode] = field(default_factory=dict)
    
    # Durum
    status: RoomStatus = RoomStatus.ACTIVE
    created_at: datetime = field(default_factory=datetime.now)
    
    # Ayarlar
    max_members: int = 50
    is_private: bool = True
    allow_guests: bool = False
    slow_mode_seconds: int = 0  # 0 = kapalı
    
    # İstatistikler
    message_count: int = 0
    migration_count: int = 0
    
    def set_password(self, password: str):
        """Oda şifresi ayarla"""
        salt = secrets.token_hex(16)
        hash_val = hashlib.sha256(f"{salt}:{password}".encode()).hexdigest()
        self.password_hash = f"{salt}:{hash_val}"
    
    def verify_password(self, password: str) -> bool:
        """Şifre doğrula"""
        if not self.password_hash:
            return True
        
        salt, stored_hash = self.password_hash.split(":")
        check_hash = hashlib.sha256(f"{salt}:{password}".encode()).hexdigest()
        return check_hash == stored_hash
    
    def add_member(self, username: str, role: UserRole = UserRole.MEMBER) -> bool:
        """Üye ekle"""
        if username in self.banned_users:
            return False
        if len(self.members) >= self.max_members:
            return False
        
        self.members[username] = RoomMember(username=username, role=role)
        return True
    
    def remove_member(self, username: str) -> bool:
        """Üye çıkar"""
        if username == self.owner:
            return False
        return self.members.pop(username, None) is not None
    
    def ban_member(self, username: str) -> bool:
        """Üye engelle"""
        if username == self.owner:
            return False
        self.banned_users.add(username)
        self.members.pop(username, None)
        return True
    
    def unban_member(self, username: str) -> bool:
        """Engeli kaldır"""
        if username in self.banned_users:
            self.banned_users.remove(username)
            return True
        return False
    
    def set_role(self, username: str, role: UserRole, by_user: str) -> bool:
        """Rol değiştir"""
        if username not in self.members:
            return False
        
        by_member = self.members.get(by_user)
        if not by_member:
            return False
        
        # Yetki kontrolü
        target_member = self.members[username]
        if by_member.role.value < UserRole.MODERATOR.value:
            return False
        if target_member.role.value >= by_member.role.value:
            return False
        
        target_member.role = role
        return True
    
    def create_invite(
        self,
        by_user: str,
        max_uses: int = 0,
        expires_hours: int = 24
    ) -> Optional[InviteCode]:
        """Davet kodu oluştur"""
        member = self.members.get(by_user)
        if not member or member.role.value < UserRole.MEMBER.value:
            return None
        
        code = secrets.token_urlsafe(8)
        expires = datetime.now()
        if expires_hours > 0:
            from datetime import timedelta
            expires = expires + timedelta(hours=expires_hours)
        else:
            expires = None
        
        invite = InviteCode(
            code=code,
            room_id=self.room_id,
            created_by=by_user,
            expires_at=expires,
            max_uses=max_uses
        )
        self.invite_codes[code] = invite
        return invite
    
    def use_invite(self, code: str, username: str) -> bool:
        """Davet kodunu kullan"""
        invite = self.invite_codes.get(code)
        if not invite or not invite.is_valid():
            return False
        
        if self.add_member(username):
            invite.uses += 1
            return True
        return False
    
    def get_connection_string(self) -> str:
        """Bağlantı bilgisi"""
        return f"{self.host}:{self.port}"
    
    def get_share_info(self) -> dict:
        """Paylaşılabilir bilgi"""
        return {
            "room_id": self.room_id,
            "name": self.name,
            "host": self.host,
            "port": self.port,
            "has_password": self.password_hash is not None,
            "member_count": len(self.members),
            "max_members": self.max_members
        }


class ChatRoomManager:
    """Chatroom yönetici sınıfı"""
    
    def __init__(self):
        self.rooms: Dict[str, ChatRoom] = {}  # room_id -> ChatRoom
        self.port_rooms: Dict[int, str] = {}  # port -> room_id
        self.invite_index: Dict[str, str] = {}  # invite_code -> room_id
        
        # Event callbacks
        self._on_room_created: List[Callable] = []
        self._on_room_closed: List[Callable] = []
        self._on_member_joined: List[Callable] = []
        self._on_member_left: List[Callable] = []
        self._on_room_migrated: List[Callable] = []
    
    def create_room(
        self,
        name: str,
        owner: str,
        host: str,
        port: int,
        password: Optional[str] = None,
        is_private: bool = True
    ) -> Optional[ChatRoom]:
        """Yeni oda oluştur"""
        
        # Port kullanımda mı?
        if port in self.port_rooms:
            return None
        
        # Benzersiz room_id
        room_id = f"{name.lower().replace(' ', '-')}-{secrets.token_hex(4)}"
        
        room = ChatRoom(
            room_id=room_id,
            name=name,
            host=host,
            port=port,
            owner=owner,
            is_private=is_private
        )
        
        if password:
            room.set_password(password)
        
        # Owner'ı ekle
        room.add_member(owner, UserRole.OWNER)
        
        # Kaydet
        self.rooms[room_id] = room
        self.port_rooms[port] = room_id
        
        # Event
        for callback in self._on_room_created:
            callback(room)
        
        return room
    
    def get_room(self, room_id: str) -> Optional[ChatRoom]:
        """Oda getir"""
        return self.rooms.get(room_id)
    
    def get_room_by_port(self, port: int) -> Optional[ChatRoom]:
        """Port ile oda bul"""
        room_id = self.port_rooms.get(port)
        return self.rooms.get(room_id) if room_id else None
    
    def get_room_by_invite(self, invite_code: str) -> Optional[ChatRoom]:
        """Davet kodu ile oda bul"""
        room_id = self.invite_index.get(invite_code)
        if room_id:
            return self.rooms.get(room_id)
        
        # Tüm odalarda ara
        for room in self.rooms.values():
            if invite_code in room.invite_codes:
                self.invite_index[invite_code] = room.room_id
                return room
        
        return None
    
    def join_room(
        self,
        room_id: str,
        username: str,
        password: Optional[str] = None,
        invite_code: Optional[str] = None
    ) -> tuple[bool, str]:
        """Odaya katıl"""
        room = self.rooms.get(room_id)
        if not room:
            return False, "Oda bulunamadı"
        
        if room.status != RoomStatus.ACTIVE:
            return False, "Oda şu anda aktif değil"
        
        if username in room.banned_users:
            return False, "Bu odadan engellendiniz"
        
        if username in room.members:
            return True, "Zaten üyesiniz"
        
        # Davet kodu ile katılım
        if invite_code:
            if room.use_invite(invite_code, username):
                for callback in self._on_member_joined:
                    callback(room, username)
                return True, "Davet kodu ile katıldınız"
            return False, "Geçersiz veya süresi dolmuş davet kodu"
        
        # Şifre kontrolü
        if room.password_hash:
            if not password or not room.verify_password(password):
                return False, "Yanlış şifre"
        
        # Özel oda kontrolü
        if room.is_private and not room.allow_guests:
            return False, "Bu oda özel, davet kodu gerekli"
        
        if room.add_member(username):
            for callback in self._on_member_joined:
                callback(room, username)
            return True, "Odaya katıldınız"
        
        return False, "Oda dolu veya bir hata oluştu"
    
    def leave_room(self, room_id: str, username: str) -> bool:
        """Odadan ayrıl"""
        room = self.rooms.get(room_id)
        if not room:
            return False
        
        if room.remove_member(username):
            for callback in self._on_member_left:
                callback(room, username)
            return True
        return False
    
    def close_room(self, room_id: str, by_user: str) -> bool:
        """Odayı kapat"""
        room = self.rooms.get(room_id)
        if not room:
            return False
        
        if room.owner != by_user:
            return False
        
        room.status = RoomStatus.CLOSED
        self.port_rooms.pop(room.port, None)
        
        for callback in self._on_room_closed:
            callback(room)
        
        return True
    
    async def migrate_room(
        self,
        room_id: str,
        new_port: int,
        reason: str = "security"
    ) -> Optional[int]:
        """Odayı yeni porta taşı"""
        room = self.rooms.get(room_id)
        if not room:
            return None
        
        if new_port in self.port_rooms:
            return None
        
        old_port = room.port
        
        # Durumu güncelle
        room.status = RoomStatus.MIGRATING
        
        # Port değişikliği
        self.port_rooms.pop(old_port, None)
        room.port = new_port
        self.port_rooms[new_port] = room_id
        
        room.migration_count += 1
        room.status = RoomStatus.ACTIVE
        
        for callback in self._on_room_migrated:
            callback(room, old_port, new_port, reason)
        
        return new_port
    
    def get_public_rooms(self) -> List[dict]:
        """Herkese açık odaları listele"""
        return [
            room.get_share_info()
            for room in self.rooms.values()
            if not room.is_private and room.status == RoomStatus.ACTIVE
        ]
    
    def get_user_rooms(self, username: str) -> List[ChatRoom]:
        """Kullanıcının odalarını listele"""
        return [
            room for room in self.rooms.values()
            if username in room.members
        ]
    
    # Event registration
    def on_room_created(self, callback: Callable):
        self._on_room_created.append(callback)
    
    def on_room_closed(self, callback: Callable):
        self._on_room_closed.append(callback)
    
    def on_member_joined(self, callback: Callable):
        self._on_member_joined.append(callback)
    
    def on_member_left(self, callback: Callable):
        self._on_member_left.append(callback)
    
    def on_room_migrated(self, callback: Callable):
        self._on_room_migrated.append(callback)


# Global manager instance
room_manager = ChatRoomManager()
