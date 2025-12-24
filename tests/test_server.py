"""
Server Module Tests
Chat sunucusu testleri
"""

import pytest
import asyncio
import tempfile
import os

from server.main import ChatServer
from server.auth_db import init_db, get_or_create_user, create_session
from common.framing import read_message, write_message


class TestChatServer:
    """ChatServer sınıfı testleri"""
    
    @pytest.fixture
    def server(self):
        """Test için ChatServer instance"""
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            db_path = f.name
        
        server = ChatServer(
            host="127.0.0.1",
            port=0,  # Random port
            use_tls=False,
            db_path=db_path
        )
        
        yield server
        
        # Cleanup
        try:
            os.unlink(db_path)
        except:
            pass
    
    def test_server_initialization(self, server):
        """Sunucu başlatma testi"""
        assert server.host == "127.0.0.1"
        assert server.use_tls is False
        assert len(server.clients) == 0
        assert len(server.rooms) == 0
    
    def test_rate_limit_default(self, server):
        """Varsayılan rate limit testi"""
        assert server.msg_rate_limit == (5, 2.0)
    
    def test_ssl_context_disabled(self, server):
        """TLS kapalıyken SSL context None olmalı"""
        ctx = server._ssl_context()
        assert ctx is None
    
    def test_ssl_context_enabled_no_certs(self):
        """TLS açık ama sertifika yoksa hata vermeli"""
        server = ChatServer(
            host="127.0.0.1",
            port=8765,
            use_tls=True,
            certfile=None,
            keyfile=None
        )
        
        with pytest.raises(RuntimeError):
            server._ssl_context()


class TestAuthDatabase:
    """Kimlik doğrulama veritabanı testleri"""
    
    @pytest.fixture
    async def db(self):
        """Test için veritabanı bağlantısı"""
        import aiosqlite
        
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            db_path = f.name
        
        db = await aiosqlite.connect(db_path)
        await init_db(db)
        
        yield db
        
        await db.close()
        try:
            os.unlink(db_path)
        except:
            pass
    
    @pytest.mark.asyncio
    async def test_create_user(self, db):
        """Kullanıcı oluşturma testi"""
        user_id = await get_or_create_user(db, "test_user")
        
        assert user_id is not None
        assert user_id > 0
    
    @pytest.mark.asyncio
    async def test_get_existing_user(self, db):
        """Mevcut kullanıcıyı getirme testi"""
        user_id1 = await get_or_create_user(db, "existing_user")
        user_id2 = await get_or_create_user(db, "existing_user")
        
        # Aynı kullanıcı, aynı ID
        assert user_id1 == user_id2
    
    @pytest.mark.asyncio
    async def test_create_session(self, db):
        """Oturum oluşturma testi"""
        user_id = await get_or_create_user(db, "session_user")
        session_id = await create_session(db, user_id)
        
        assert session_id is not None
        assert len(session_id) > 0


class TestRateLimiting:
    """Sunucu rate limiting testleri"""
    
    @pytest.fixture
    def server(self):
        """Test için ChatServer instance"""
        return ChatServer(
            host="127.0.0.1",
            port=8765,
            use_tls=False
        )
    
    def test_allow_message_under_limit(self, server):
        """Limit altında mesaja izin verilmeli"""
        # Mock writer
        class MockWriter:
            pass
        
        writer = MockWriter()
        
        # İlk 5 mesaj kabul edilmeli (varsayılan limit)
        for i in range(5):
            assert server._allow_message(writer) is True
    
    def test_block_message_over_limit(self, server):
        """Limit aşıldığında engellenmeli"""
        class MockWriter:
            pass
        
        writer = MockWriter()
        
        # 5 mesaj kabul et
        for i in range(5):
            server._allow_message(writer)
        
        # 6. mesaj reddedilmeli
        assert server._allow_message(writer) is False


class TestRoomManagement:
    """Oda yönetimi testleri"""
    
    @pytest.fixture
    def server(self):
        """Test için ChatServer instance"""
        return ChatServer(
            host="127.0.0.1",
            port=8765,
            use_tls=False
        )
    
    def test_room_usernames_empty(self, server):
        """Boş oda kullanıcı listesi testi"""
        users = server._room_usernames("nonexistent_room")
        assert users == []
    
    def test_ids_track_error(self, server):
        """Protokol hatası takibi testi"""
        class MockWriter:
            pass
        
        writer = MockWriter()
        
        # İlk 8 hata kabul edilmeli
        for i in range(8):
            assert server._ids_track_error(writer) is True
        
        # 9. hata reddedilmeli
        assert server._ids_track_error(writer) is False
