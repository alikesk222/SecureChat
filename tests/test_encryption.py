"""
Encryption Module Tests
AES-256-GCM ve RSA-2048 şifreleme testleri
"""

import pytest
from encryption.aes import AESCipher, encrypt_message, decrypt_message, generate_room_key
from encryption.rsa import RSAKeyPair, exchange_session_key, receive_session_key
from encryption.crypto_handler import CryptoHandler, RoomCryptoManager


class TestAESCipher:
    """AES-256-GCM şifreleme testleri"""
    
    def test_encrypt_decrypt_string(self, sample_message):
        """String şifreleme ve çözme testi"""
        cipher = AESCipher()
        encrypted = cipher.encrypt(sample_message)
        decrypted = cipher.decrypt(encrypted)
        
        assert decrypted == sample_message
        assert encrypted != sample_message
    
    def test_encrypt_decrypt_bytes(self):
        """Bytes şifreleme ve çözme testi"""
        cipher = AESCipher()
        original = b"Binary data test"
        
        encrypted = cipher.encrypt(original)
        decrypted = cipher.decrypt(encrypted)
        
        assert decrypted == original.decode('utf-8')
    
    def test_different_nonce_each_encryption(self, sample_message):
        """Her şifrelemede farklı nonce kullanıldığını doğrula"""
        cipher = AESCipher()
        
        encrypted1 = cipher.encrypt(sample_message)
        encrypted2 = cipher.encrypt(sample_message)
        
        # Aynı mesaj, farklı şifreli çıktı (farklı nonce)
        assert encrypted1 != encrypted2
        
        # İkisi de doğru çözülmeli
        assert cipher.decrypt(encrypted1) == sample_message
        assert cipher.decrypt(encrypted2) == sample_message
    
    def test_key_size_validation(self):
        """Geçersiz anahtar boyutu kontrolü"""
        with pytest.raises(ValueError):
            AESCipher(key=b"short_key")
    
    def test_from_password(self):
        """Şifreden anahtar türetme testi"""
        password = "güçlü_şifre_123!"
        
        cipher1, salt = AESCipher.from_password(password)
        cipher2, _ = AESCipher.from_password(password, salt=salt)
        
        # Aynı şifre ve salt ile aynı anahtar üretilmeli
        assert cipher1.key == cipher2.key
    
    def test_base64_key_export_import(self):
        """Base64 anahtar export/import testi"""
        cipher1 = AESCipher()
        key_b64 = cipher1.get_key_base64()
        
        cipher2 = AESCipher.from_base64_key(key_b64)
        
        assert cipher1.key == cipher2.key
    
    def test_associated_data(self, sample_message):
        """AAD (Associated Additional Data) testi"""
        cipher = AESCipher()
        aad = b"room:general"
        
        encrypted = cipher.encrypt(sample_message, associated_data=aad)
        decrypted = cipher.decrypt(encrypted, associated_data=aad)
        
        assert decrypted == sample_message
        
        # Yanlış AAD ile çözme başarısız olmalı
        with pytest.raises(Exception):
            cipher.decrypt(encrypted, associated_data=b"wrong_aad")


class TestRSAKeyPair:
    """RSA-2048 şifreleme testleri"""
    
    def test_encrypt_decrypt(self):
        """RSA şifreleme ve çözme testi"""
        keypair = RSAKeyPair(key_size=2048)
        original = "AES-SESSION-KEY-12345678"
        
        encrypted = keypair.encrypt(original)
        decrypted = keypair.decrypt(encrypted).decode()
        
        assert decrypted == original
        assert encrypted != original
    
    def test_sign_verify(self, sample_message):
        """Dijital imza testi"""
        keypair = RSAKeyPair(key_size=2048)
        
        signature = keypair.sign(sample_message)
        is_valid = keypair.verify(sample_message, signature)
        
        assert is_valid is True
    
    def test_verify_invalid_signature(self, sample_message):
        """Geçersiz imza doğrulama testi"""
        keypair = RSAKeyPair(key_size=2048)
        
        signature = keypair.sign(sample_message)
        is_valid = keypair.verify("tampered message", signature)
        
        assert is_valid is False
    
    def test_public_key_pem_export(self):
        """Public key PEM export testi"""
        keypair = RSAKeyPair(key_size=2048)
        pem = keypair.get_public_pem()
        
        assert b"BEGIN PUBLIC KEY" in pem
        assert b"END PUBLIC KEY" in pem
    
    def test_private_key_pem_export(self):
        """Private key PEM export testi"""
        keypair = RSAKeyPair(key_size=2048)
        pem = keypair.get_private_pem()
        
        assert b"BEGIN PRIVATE KEY" in pem
        assert b"END PRIVATE KEY" in pem
    
    def test_public_only_encryption(self):
        """Sadece public key ile şifreleme testi"""
        keypair1 = RSAKeyPair(key_size=2048)
        public_pem = keypair1.get_public_pem()
        
        # Sadece public key ile yeni instance
        keypair2 = RSAKeyPair.public_only(public_pem)
        
        # Public key ile şifreleme yapılabilmeli
        encrypted = keypair2.encrypt("secret")
        
        # Original private key ile çözülebilmeli
        decrypted = keypair1.decrypt(encrypted).decode()
        assert decrypted == "secret"
        
        # Public-only instance ile çözme başarısız olmalı
        with pytest.raises(ValueError):
            keypair2.decrypt(encrypted)


class TestCryptoHandler:
    """CryptoHandler E2E şifreleme testleri"""
    
    def test_session_establishment(self):
        """Oturum kurma testi (Client-Server simülasyonu)"""
        # Server tarafı
        server_handler = CryptoHandler()
        server_pubkey = server_handler.get_public_key_pem()
        
        # Client tarafı
        client_handler = CryptoHandler()
        encrypted_session_key = client_handler.initiate_session(server_pubkey)
        
        # Server session key'i kabul et
        success = server_handler.accept_session(encrypted_session_key)
        
        assert success is True
        assert client_handler.is_session_established()
        assert server_handler.is_session_established()
    
    def test_encrypted_communication(self, sample_message):
        """Şifreli iletişim testi"""
        # Oturum kur
        server_handler = CryptoHandler()
        client_handler = CryptoHandler()
        
        encrypted_key = client_handler.initiate_session(server_handler.get_public_key_pem())
        server_handler.accept_session(encrypted_key)
        
        # Client -> Server
        encrypted = client_handler.encrypt(sample_message)
        decrypted = server_handler.decrypt(encrypted)
        
        assert decrypted == sample_message
        
        # Server -> Client
        response = "Mesaj alındı!"
        encrypted_response = server_handler.encrypt(response)
        decrypted_response = client_handler.decrypt(encrypted_response)
        
        assert decrypted_response == response
    
    def test_session_not_established_error(self, sample_message):
        """Oturum kurulmadan şifreleme hatası testi"""
        handler = CryptoHandler()
        
        with pytest.raises(RuntimeError):
            handler.encrypt(sample_message)
        
        with pytest.raises(RuntimeError):
            handler.decrypt("encrypted_data")


class TestRoomCryptoManager:
    """Oda bazlı şifreleme testleri"""
    
    def test_create_room_key(self, sample_room):
        """Oda anahtarı oluşturma testi"""
        manager = RoomCryptoManager()
        key_b64 = manager.create_room_key(sample_room)
        
        assert key_b64 is not None
        assert len(key_b64) > 0
        assert manager.has_room_key(sample_room)
    
    def test_encrypt_decrypt_for_room(self, sample_room, sample_message):
        """Oda için şifreleme/çözme testi"""
        manager = RoomCryptoManager()
        manager.create_room_key(sample_room)
        
        encrypted = manager.encrypt_for_room(sample_room, sample_message)
        decrypted = manager.decrypt_from_room(sample_room, encrypted)
        
        assert decrypted == sample_message
    
    def test_key_sharing_between_clients(self, sample_room, sample_message):
        """İstemciler arası anahtar paylaşımı testi"""
        # Client 1 oda anahtarı oluşturur
        manager1 = RoomCryptoManager()
        key_b64 = manager1.create_room_key(sample_room)
        
        # Client 2 anahtarı alır
        manager2 = RoomCryptoManager()
        manager2.set_room_key(sample_room, key_b64)
        
        # Client 1 şifreler
        encrypted = manager1.encrypt_for_room(sample_room, sample_message)
        
        # Client 2 çözer
        decrypted = manager2.decrypt_from_room(sample_room, encrypted)
        
        assert decrypted == sample_message
    
    def test_missing_room_key_error(self, sample_message):
        """Eksik oda anahtarı hatası testi"""
        manager = RoomCryptoManager()
        
        with pytest.raises(KeyError):
            manager.encrypt_for_room("nonexistent_room", sample_message)


class TestHelperFunctions:
    """Yardımcı fonksiyon testleri"""
    
    def test_generate_room_key(self):
        """generate_room_key fonksiyon testi"""
        key = generate_room_key()
        
        assert key is not None
        assert len(key) > 0
    
    def test_encrypt_decrypt_message(self, sample_message):
        """encrypt_message/decrypt_message fonksiyon testi"""
        room_key = generate_room_key()
        
        encrypted = encrypt_message(sample_message, room_key)
        decrypted = decrypt_message(encrypted, room_key)
        
        assert decrypted == sample_message
    
    def test_exchange_session_key(self):
        """Session key değişimi fonksiyon testi"""
        keypair = RSAKeyPair(key_size=2048)
        session_key = b"12345678901234567890123456789012"  # 32 bytes
        
        encrypted = exchange_session_key(keypair.get_public_pem(), session_key)
        decrypted = receive_session_key(encrypted, keypair)
        
        assert decrypted == session_key
