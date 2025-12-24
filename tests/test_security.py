"""
Security Module Tests
Anomali tespiti ve rate limiting testleri
"""

import pytest
import time
from security.anomaly_detector import AnomalyDetector, RateLimiter, ThreatAlert


class TestAnomalyDetector:
    """Anomali tespit sistemi testleri"""
    
    @pytest.fixture
    def detector(self):
        """Test için AnomalyDetector instance"""
        return AnomalyDetector(
            port_scan_threshold=3,
            port_scan_window=10.0,
            flood_threshold=5,
            flood_window=5.0,
            brute_force_threshold=3,
            brute_force_window=60.0,
            protocol_error_threshold=5,
            protocol_error_window=30.0
        )
    
    def test_normal_connection(self, detector):
        """Normal bağlantı kaydı testi"""
        result = detector.record_connection("192.168.1.100", 8765)
        
        assert result is None  # Tehdit yok
        assert not detector.is_blocked("192.168.1.100")
    
    def test_port_scan_detection(self, detector):
        """Port taraması tespiti testi"""
        ip = "192.168.1.101"
        
        # Farklı portlara bağlantı dene
        detector.record_connection(ip, 22)
        detector.record_connection(ip, 80)
        result = detector.record_connection(ip, 443)  # Threshold: 3
        
        assert result is not None
        assert result.threat_type == "port_scan"
        assert result.severity == "high"
        assert detector.is_blocked(ip)
    
    def test_flood_detection(self, detector):
        """Flood saldırısı tespiti testi"""
        ip = "192.168.1.102"
        
        # Aynı porta çok fazla bağlantı
        for i in range(4):
            detector.record_connection(ip, 8765)
        
        result = detector.record_connection(ip, 8765)  # Threshold: 5
        
        assert result is not None
        assert result.threat_type == "flood"
        assert result.severity == "critical"
    
    def test_brute_force_detection(self, detector):
        """Brute-force saldırısı tespiti testi"""
        ip = "192.168.1.103"
        
        # Başarısız auth denemeleri
        detector.record_auth_failure(ip, "user1")
        detector.record_auth_failure(ip, "user2")
        result = detector.record_auth_failure(ip, "user3")  # Threshold: 3
        
        assert result is not None
        assert result.threat_type == "brute_force"
        assert result.severity == "critical"
    
    def test_protocol_error_detection(self, detector):
        """Protokol ihlali tespiti testi"""
        ip = "192.168.1.104"
        
        for i in range(4):
            detector.record_protocol_error(ip, "ERR_FORMAT")
        
        result = detector.record_protocol_error(ip, "ERR_FORMAT")  # Threshold: 5
        
        assert result is not None
        assert result.threat_type == "protocol_violation"
        assert result.severity == "medium"
    
    def test_blocked_ip_connection(self, detector):
        """Engelli IP bağlantı denemesi testi"""
        ip = "192.168.1.105"
        
        # IP'yi engelle
        detector.block_ip(ip, duration=3600)
        
        result = detector.record_connection(ip, 8765)
        
        assert result is not None
        assert result.threat_type == "blocked"
    
    def test_unblock_ip(self, detector):
        """IP engel kaldırma testi"""
        ip = "192.168.1.106"
        
        detector.block_ip(ip)
        assert detector.is_blocked(ip)
        
        detector.unblock_ip(ip)
        assert not detector.is_blocked(ip)
    
    def test_get_blocked_ips(self, detector):
        """Engelli IP listesi testi"""
        detector.block_ip("10.0.0.1", duration=3600)
        detector.block_ip("10.0.0.2", duration=7200)
        
        blocked = detector.get_blocked_ips()
        
        assert "10.0.0.1" in blocked
        assert "10.0.0.2" in blocked
        assert blocked["10.0.0.1"] <= 3600
        assert blocked["10.0.0.2"] <= 7200
    
    def test_stats(self, detector):
        """İstatistik testi"""
        ip = "192.168.1.107"
        
        # Port taraması tetikle
        for port in [22, 80, 443]:
            detector.record_connection(ip, port)
        
        stats = detector.get_stats()
        
        assert stats["port_scans_detected"] >= 1
        assert stats["total_blocked"] >= 1
        assert "currently_blocked" in stats
    
    def test_threat_level(self, detector):
        """Tehdit seviyesi değerlendirme testi"""
        level = detector.get_threat_level()
        assert level == "safe"
        
        # Bazı saldırılar tetikle
        for port in [22, 80, 443]:
            detector.record_connection("192.168.1.108", port)
        
        level = detector.get_threat_level()
        assert level in ["low", "medium", "high", "critical"]
    
    def test_alert_callback(self, detector):
        """Alert callback testi"""
        alerts = []
        
        def on_alert(alert: ThreatAlert):
            alerts.append(alert)
        
        detector.register_alert_callback(on_alert)
        
        # Port taraması tetikle
        ip = "192.168.1.109"
        for port in [22, 80, 443]:
            detector.record_connection(ip, port)
        
        assert len(alerts) >= 1
        assert alerts[0].threat_type == "port_scan"


class TestRateLimiter:
    """Rate limiter testleri"""
    
    def test_allow_under_limit(self):
        """Limit altında isteklere izin verilmeli"""
        limiter = RateLimiter(max_requests=5, window_seconds=10.0)
        
        for i in range(5):
            assert limiter.is_allowed("user1") is True
    
    def test_block_over_limit(self):
        """Limit aşıldığında engellenmeli"""
        limiter = RateLimiter(max_requests=3, window_seconds=10.0)
        
        # İlk 3 istek kabul edilmeli
        for i in range(3):
            assert limiter.is_allowed("user1") is True
        
        # 4. istek reddedilmeli
        assert limiter.is_allowed("user1") is False
    
    def test_different_keys_independent(self):
        """Farklı anahtarlar bağımsız olmalı"""
        limiter = RateLimiter(max_requests=2, window_seconds=10.0)
        
        # User1 için 2 istek
        limiter.is_allowed("user1")
        limiter.is_allowed("user1")
        assert limiter.is_allowed("user1") is False
        
        # User2 hala izin verilmeli
        assert limiter.is_allowed("user2") is True
    
    def test_get_wait_time(self):
        """Bekleme süresi hesaplama testi"""
        limiter = RateLimiter(max_requests=2, window_seconds=5.0)
        
        # Limit dolmadan bekleme süresi 0 olmalı
        assert limiter.get_wait_time("user1") == 0.0
        
        limiter.is_allowed("user1")
        limiter.is_allowed("user1")
        
        # Limit dolduktan sonra bekleme süresi > 0 olmalı
        wait_time = limiter.get_wait_time("user1")
        assert wait_time > 0
        assert wait_time <= 5.0
