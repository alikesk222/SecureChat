"""
Framing Module Tests
Mesaj protokolü testleri
"""

import pytest
import asyncio
from io import BytesIO
from common.framing import read_message, write_message


class MockStreamReader:
    """Test için mock StreamReader"""
    
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
    
    async def readexactly(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise asyncio.IncompleteReadError(self.data[self.pos:], n)
        result = self.data[self.pos:self.pos + n]
        self.pos += n
        return result


class MockStreamWriter:
    """Test için mock StreamWriter"""
    
    def __init__(self):
        self.buffer = bytearray()
    
    def write(self, data: bytes):
        self.buffer.extend(data)
    
    async def drain(self):
        pass
    
    def get_data(self) -> bytes:
        return bytes(self.buffer)


class TestFraming:
    """Mesaj framing testleri"""
    
    @pytest.mark.asyncio
    async def test_write_read_simple_message(self):
        """Basit mesaj yazma ve okuma testi"""
        writer = MockStreamWriter()
        original = {"type": "test", "data": "hello"}
        
        await write_message(writer, original)
        
        reader = MockStreamReader(writer.get_data())
        received = await read_message(reader)
        
        assert received == original
    
    @pytest.mark.asyncio
    async def test_write_read_complex_message(self):
        """Karmaşık mesaj testi"""
        writer = MockStreamWriter()
        original = {
            "type": "message.room",
            "room": "general",
            "from": "test_user",
            "payload": "Merhaba Dünya! 🎉",
            "encrypted": True,
            "metadata": {
                "timestamp": "2024-01-01T12:00:00",
                "version": 1
            }
        }
        
        await write_message(writer, original)
        
        reader = MockStreamReader(writer.get_data())
        received = await read_message(reader)
        
        assert received == original
    
    @pytest.mark.asyncio
    async def test_unicode_message(self):
        """Unicode karakterli mesaj testi"""
        writer = MockStreamWriter()
        original = {
            "type": "test",
            "text": "Türkçe karakterler: şçğüöıİ 中文 日本語 🔐🎉"
        }
        
        await write_message(writer, original)
        
        reader = MockStreamReader(writer.get_data())
        received = await read_message(reader)
        
        assert received == original
    
    @pytest.mark.asyncio
    async def test_empty_payload(self):
        """Boş payload testi"""
        writer = MockStreamWriter()
        original = {"type": "ping"}
        
        await write_message(writer, original)
        
        reader = MockStreamReader(writer.get_data())
        received = await read_message(reader)
        
        assert received == original
    
    @pytest.mark.asyncio
    async def test_large_message(self):
        """Büyük mesaj testi"""
        writer = MockStreamWriter()
        original = {
            "type": "data",
            "payload": "x" * 100000  # 100KB
        }
        
        await write_message(writer, original)
        
        reader = MockStreamReader(writer.get_data())
        received = await read_message(reader)
        
        assert received == original
    
    @pytest.mark.asyncio
    async def test_multiple_messages(self):
        """Ardışık mesajlar testi"""
        writer = MockStreamWriter()
        messages = [
            {"type": "msg1", "data": "first"},
            {"type": "msg2", "data": "second"},
            {"type": "msg3", "data": "third"},
        ]
        
        for msg in messages:
            await write_message(writer, msg)
        
        reader = MockStreamReader(writer.get_data())
        
        for expected in messages:
            received = await read_message(reader)
            assert received == expected
    
    @pytest.mark.asyncio
    async def test_incomplete_read_error(self):
        """Eksik veri hatası testi"""
        # Sadece 2 byte header (4 byte olmalı)
        reader = MockStreamReader(b"\x00\x00")
        
        with pytest.raises(asyncio.IncompleteReadError):
            await read_message(reader)
    
    @pytest.mark.asyncio
    async def test_message_header_format(self):
        """Mesaj header formatı testi"""
        writer = MockStreamWriter()
        original = {"type": "test"}
        
        await write_message(writer, original)
        data = writer.get_data()
        
        # İlk 4 byte header olmalı (big-endian length)
        header = data[:4]
        length = int.from_bytes(header, byteorder="big")
        
        # Payload uzunluğu doğru olmalı
        assert len(data) == 4 + length
