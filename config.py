"""
SecureChat Configuration Module
Merkezi konfigürasyon yönetimi
"""

import os
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path

from dotenv import load_dotenv


# .env dosyasını yükle
load_dotenv()


def get_bool(key: str, default: bool = False) -> bool:
    """Ortam değişkeninden boolean değer al"""
    value = os.getenv(key, str(default)).lower()
    return value in ("true", "1", "yes", "on")


def get_int(key: str, default: int = 0) -> int:
    """Ortam değişkeninden integer değer al"""
    try:
        return int(os.getenv(key, str(default)))
    except ValueError:
        return default


def get_float(key: str, default: float = 0.0) -> float:
    """Ortam değişkeninden float değer al"""
    try:
        return float(os.getenv(key, str(default)))
    except ValueError:
        return default


@dataclass
class ServerConfig:
    """Sunucu konfigürasyonu"""
    host: str = field(default_factory=lambda: os.getenv("CHAT_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: get_int("CHAT_PORT", 8765))
    
    # TLS
    tls_enabled: bool = field(default_factory=lambda: get_bool("CHAT_TLS", False))
    tls_cert: Optional[str] = field(default_factory=lambda: os.getenv("CHAT_TLS_CERT"))
    tls_key: Optional[str] = field(default_factory=lambda: os.getenv("CHAT_TLS_KEY"))
    
    # Database
    db_path: str = field(default_factory=lambda: os.getenv("CHAT_DB", "chat.db"))


@dataclass
class SecurityConfig:
    """Güvenlik konfigürasyonu"""
    # Rate Limiting
    rate_limit_messages: int = field(default_factory=lambda: get_int("RATE_LIMIT_MESSAGES", 5))
    rate_limit_window: float = field(default_factory=lambda: get_float("RATE_LIMIT_WINDOW", 2.0))
    
    # Anomali Tespit
    port_scan_threshold: int = field(default_factory=lambda: get_int("ANOMALY_PORT_SCAN_THRESHOLD", 5))
    port_scan_window: float = field(default_factory=lambda: get_float("ANOMALY_PORT_SCAN_WINDOW", 60.0))
    flood_threshold: int = field(default_factory=lambda: get_int("ANOMALY_FLOOD_THRESHOLD", 20))
    flood_window: float = field(default_factory=lambda: get_float("ANOMALY_FLOOD_WINDOW", 10.0))
    brute_force_threshold: int = field(default_factory=lambda: get_int("ANOMALY_BRUTE_FORCE_THRESHOLD", 5))
    brute_force_window: float = field(default_factory=lambda: get_float("ANOMALY_BRUTE_FORCE_WINDOW", 300.0))


@dataclass
class EncryptionConfig:
    """Şifreleme konfigürasyonu"""
    enabled: bool = field(default_factory=lambda: get_bool("ENCRYPTION_ENABLED", True))
    rsa_key_size: int = field(default_factory=lambda: get_int("ENCRYPTION_RSA_KEY_SIZE", 2048))


@dataclass
class LogConfig:
    """Loglama konfigürasyonu"""
    level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    file: str = field(default_factory=lambda: os.getenv("LOG_FILE", "logs/securechat.log"))
    rotation: str = field(default_factory=lambda: os.getenv("LOG_ROTATION", "10 MB"))
    retention: str = field(default_factory=lambda: os.getenv("LOG_RETENTION", "7 days"))


@dataclass
class AppConfig:
    """Ana uygulama konfigürasyonu"""
    server: ServerConfig = field(default_factory=ServerConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    encryption: EncryptionConfig = field(default_factory=EncryptionConfig)
    log: LogConfig = field(default_factory=LogConfig)
    
    debug: bool = field(default_factory=lambda: get_bool("DEBUG", False))
    
    # Proje yolları
    @property
    def root_dir(self) -> Path:
        return Path(__file__).parent.absolute()
    
    @property
    def logs_dir(self) -> Path:
        path = self.root_dir / "logs"
        path.mkdir(exist_ok=True)
        return path
    
    @property
    def certs_dir(self) -> Path:
        path = self.root_dir / "certs"
        path.mkdir(exist_ok=True)
        return path
    
    def validate(self) -> list[str]:
        """Konfigürasyonu doğrula, hataları döndür"""
        errors = []
        
        # Port kontrolü
        if not (1 <= self.server.port <= 65535):
            errors.append(f"Geçersiz port numarası: {self.server.port}")
        
        # TLS kontrolü
        if self.server.tls_enabled:
            if not self.server.tls_cert:
                errors.append("TLS etkin ama sertifika belirtilmedi (CHAT_TLS_CERT)")
            elif not Path(self.server.tls_cert).exists():
                errors.append(f"TLS sertifika dosyası bulunamadı: {self.server.tls_cert}")
            
            if not self.server.tls_key:
                errors.append("TLS etkin ama anahtar belirtilmedi (CHAT_TLS_KEY)")
            elif not Path(self.server.tls_key).exists():
                errors.append(f"TLS anahtar dosyası bulunamadı: {self.server.tls_key}")
        
        # RSA key size kontrolü
        if self.encryption.rsa_key_size not in (2048, 3072, 4096):
            errors.append(f"Geçersiz RSA anahtar boyutu: {self.encryption.rsa_key_size}")
        
        return errors
    
    def to_dict(self) -> dict:
        """Konfigürasyonu dict olarak döndür"""
        return {
            "server": {
                "host": self.server.host,
                "port": self.server.port,
                "tls_enabled": self.server.tls_enabled,
                "db_path": self.server.db_path,
            },
            "security": {
                "rate_limit_messages": self.security.rate_limit_messages,
                "rate_limit_window": self.security.rate_limit_window,
                "port_scan_threshold": self.security.port_scan_threshold,
                "flood_threshold": self.security.flood_threshold,
                "brute_force_threshold": self.security.brute_force_threshold,
            },
            "encryption": {
                "enabled": self.encryption.enabled,
                "rsa_key_size": self.encryption.rsa_key_size,
            },
            "log": {
                "level": self.log.level,
                "file": self.log.file,
            },
            "debug": self.debug,
        }
    
    def print_config(self):
        """Konfigürasyonu konsola yazdır"""
        print("╔══════════════════════════════════════════════════════════════╗")
        print("║             SecureChat Configuration                         ║")
        print("╠══════════════════════════════════════════════════════════════╣")
        print(f"║  Server:     {self.server.host}:{self.server.port:<25}       ║")
        print(f"║  TLS:        {'Enabled' if self.server.tls_enabled else 'Disabled':<25}              ║")
        print(f"║  Database:   {self.server.db_path:<25}              ║")
        print(f"║  Encryption: {'Enabled' if self.encryption.enabled else 'Disabled':<25}              ║")
        print(f"║  Debug:      {'Yes' if self.debug else 'No':<25}                  ║")
        print("╚══════════════════════════════════════════════════════════════╝")


# Global config instance
config = AppConfig()


# Convenience accessors
def get_server_config() -> ServerConfig:
    return config.server


def get_security_config() -> SecurityConfig:
    return config.security


def get_encryption_config() -> EncryptionConfig:
    return config.encryption


def get_log_config() -> LogConfig:
    return config.log
