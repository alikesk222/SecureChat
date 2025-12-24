"""
Gelişmiş Loglama Sistemi
Güvenlik olayları, bağlantılar ve saldırı tespiti için
"""

import sys
from pathlib import Path
from datetime import datetime
from loguru import logger

# Log dizini
LOG_DIR = Path(__file__).parent.parent / "logs"
LOG_DIR.mkdir(exist_ok=True)


def setup_logger(
    name: str = "chat",
    level: str = "DEBUG",
    rotation: str = "10 MB",
    retention: str = "7 days"
) -> None:
    """
    Logger'ı yapılandır
    
    Args:
        name: Log dosyası adı
        level: Minimum log seviyesi
        rotation: Dosya rotasyon boyutu
        retention: Log saklama süresi
    """
    # Varsayılan handler'ı kaldır
    logger.remove()
    
    # Console handler - renkli çıktı
    logger.add(
        sys.stderr,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        level=level,
        colorize=True
    )
    
    # Ana log dosyası
    logger.add(
        LOG_DIR / f"{name}.log",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
        level=level,
        rotation=rotation,
        retention=retention,
        encoding="utf-8"
    )
    
    # Güvenlik olayları için ayrı dosya
    logger.add(
        LOG_DIR / "security.log",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {message}",
        level="WARNING",
        rotation=rotation,
        retention=retention,
        filter=lambda record: "security" in record["extra"],
        encoding="utf-8"
    )
    
    # Bağlantı logları
    logger.add(
        LOG_DIR / "connections.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
        level="INFO",
        rotation=rotation,
        retention=retention,
        filter=lambda record: "connection" in record["extra"],
        encoding="utf-8"
    )


def get_logger(name: str = "chat"):
    """Belirli bir modül için logger döndür"""
    return logger.bind(name=name)


# Özel log fonksiyonları
class SecurityLogger:
    """Güvenlik olayları için özel logger"""
    
    @staticmethod
    def auth_success(ip: str, username: str):
        """Başarılı giriş"""
        logger.bind(security=True).info(
            f"AUTH_SUCCESS | IP: {ip} | User: {username}"
        )
    
    @staticmethod
    def auth_failure(ip: str, username: str, reason: str = ""):
        """Başarısız giriş"""
        logger.bind(security=True).warning(
            f"AUTH_FAILURE | IP: {ip} | User: {username} | Reason: {reason}"
        )
    
    @staticmethod
    def brute_force_detected(ip: str, attempts: int):
        """Brute force saldırısı tespit edildi"""
        logger.bind(security=True).error(
            f"BRUTE_FORCE | IP: {ip} | Attempts: {attempts}"
        )
    
    @staticmethod
    def rate_limit_exceeded(ip: str, username: str):
        """Rate limit aşıldı"""
        logger.bind(security=True).warning(
            f"RATE_LIMIT | IP: {ip} | User: {username}"
        )
    
    @staticmethod
    def suspicious_activity(ip: str, activity: str, details: str = ""):
        """Şüpheli aktivite"""
        logger.bind(security=True).warning(
            f"SUSPICIOUS | IP: {ip} | Activity: {activity} | Details: {details}"
        )
    
    @staticmethod
    def port_scan_detected(ip: str, ports: list):
        """Port taraması tespit edildi"""
        logger.bind(security=True).error(
            f"PORT_SCAN | IP: {ip} | Ports: {ports}"
        )
    
    @staticmethod
    def connection_blocked(ip: str, reason: str):
        """Bağlantı engellendi"""
        logger.bind(security=True).error(
            f"BLOCKED | IP: {ip} | Reason: {reason}"
        )


class ConnectionLogger:
    """Bağlantı olayları için logger"""
    
    @staticmethod
    def client_connected(ip: str, port: int):
        """İstemci bağlandı"""
        logger.bind(connection=True).info(
            f"CONNECTED | {ip}:{port}"
        )
    
    @staticmethod
    def client_disconnected(ip: str, username: str = "?"):
        """İstemci ayrıldı"""
        logger.bind(connection=True).info(
            f"DISCONNECTED | {ip} | User: {username}"
        )
    
    @staticmethod
    def room_joined(username: str, room: str):
        """Odaya katıldı"""
        logger.bind(connection=True).info(
            f"ROOM_JOIN | User: {username} | Room: {room}"
        )
    
    @staticmethod
    def room_left(username: str, room: str):
        """Odadan ayrıldı"""
        logger.bind(connection=True).info(
            f"ROOM_LEAVE | User: {username} | Room: {room}"
        )


# Global logger instances
security_log = SecurityLogger()
connection_log = ConnectionLogger()
