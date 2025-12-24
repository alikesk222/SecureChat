"""
Anomali Tespit Sistemi
Port taraması, flood saldırısı ve brute-force tespiti
"""

import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional, Callable
from datetime import datetime
import asyncio


@dataclass
class ConnectionAttempt:
    """Bağlantı denemesi kaydı"""
    ip: str
    port: int
    timestamp: float
    success: bool = False


@dataclass
class ThreatAlert:
    """Tehdit uyarısı"""
    threat_type: str  # port_scan, flood, brute_force, unauthorized
    ip: str
    severity: str  # low, medium, high, critical
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    data: dict = field(default_factory=dict)


class AnomalyDetector:
    """
    Gelişmiş anomali tespit sistemi
    
    Tespit edilen saldırı türleri:
    - Port Taraması: Tek IP'den çok sayıda farklı porta bağlanma
    - Flood Saldırısı: Kısa sürede çok fazla bağlantı/mesaj
    - Brute Force: Ardışık başarısız kimlik doğrulama denemeleri
    - Yetkisiz Erişim: Geçersiz komutlar veya protokol ihlalleri
    """
    
    def __init__(
        self,
        port_scan_threshold: int = 5,  # Farklı port sayısı
        port_scan_window: float = 60.0,  # Saniye
        flood_threshold: int = 20,  # İstek sayısı
        flood_window: float = 10.0,  # Saniye
        brute_force_threshold: int = 5,  # Başarısız deneme
        brute_force_window: float = 300.0,  # Saniye
        protocol_error_threshold: int = 10,  # Hata sayısı
        protocol_error_window: float = 60.0,  # Saniye
    ):
        self.port_scan_threshold = port_scan_threshold
        self.port_scan_window = port_scan_window
        self.flood_threshold = flood_threshold
        self.flood_window = flood_window
        self.brute_force_threshold = brute_force_threshold
        self.brute_force_window = brute_force_window
        self.protocol_error_threshold = protocol_error_threshold
        self.protocol_error_window = protocol_error_window
        
        # Veri depolama
        self._port_attempts: Dict[str, List[Tuple[int, float]]] = defaultdict(list)  # ip -> [(port, timestamp)]
        self._connection_counts: Dict[str, List[float]] = defaultdict(list)  # ip -> [timestamps]
        self._auth_failures: Dict[str, List[float]] = defaultdict(list)  # ip -> [timestamps]
        self._protocol_errors: Dict[str, List[float]] = defaultdict(list)  # ip -> [timestamps]
        
        # Engellenen IP'ler
        self._blocked_ips: Dict[str, float] = {}  # ip -> block_until_timestamp
        
        # Callback'ler
        self._alert_callbacks: List[Callable[[ThreatAlert], None]] = []
        
        # İstatistikler
        self.stats = {
            "port_scans_detected": 0,
            "floods_detected": 0,
            "brute_forces_detected": 0,
            "protocol_violations": 0,
            "total_blocked": 0
        }
    
    def register_alert_callback(self, callback: Callable[[ThreatAlert], None]):
        """Tehdit uyarısı için callback kaydet"""
        self._alert_callbacks.append(callback)
    
    def _emit_alert(self, alert: ThreatAlert):
        """Uyarı yayınla"""
        for callback in self._alert_callbacks:
            try:
                callback(alert)
            except Exception:
                pass
    
    def _cleanup_old_entries(self, data: List, window: float, now: float):
        """Eski kayıtları temizle"""
        data[:] = [x for x in data if now - (x[1] if isinstance(x, tuple) else x) <= window]
    
    def record_connection(self, ip: str, port: int, success: bool = True) -> Optional[ThreatAlert]:
        """
        Bağlantı denemesini kaydet ve anomali kontrolü yap
        
        Returns:
            ThreatAlert eğer anomali tespit edildiyse
        """
        now = time.time()
        
        # Engelli mi kontrol et
        if self.is_blocked(ip):
            return ThreatAlert(
                threat_type="blocked",
                ip=ip,
                severity="high",
                message=f"Engelli IP bağlantı denemesi: {ip}"
            )
        
        # Port taraması kontrolü
        self._port_attempts[ip].append((port, now))
        self._cleanup_old_entries(self._port_attempts[ip], self.port_scan_window, now)
        
        unique_ports = set(p for p, _ in self._port_attempts[ip])
        if len(unique_ports) >= self.port_scan_threshold:
            self.stats["port_scans_detected"] += 1
            alert = ThreatAlert(
                threat_type="port_scan",
                ip=ip,
                severity="high",
                message=f"Port taraması tespit edildi: {ip} - {len(unique_ports)} farklı port",
                data={"ports": list(unique_ports)}
            )
            self._emit_alert(alert)
            self.block_ip(ip, duration=3600)  # 1 saat engelle
            return alert
        
        # Flood kontrolü
        self._connection_counts[ip].append(now)
        self._cleanup_old_entries(self._connection_counts[ip], self.flood_window, now)
        
        if len(self._connection_counts[ip]) >= self.flood_threshold:
            self.stats["floods_detected"] += 1
            alert = ThreatAlert(
                threat_type="flood",
                ip=ip,
                severity="critical",
                message=f"Flood saldırısı tespit edildi: {ip} - {len(self._connection_counts[ip])} bağlantı/{self.flood_window}s",
                data={"count": len(self._connection_counts[ip])}
            )
            self._emit_alert(alert)
            self.block_ip(ip, duration=7200)  # 2 saat engelle
            return alert
        
        return None
    
    def record_auth_failure(self, ip: str, username: str = "") -> Optional[ThreatAlert]:
        """
        Başarısız kimlik doğrulama denemesini kaydet
        
        Returns:
            ThreatAlert eğer brute-force tespit edildiyse
        """
        now = time.time()
        
        self._auth_failures[ip].append(now)
        self._cleanup_old_entries(self._auth_failures[ip], self.brute_force_window, now)
        
        if len(self._auth_failures[ip]) >= self.brute_force_threshold:
            self.stats["brute_forces_detected"] += 1
            alert = ThreatAlert(
                threat_type="brute_force",
                ip=ip,
                severity="critical",
                message=f"Brute-force saldırısı tespit edildi: {ip} - {len(self._auth_failures[ip])} başarısız deneme",
                data={"attempts": len(self._auth_failures[ip]), "username": username}
            )
            self._emit_alert(alert)
            self.block_ip(ip, duration=3600)
            return alert
        
        return None
    
    def record_protocol_error(self, ip: str, error_type: str = "") -> Optional[ThreatAlert]:
        """
        Protokol hatasını kaydet
        
        Returns:
            ThreatAlert eğer anormal hata oranı tespit edildiyse
        """
        now = time.time()
        
        self._protocol_errors[ip].append(now)
        self._cleanup_old_entries(self._protocol_errors[ip], self.protocol_error_window, now)
        
        if len(self._protocol_errors[ip]) >= self.protocol_error_threshold:
            self.stats["protocol_violations"] += 1
            alert = ThreatAlert(
                threat_type="protocol_violation",
                ip=ip,
                severity="medium",
                message=f"Protokol ihlali tespit edildi: {ip} - {len(self._protocol_errors[ip])} hata",
                data={"error_count": len(self._protocol_errors[ip]), "last_error": error_type}
            )
            self._emit_alert(alert)
            return alert
        
        return None
    
    def block_ip(self, ip: str, duration: float = 3600):
        """IP'yi belirli süre engelle"""
        self._blocked_ips[ip] = time.time() + duration
        self.stats["total_blocked"] += 1
    
    def unblock_ip(self, ip: str):
        """IP engelini kaldır"""
        self._blocked_ips.pop(ip, None)
    
    def is_blocked(self, ip: str) -> bool:
        """IP engellenmiş mi?"""
        if ip not in self._blocked_ips:
            return False
        
        if time.time() > self._blocked_ips[ip]:
            # Engel süresi dolmuş
            del self._blocked_ips[ip]
            return False
        
        return True
    
    def get_blocked_ips(self) -> Dict[str, float]:
        """Engelli IP'leri ve kalan süreleri döndür"""
        now = time.time()
        result = {}
        expired = []
        
        for ip, until in self._blocked_ips.items():
            if now > until:
                expired.append(ip)
            else:
                result[ip] = until - now
        
        for ip in expired:
            del self._blocked_ips[ip]
        
        return result
    
    def get_stats(self) -> dict:
        """İstatistikleri döndür"""
        return {
            **self.stats,
            "currently_blocked": len(self._blocked_ips)
        }
    
    def get_threat_level(self) -> str:
        """Genel tehdit seviyesini değerlendir"""
        total = (
            self.stats["port_scans_detected"] +
            self.stats["floods_detected"] * 2 +
            self.stats["brute_forces_detected"] * 2 +
            self.stats["protocol_violations"]
        )
        
        if total == 0:
            return "safe"
        elif total < 5:
            return "low"
        elif total < 15:
            return "medium"
        elif total < 30:
            return "high"
        else:
            return "critical"


class RateLimiter:
    """Oran sınırlayıcı"""
    
    def __init__(self, max_requests: int = 10, window_seconds: float = 1.0):
        self.max_requests = max_requests
        self.window = window_seconds
        self._requests: Dict[str, List[float]] = defaultdict(list)
    
    def is_allowed(self, key: str) -> bool:
        """İstek izin veriliyor mu?"""
        now = time.time()
        requests = self._requests[key]
        
        # Eski istekleri temizle
        requests[:] = [t for t in requests if now - t <= self.window]
        
        if len(requests) >= self.max_requests:
            return False
        
        requests.append(now)
        return True
    
    def get_wait_time(self, key: str) -> float:
        """Beklemesi gereken süre (saniye)"""
        now = time.time()
        requests = self._requests[key]
        requests[:] = [t for t in requests if now - t <= self.window]
        
        if len(requests) < self.max_requests:
            return 0.0
        
        oldest = min(requests)
        return max(0.0, self.window - (now - oldest))
