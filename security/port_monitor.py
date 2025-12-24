"""
Port Monitor - Dinamik Port Yönetimi
Kullanılabilir port tarama ve otomatik port göçü
"""

import socket
import asyncio
import random
from typing import List, Optional, Tuple, Callable
from dataclasses import dataclass
from datetime import datetime


@dataclass
class PortStatus:
    """Port durumu"""
    port: int
    is_available: bool
    is_listening: bool = False
    service_name: Optional[str] = None
    last_checked: datetime = None


class PortMonitor:
    """
    Dinamik port yönetimi ve izleme
    
    Özellikler:
    - Kullanılabilir port tarama
    - Port durumu izleme
    - Adaptif port göçü (saldırı anında)
    - Well-known port tespiti
    """
    
    # Varsayılan port aralığı (kullanıcı portları)
    DEFAULT_PORT_RANGE = (49152, 65535)
    
    # Tercih edilen portlar (daha güvenli aralık)
    PREFERRED_PORTS = list(range(50000, 60000))
    
    def __init__(
        self,
        port_range: Tuple[int, int] = None,
        scan_timeout: float = 0.5
    ):
        self.port_range = port_range or self.DEFAULT_PORT_RANGE
        self.scan_timeout = scan_timeout
        
        # Aktif portlar
        self._active_ports: dict[int, bool] = {}  # port -> in_use
        
        # Port geçmişi
        self._port_history: List[Tuple[int, datetime, str]] = []  # (port, time, reason)
        
        # Callback'ler
        self._migration_callbacks: List[Callable[[int, int], None]] = []
    
    def register_migration_callback(self, callback: Callable[[int, int], None]):
        """Port göçü için callback kaydet (old_port, new_port)"""
        self._migration_callbacks.append(callback)
    
    def is_port_available(self, port: int, host: str = "127.0.0.1") -> bool:
        """Port kullanılabilir mi kontrol et"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(self.scan_timeout)
                result = sock.connect_ex((host, port))
                # Bağlantı başarısızsa port boş demektir
                return result != 0
        except Exception:
            return False
    
    def find_available_port(
        self,
        host: str = "127.0.0.1",
        preferred_ports: List[int] = None,
        count: int = 1
    ) -> List[int]:
        """
        Kullanılabilir port(lar) bul
        
        Args:
            host: Kontrol edilecek host
            preferred_ports: Öncelikli kontrol edilecek portlar
            count: Bulunacak port sayısı
            
        Returns:
            Kullanılabilir port listesi
        """
        available = []
        
        # Önce tercih edilen portları dene
        if preferred_ports:
            for port in preferred_ports:
                if len(available) >= count:
                    break
                if self.is_port_available(port, host):
                    available.append(port)
        
        # Yeterli değilse varsayılan aralıktan tara
        if len(available) < count:
            # Rastgele sırayla tara (daha hızlı bulmak için)
            ports = list(range(self.port_range[0], self.port_range[1]))
            random.shuffle(ports)
            
            for port in ports:
                if len(available) >= count:
                    break
                if port not in available and self.is_port_available(port, host):
                    available.append(port)
        
        return available
    
    async def find_available_port_async(
        self,
        host: str = "127.0.0.1",
        count: int = 1
    ) -> List[int]:
        """Asenkron port tarama"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.find_available_port(host, count=count)
        )
    
    def scan_port_range(
        self,
        host: str = "127.0.0.1",
        start_port: int = None,
        end_port: int = None
    ) -> List[PortStatus]:
        """
        Port aralığını tara
        
        Returns:
            Port durumlarının listesi
        """
        start = start_port or self.port_range[0]
        end = end_port or min(start + 100, self.port_range[1])  # Maks 100 port
        
        results = []
        now = datetime.now()
        
        for port in range(start, end):
            available = self.is_port_available(port, host)
            results.append(PortStatus(
                port=port,
                is_available=available,
                is_listening=not available,
                last_checked=now
            ))
        
        return results
    
    async def scan_port_range_async(
        self,
        host: str = "127.0.0.1",
        start_port: int = None,
        end_port: int = None,
        concurrency: int = 50
    ) -> List[PortStatus]:
        """Asenkron port tarama (paralel)"""
        start = start_port or self.port_range[0]
        end = end_port or min(start + 500, self.port_range[1])
        
        semaphore = asyncio.Semaphore(concurrency)
        
        async def check_port(port: int) -> PortStatus:
            async with semaphore:
                loop = asyncio.get_event_loop()
                available = await loop.run_in_executor(
                    None,
                    lambda: self.is_port_available(port, host)
                )
                return PortStatus(
                    port=port,
                    is_available=available,
                    is_listening=not available,
                    last_checked=datetime.now()
                )
        
        tasks = [check_port(p) for p in range(start, end)]
        results = await asyncio.gather(*tasks)
        return list(results)
    
    def register_port(self, port: int):
        """Portun kullanımda olduğunu kaydet"""
        self._active_ports[port] = True
        self._port_history.append((port, datetime.now(), "registered"))
    
    def unregister_port(self, port: int):
        """Port kullanımını bırak"""
        self._active_ports.pop(port, None)
        self._port_history.append((port, datetime.now(), "unregistered"))
    
    async def migrate_to_new_port(
        self,
        current_port: int,
        host: str = "127.0.0.1",
        reason: str = "manual"
    ) -> Optional[int]:
        """
        Yeni bir porta göç et
        
        Args:
            current_port: Mevcut port
            host: Host adresi
            reason: Göç nedeni (attack, manual, etc.)
            
        Returns:
            Yeni port veya None
        """
        # Yeni port bul
        new_ports = await self.find_available_port_async(host, count=1)
        
        if not new_ports:
            return None
        
        new_port = new_ports[0]
        
        # Callback'leri çağır
        for callback in self._migration_callbacks:
            try:
                callback(current_port, new_port)
            except Exception:
                pass
        
        # Geçmişe kaydet
        self._port_history.append((current_port, datetime.now(), f"migrated_from_{reason}"))
        self._port_history.append((new_port, datetime.now(), f"migrated_to_{reason}"))
        
        # Port kayıtlarını güncelle
        self.unregister_port(current_port)
        self.register_port(new_port)
        
        return new_port
    
    def get_port_history(self, limit: int = 50) -> List[Tuple[int, datetime, str]]:
        """Port geçmişini döndür"""
        return self._port_history[-limit:]
    
    def get_active_ports(self) -> List[int]:
        """Aktif portları döndür"""
        return list(self._active_ports.keys())
    
    def get_recommended_port(self, host: str = "127.0.0.1") -> int:
        """Önerilen güvenli port"""
        # Tercih edilen portlardan boş olanı seç
        for port in self.PREFERRED_PORTS:
            if self.is_port_available(port, host):
                return port
        
        # Bulunamazsa rastgele bir tane seç
        available = self.find_available_port(host, count=1)
        return available[0] if available else 50000


class PortMentor:
    """
    Port Mentor Sistemi
    
    İlk bağlanan kullanıcı portun mentor'u olur ve
    odayı yönetme yetkisine sahip olur.
    """
    
    def __init__(self):
        # port -> mentor_username
        self._port_mentors: dict[int, str] = {}
        
        # port -> password_hash
        self._port_passwords: dict[int, str] = {}
        
        # port -> allowed_users
        self._port_users: dict[int, set[str]] = {}
    
    def claim_port(self, port: int, username: str, password: str = None) -> bool:
        """
        Portu sahiplen (mentor ol)
        
        Returns:
            True eğer başarılı
        """
        if port in self._port_mentors:
            return False
        
        self._port_mentors[port] = username
        self._port_users[port] = {username}
        
        if password:
            import hashlib
            self._port_passwords[port] = hashlib.sha256(password.encode()).hexdigest()
        
        return True
    
    def release_port(self, port: int, username: str) -> bool:
        """Mentor yetkisini bırak"""
        if self._port_mentors.get(port) != username:
            return False
        
        del self._port_mentors[port]
        self._port_passwords.pop(port, None)
        self._port_users.pop(port, None)
        return True
    
    def verify_password(self, port: int, password: str) -> bool:
        """Port şifresini doğrula"""
        if port not in self._port_passwords:
            return True  # Şifre yoksa herkes girebilir
        
        import hashlib
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        return self._port_passwords[port] == password_hash
    
    def is_mentor(self, port: int, username: str) -> bool:
        """Kullanıcı bu portun mentor'u mu?"""
        return self._port_mentors.get(port) == username
    
    def get_mentor(self, port: int) -> Optional[str]:
        """Portun mentor'unu döndür"""
        return self._port_mentors.get(port)
    
    def add_user(self, port: int, username: str) -> bool:
        """Porta kullanıcı ekle"""
        if port not in self._port_users:
            self._port_users[port] = set()
        self._port_users[port].add(username)
        return True
    
    def remove_user(self, port: int, username: str, by_mentor: str = None) -> bool:
        """Kullanıcıyı porttan çıkar"""
        # Sadece mentor çıkarabilir
        if by_mentor and not self.is_mentor(port, by_mentor):
            return False
        
        if port in self._port_users:
            self._port_users[port].discard(username)
        return True
    
    def get_port_users(self, port: int) -> List[str]:
        """Porttaki kullanıcıları döndür"""
        return list(self._port_users.get(port, set()))
    
    def get_port_info(self, port: int) -> dict:
        """Port bilgilerini döndür"""
        return {
            "port": port,
            "mentor": self._port_mentors.get(port),
            "has_password": port in self._port_passwords,
            "user_count": len(self._port_users.get(port, set()))
        }
