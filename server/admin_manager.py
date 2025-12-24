"""
Admin Manager - Genel yönetici paneli için güvenlik ve oda yönetimi
Tüm odaları izler, güvenlik analizi yapar ve gerektiğinde port göçü gerçekleştirir
"""

import asyncio
import hashlib
import secrets
import re
import time
from datetime import datetime
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field
from enum import Enum


class SecurityLevel(Enum):
    """Güvenlik seviyesi"""
    CRITICAL = "critical"    # Çok zayıf - acil müdahale
    WEAK = "weak"            # Zayıf - uyarı
    MODERATE = "moderate"    # Orta - kabul edilebilir
    STRONG = "strong"        # Güçlü
    EXCELLENT = "excellent"  # Mükemmel


class ThreatType(Enum):
    """Tehdit türleri"""
    WEAK_PASSWORD = "weak_password"
    BRUTE_FORCE = "brute_force"
    PORT_SCAN = "port_scan"
    FLOOD_ATTACK = "flood_attack"
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"


@dataclass
class SecurityThreat:
    """Güvenlik tehdidi"""
    threat_type: ThreatType
    severity: SecurityLevel
    room_name: str
    description: str
    timestamp: datetime = field(default_factory=datetime.now)
    source_ip: Optional[str] = None
    resolved: bool = False


@dataclass
class RoomSecurityStatus:
    """Oda güvenlik durumu"""
    room_name: str
    password_strength: SecurityLevel
    password_score: int  # 0-100
    has_password: bool
    member_count: int
    owner: str
    port: int
    threats: List[SecurityThreat] = field(default_factory=list)
    failed_login_attempts: int = 0
    last_activity: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    migration_count: int = 0
    is_compromised: bool = False


@dataclass
class MigrationRequest:
    """Port göç isteği"""
    room_name: str
    old_port: int
    new_port: int
    reason: str
    requires_new_password: bool = True
    initiated_at: datetime = field(default_factory=datetime.now)
    completed: bool = False
    new_password_set: bool = False


class PasswordAnalyzer:
    """Şifre güvenlik analizi"""
    
    # Yaygın zayıf şifreler listesi
    COMMON_PASSWORDS = {
        "123456", "password", "12345678", "qwerty", "123456789",
        "12345", "1234", "111111", "1234567", "dragon",
        "123123", "baseball", "abc123", "football", "monkey",
        "letmein", "696969", "shadow", "master", "666666",
        "qwerty123", "123abc", "mustang", "michael", "password1",
        "sifre", "şifre", "parola", "admin", "root", "test"
    }
    
    @staticmethod
    def analyze(password: str) -> tuple[SecurityLevel, int, List[str]]:
        """
        Şifre analizi yap
        Returns: (güvenlik_seviyesi, skor, öneriler)
        """
        if not password:
            return SecurityLevel.CRITICAL, 0, ["Şifre boş olamaz"]
        
        score = 0
        suggestions = []
        
        # Uzunluk kontrolü
        length = len(password)
        if length < 6:
            suggestions.append("Şifre en az 6 karakter olmalı")
        elif length < 8:
            score += 10
            suggestions.append("Daha uzun şifre kullanın (12+ karakter)")
        elif length < 12:
            score += 25
        elif length < 16:
            score += 35
        else:
            score += 40
        
        # Karakter çeşitliliği
        has_lower = bool(re.search(r'[a-z]', password))
        has_upper = bool(re.search(r'[A-Z]', password))
        has_digit = bool(re.search(r'\d', password))
        has_special = bool(re.search(r'[!@#$%^&*(),.?":{}|<>_\-+=\[\]\\;\'`~]', password))
        
        if has_lower:
            score += 10
        else:
            suggestions.append("Küçük harf ekleyin")
        
        if has_upper:
            score += 10
        else:
            suggestions.append("Büyük harf ekleyin")
        
        if has_digit:
            score += 10
        else:
            suggestions.append("Rakam ekleyin")
        
        if has_special:
            score += 15
        else:
            suggestions.append("Özel karakter ekleyin (!@#$%^&*)")
        
        # Yaygın şifre kontrolü
        if password.lower() in PasswordAnalyzer.COMMON_PASSWORDS:
            score = max(0, score - 40)
            suggestions.insert(0, "⚠️ Bu şifre çok yaygın ve kolayca tahmin edilebilir!")
        
        # Tekrar eden karakterler
        if re.search(r'(.)\1{2,}', password):
            score = max(0, score - 10)
            suggestions.append("Ardışık tekrar eden karakterlerden kaçının")
        
        # Ardışık sayılar veya harfler
        sequential_patterns = ['123', '234', '345', '456', '567', '678', '789',
                               'abc', 'bcd', 'cde', 'def', 'qwe', 'wer', 'ert']
        for pattern in sequential_patterns:
            if pattern in password.lower():
                score = max(0, score - 5)
                suggestions.append("Ardışık karakter dizilerinden kaçının")
                break
        
        # Klavye desenleri
        keyboard_patterns = ['qwerty', 'asdfgh', 'zxcvbn', '!@#$%^']
        for pattern in keyboard_patterns:
            if pattern in password.lower():
                score = max(0, score - 10)
                suggestions.append("Klavye desenlerinden kaçının")
                break
        
        # Skor normalleştir (0-100)
        score = min(100, max(0, score))
        
        # Güvenlik seviyesi belirle
        if score < 20:
            level = SecurityLevel.CRITICAL
        elif score < 40:
            level = SecurityLevel.WEAK
        elif score < 60:
            level = SecurityLevel.MODERATE
        elif score < 80:
            level = SecurityLevel.STRONG
        else:
            level = SecurityLevel.EXCELLENT
        
        return level, score, suggestions


class AdminManager:
    """Ana admin yönetim sınıfı"""
    
    def __init__(self, websocket_server=None):
        self.ws_server = websocket_server
        
        # Oda güvenlik durumları
        self.room_security: Dict[str, RoomSecurityStatus] = {}
        
        # Aktif göç istekleri
        self.pending_migrations: Dict[str, MigrationRequest] = {}
        
        # Tehditler
        self.active_threats: List[SecurityThreat] = []
        
        # Başarısız giriş denemeleri (room_name -> {ip: count})
        self.failed_attempts: Dict[str, Dict[str, int]] = {}
        
        # Admin erişim bilgileri
        self.admin_password_hash: Optional[str] = None
        self.admin_sessions: Set[str] = set()
        
        # Otomatik göç eşik değerleri
        self.auto_migrate_threshold = 5  # 5 başarısız deneme
        self.password_score_threshold = 30  # 30 altı = zayıf
        
        # Mevcut portlar
        self.used_ports: Set[int] = {8766}  # Varsayılan port
        
        # Güvenlik tarama aralığı (saniye)
        self.scan_interval = 60
        
        # Password analyzer
        self.password_analyzer = PasswordAnalyzer()
    
    def set_admin_password(self, password: str):
        """Admin şifresi ayarla"""
        salt = secrets.token_hex(16)
        hash_val = hashlib.sha256(f"{salt}:{password}".encode()).hexdigest()
        self.admin_password_hash = f"{salt}:{hash_val}"
    
    def verify_admin_password(self, password: str) -> bool:
        """Admin şifresini doğrula"""
        if not self.admin_password_hash:
            return False
        salt, stored_hash = self.admin_password_hash.split(":")
        check_hash = hashlib.sha256(f"{salt}:{password}".encode()).hexdigest()
        return check_hash == stored_hash
    
    def create_admin_session(self) -> str:
        """Admin oturumu oluştur"""
        session_id = secrets.token_urlsafe(32)
        self.admin_sessions.add(session_id)
        return session_id
    
    def validate_admin_session(self, session_id: str) -> bool:
        """Admin oturumunu doğrula"""
        return session_id in self.admin_sessions
    
    def invalidate_admin_session(self, session_id: str):
        """Admin oturumunu sonlandır"""
        self.admin_sessions.discard(session_id)
    
    def analyze_room_password(self, room_name: str, password: str) -> RoomSecurityStatus:
        """Oda şifresini analiz et ve güvenlik durumunu güncelle"""
        level, score, suggestions = self.password_analyzer.analyze(password)
        
        # Mevcut durumu güncelle veya oluştur
        if room_name in self.room_security:
            status = self.room_security[room_name]
            status.password_strength = level
            status.password_score = score
            status.has_password = True
        else:
            status = RoomSecurityStatus(
                room_name=room_name,
                password_strength=level,
                password_score=score,
                has_password=True,
                member_count=0,
                owner="",
                port=8766
            )
            self.room_security[room_name] = status
        
        # Zayıf şifre tehdidi ekle
        if level in [SecurityLevel.CRITICAL, SecurityLevel.WEAK]:
            self.add_threat(
                ThreatType.WEAK_PASSWORD,
                level,
                room_name,
                f"Şifre güvenlik skoru: {score}/100. Öneriler: {', '.join(suggestions[:2])}"
            )
        
        return status
    
    def add_threat(self, threat_type: ThreatType, severity: SecurityLevel, 
                   room_name: str, description: str, source_ip: Optional[str] = None):
        """Tehdit ekle"""
        threat = SecurityThreat(
            threat_type=threat_type,
            severity=severity,
            room_name=room_name,
            description=description,
            source_ip=source_ip
        )
        self.active_threats.append(threat)
        
        # Kritik tehditlerde otomatik eylem
        if severity == SecurityLevel.CRITICAL:
            asyncio.create_task(self._handle_critical_threat(threat))
        
        return threat
    
    async def _handle_critical_threat(self, threat: SecurityThreat):
        """Kritik tehdidi işle"""
        room_name = threat.room_name
        
        # Oda var mı kontrol
        if room_name not in self.room_security:
            return
        
        status = self.room_security[room_name]
        status.is_compromised = True
        
        # Otomatik port göçü başlat
        if threat.threat_type in [ThreatType.BRUTE_FORCE, ThreatType.PORT_SCAN, 
                                   ThreatType.UNAUTHORIZED_ACCESS]:
            await self.initiate_migration(room_name, f"Otomatik göç: {threat.description}")
    
    def record_failed_login(self, room_name: str, source_ip: str):
        """Başarısız giriş kaydet"""
        if room_name not in self.failed_attempts:
            self.failed_attempts[room_name] = {}
        
        ip_attempts = self.failed_attempts[room_name]
        ip_attempts[source_ip] = ip_attempts.get(source_ip, 0) + 1
        
        # Oda güvenlik durumunu güncelle
        if room_name in self.room_security:
            self.room_security[room_name].failed_login_attempts += 1
        
        # Eşik aşıldı mı?
        if ip_attempts[source_ip] >= self.auto_migrate_threshold:
            self.add_threat(
                ThreatType.BRUTE_FORCE,
                SecurityLevel.CRITICAL,
                room_name,
                f"Brute force saldırısı tespit edildi: {ip_attempts[source_ip]} başarısız deneme",
                source_ip
            )
    
    def find_available_port(self, exclude_nearby: bool = True, min_distance: int = 500) -> int:
        """
        Rastgele ve dağıtık kullanılabilir port bul
        
        Args:
            exclude_nearby: Mevcut portlara yakın portları hariç tut
            min_distance: Mevcut portlardan minimum uzaklık
        
        Returns:
            Kullanılabilir rastgele port numarası
        """
        import socket
        import random
        
        # Farklı port aralıkları - dağıtık seçim için
        port_ranges = [
            (10000, 15000),   # Düşük dinamik aralık
            (15001, 20000),   # Orta-düşük aralık
            (20001, 30000),   # Orta aralık
            (30001, 40000),   # Orta-yüksek aralık
            (40001, 50000),   # Yüksek aralık
            (50001, 60000),   # Çok yüksek aralık
        ]
        
        # Aralıkları rastgele sıraya koy
        random.shuffle(port_ranges)
        
        def is_port_too_close(port: int) -> bool:
            """Mevcut portlara çok yakın mı kontrol et"""
            if not exclude_nearby:
                return False
            for used_port in self.used_ports:
                if abs(port - used_port) < min_distance:
                    return True
            return False
        
        def check_port_available(port: int) -> bool:
            """Port kullanılabilir mi kontrol et"""
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(0.1)
                result = sock.connect_ex(('127.0.0.1', port))
                sock.close()
                return result != 0  # 0 = port kullanımda
            except:
                return False
        
        # Her aralıktan rastgele portlar dene
        attempts = 0
        max_attempts = 100
        
        while attempts < max_attempts:
            attempts += 1
            
            # Rastgele bir aralık seç
            range_start, range_end = random.choice(port_ranges)
            
            # Bu aralıktan rastgele bir port seç
            candidate = random.randint(range_start, range_end)
            
            # Zaten kullanımda mı?
            if candidate in self.used_ports:
                continue
            
            # Mevcut portlara çok yakın mı?
            if is_port_too_close(candidate):
                continue
            
            # Port gerçekten kullanılabilir mi?
            if check_port_available(candidate):
                return candidate
        
        # Son çare: Tamamen rastgele yüksek port
        for _ in range(50):
            candidate = random.randint(49152, 65535)  # Dinamik/özel port aralığı
            if candidate not in self.used_ports and check_port_available(candidate):
                return candidate
        
        # Hiç bulunamadı, varsayılan döndür
        return random.randint(50000, 60000)
    
    async def initiate_migration(self, room_name: str, reason: str) -> Optional[MigrationRequest]:
        """Port göçü başlat"""
        if room_name not in self.room_security:
            return None
        
        status = self.room_security[room_name]
        old_port = status.port
        new_port = self.find_available_port()
        
        migration = MigrationRequest(
            room_name=room_name,
            old_port=old_port,
            new_port=new_port,
            reason=reason,
            requires_new_password=True
        )
        
        self.pending_migrations[room_name] = migration
        self.used_ports.add(new_port)
        
        # WebSocket sunucusuna bildir
        if self.ws_server:
            await self._notify_migration(migration)
        
        return migration
    
    async def _notify_migration(self, migration: MigrationRequest):
        """Göç bildirimini gönder"""
        if not self.ws_server:
            return
        
        # Oda sahibine göç bildirimi gönder
        notification = {
            "type": "admin.migration",
            "room": migration.room_name,
            "old_port": migration.old_port,
            "new_port": migration.new_port,
            "reason": migration.reason,
            "requires_new_password": migration.requires_new_password,
            "message": f"⚠️ Güvenlik nedeniyle oda port {migration.new_port}'a taşınıyor. Yeni şifre belirlemeniz gerekiyor."
        }
        
        # Broadcast to room
        room = migration.room_name
        if room in self.ws_server.rooms:
            for ws in list(self.ws_server.rooms[room]):
                try:
                    await self.ws_server._send(ws, notification)
                except:
                    pass
    
    async def complete_migration(self, room_name: str, new_password: str) -> bool:
        """Göçü tamamla"""
        if room_name not in self.pending_migrations:
            return False
        
        migration = self.pending_migrations[room_name]
        
        # Yeni şifreyi analiz et
        level, score, _ = self.password_analyzer.analyze(new_password)
        
        if score < 40:  # Minimum güvenlik seviyesi
            return False
        
        # Oda bilgilerini güncelle
        if self.ws_server and room_name in self.ws_server.room_passwords:
            from server.auth_db import hash_password
            self.ws_server.room_passwords[room_name] = hash_password(new_password)
            self.ws_server.room_ports[room_name] = migration.new_port
        
        # Güvenlik durumunu güncelle
        if room_name in self.room_security:
            status = self.room_security[room_name]
            status.port = migration.new_port
            status.password_strength = level
            status.password_score = score
            status.is_compromised = False
            status.migration_count += 1
            status.failed_login_attempts = 0
        
        # Göç isteğini tamamla
        migration.completed = True
        migration.new_password_set = True
        
        # Eski portu serbest bırak
        self.used_ports.discard(migration.old_port)
        
        # Kullanıcıları bilgilendir
        await self._notify_migration_complete(migration)
        
        # Pending listesinden çıkar
        del self.pending_migrations[room_name]
        
        return True
    
    async def _notify_migration_complete(self, migration: MigrationRequest):
        """Göç tamamlandı bildirimi"""
        if not self.ws_server:
            return
        
        notification = {
            "type": "admin.migration_complete",
            "room": migration.room_name,
            "new_port": migration.new_port,
            "message": f"✅ Oda başarıyla port {migration.new_port}'a taşındı. Lütfen yeni şifre ile tekrar giriş yapın."
        }
        
        room = migration.room_name
        if room in self.ws_server.rooms:
            for ws in list(self.ws_server.rooms[room]):
                try:
                    await self.ws_server._send(ws, notification)
                except:
                    pass
    
    def register_room(self, room_name: str, owner: str, port: int, 
                      has_password: bool, password: Optional[str] = None):
        """Odayı sisteme kaydet"""
        if password:
            level, score, _ = self.password_analyzer.analyze(password)
        else:
            level = SecurityLevel.CRITICAL if not has_password else SecurityLevel.MODERATE
            score = 0 if not has_password else 50
        
        status = RoomSecurityStatus(
            room_name=room_name,
            password_strength=level,
            password_score=score,
            has_password=has_password,
            member_count=0,
            owner=owner,
            port=port
        )
        
        self.room_security[room_name] = status
        self.used_ports.add(port)
        
        return status
    
    def update_room_members(self, room_name: str, count: int):
        """Oda üye sayısını güncelle"""
        if room_name in self.room_security:
            self.room_security[room_name].member_count = count
            self.room_security[room_name].last_activity = datetime.now()
    
    def get_all_rooms_status(self) -> List[Dict[str, Any]]:
        """Tüm odaların güvenlik durumunu getir"""
        return [
            {
                "room_name": status.room_name,
                "owner": status.owner,
                "port": status.port,
                "member_count": status.member_count,
                "has_password": status.has_password,
                "password_strength": status.password_strength.value,
                "password_score": status.password_score,
                "threats_count": len([t for t in self.active_threats 
                                     if t.room_name == status.room_name and not t.resolved]),
                "is_compromised": status.is_compromised,
                "failed_attempts": status.failed_login_attempts,
                "migration_count": status.migration_count,
                "last_activity": status.last_activity.isoformat() if status.last_activity else None,
                "created_at": status.created_at.isoformat()
            }
            for status in self.room_security.values()
        ]
    
    def get_active_threats(self) -> List[Dict[str, Any]]:
        """Aktif tehditleri getir"""
        return [
            {
                "type": threat.threat_type.value,
                "severity": threat.severity.value,
                "room_name": threat.room_name,
                "description": threat.description,
                "source_ip": threat.source_ip,
                "timestamp": threat.timestamp.isoformat(),
                "resolved": threat.resolved
            }
            for threat in self.active_threats
            if not threat.resolved
        ]
    
    def get_pending_migrations(self) -> List[Dict[str, Any]]:
        """Bekleyen göçleri getir"""
        return [
            {
                "room_name": m.room_name,
                "old_port": m.old_port,
                "new_port": m.new_port,
                "reason": m.reason,
                "requires_new_password": m.requires_new_password,
                "initiated_at": m.initiated_at.isoformat(),
                "new_password_set": m.new_password_set
            }
            for m in self.pending_migrations.values()
        ]
    
    def get_dashboard_stats(self) -> Dict[str, Any]:
        """Dashboard istatistikleri"""
        total_rooms = len(self.room_security)
        total_members = sum(s.member_count for s in self.room_security.values())
        
        security_breakdown = {
            "excellent": 0,
            "strong": 0,
            "moderate": 0,
            "weak": 0,
            "critical": 0
        }
        
        for status in self.room_security.values():
            security_breakdown[status.password_strength.value] += 1
        
        return {
            "total_rooms": total_rooms,
            "total_members": total_members,
            "active_threats": len([t for t in self.active_threats if not t.resolved]),
            "pending_migrations": len(self.pending_migrations),
            "compromised_rooms": len([s for s in self.room_security.values() if s.is_compromised]),
            "security_breakdown": security_breakdown,
            "total_failed_attempts": sum(
                s.failed_login_attempts for s in self.room_security.values()
            )
        }
    
    def resolve_threat(self, threat_index: int):
        """Tehdidi çözümlendi olarak işaretle"""
        if 0 <= threat_index < len(self.active_threats):
            self.active_threats[threat_index].resolved = True
    
    def generate_secure_password(self, length: int = 16) -> str:
        """Güvenli rastgele şifre oluştur"""
        import string
        
        # En az bir karakter her gruptan
        password = [
            secrets.choice(string.ascii_lowercase),
            secrets.choice(string.ascii_uppercase),
            secrets.choice(string.digits),
            secrets.choice("!@#$%^&*()_+-=[]{}|;:,.<>?")
        ]
        
        # Kalan karakterler
        all_chars = string.ascii_letters + string.digits + "!@#$%^&*()_+-="
        password.extend(secrets.choice(all_chars) for _ in range(length - 4))
        
        # Karıştır
        secrets.SystemRandom().shuffle(password)
        
        return ''.join(password)


# Global admin manager instance
admin_manager = AdminManager()
