"""
Crypto Handler - E2E Şifreleme Oturum Yöneticisi
RSA anahtar değişimi ve AES oturum şifrelemesi
"""

import base64
from typing import Optional, Tuple
from dataclasses import dataclass, field

from encryption.aes import AESCipher
from encryption.rsa import RSAKeyPair


@dataclass
class CryptoSession:
    """Şifreli oturum bilgisi"""
    session_id: str
    aes_cipher: AESCipher
    peer_public_key: Optional[bytes] = None
    is_established: bool = False


class CryptoHandler:
    """
    E2E Şifreleme Yöneticisi
    
    Kullanım (Client):
        handler = CryptoHandler()
        
        # 1. Sunucudan public key al
        server_pub_key = ...  # from server
        
        # 2. Session key oluştur ve şifrele
        encrypted_session_key = handler.initiate_session(server_pub_key)
        
        # 3. Şifreli session key'i sunucuya gönder
        send_to_server(encrypted_session_key)
        
        # 4. Mesaj gönder/al
        encrypted = handler.encrypt("Merhaba")
        decrypted = handler.decrypt(encrypted)
    
    Kullanım (Server):
        handler = CryptoHandler()
        
        # 1. Public key'i client'a gönder
        public_key = handler.get_public_key_pem()
        send_to_client(public_key)
        
        # 2. Client'tan şifreli session key al
        encrypted_session_key = ...  # from client
        handler.accept_session(encrypted_session_key)
        
        # 3. Mesaj gönder/al
        encrypted = handler.encrypt("Merhaba")
        decrypted = handler.decrypt(encrypted)
    """
    
    def __init__(self, rsa_key_size: int = 2048):
        """
        Args:
            rsa_key_size: RSA anahtar boyutu (2048 veya 4096)
        """
        self.rsa_keypair = RSAKeyPair(key_size=rsa_key_size)
        self._session: Optional[CryptoSession] = None
    
    def get_public_key_pem(self) -> bytes:
        """Kendi public key'imizi PEM formatında döndür"""
        return self.rsa_keypair.get_public_pem()
    
    def get_public_key_b64(self) -> str:
        """Kendi public key'imizi base64 formatında döndür (JSON için)"""
        return base64.b64encode(self.rsa_keypair.get_public_pem()).decode('ascii')
    
    def initiate_session(self, peer_public_key_pem: bytes) -> str:
        """
        Oturum başlat (Client tarafı)
        
        Args:
            peer_public_key_pem: Sunucunun public key'i (PEM bytes)
            
        Returns:
            Base64 kodlanmış şifreli session key (sunucuya gönderilecek)
        """
        # Yeni AES session key oluştur
        aes_cipher = AESCipher()
        
        # Sunucunun public key'i ile session key'i şifrele
        peer_keypair = RSAKeyPair.public_only(peer_public_key_pem)
        encrypted_session_key = peer_keypair.encrypt(aes_cipher.key)
        
        # Session bilgisini kaydet
        self._session = CryptoSession(
            session_id=base64.b64encode(aes_cipher.key[:8]).decode('ascii'),
            aes_cipher=aes_cipher,
            peer_public_key=peer_public_key_pem,
            is_established=True
        )
        
        return encrypted_session_key
    
    def initiate_session_b64(self, peer_public_key_b64: str) -> str:
        """Base64 formatında public key ile oturum başlat"""
        peer_public_key_pem = base64.b64decode(peer_public_key_b64.encode('ascii'))
        return self.initiate_session(peer_public_key_pem)
    
    def accept_session(self, encrypted_session_key: str) -> bool:
        """
        Oturumu kabul et (Server tarafı)
        
        Args:
            encrypted_session_key: Base64 kodlanmış şifreli session key
            
        Returns:
            True eğer başarılı
        """
        try:
            # Session key'i çöz
            session_key = self.rsa_keypair.decrypt(encrypted_session_key)
            
            # AES cipher oluştur
            aes_cipher = AESCipher(key=session_key)
            
            # Session bilgisini kaydet
            self._session = CryptoSession(
                session_id=base64.b64encode(session_key[:8]).decode('ascii'),
                aes_cipher=aes_cipher,
                is_established=True
            )
            
            return True
        except Exception:
            return False
    
    def encrypt(self, plaintext: str) -> str:
        """
        Mesajı şifrele
        
        Args:
            plaintext: Şifrelenecek metin
            
        Returns:
            Base64 kodlanmış şifreli metin
            
        Raises:
            RuntimeError: Oturum kurulmamışsa
        """
        if not self._session or not self._session.is_established:
            raise RuntimeError("Şifreleme oturumu kurulmamış")
        
        return self._session.aes_cipher.encrypt(plaintext)
    
    def decrypt(self, ciphertext: str) -> str:
        """
        Şifreli mesajı çöz
        
        Args:
            ciphertext: Base64 kodlanmış şifreli metin
            
        Returns:
            Çözülmüş metin
            
        Raises:
            RuntimeError: Oturum kurulmamışsa
        """
        if not self._session or not self._session.is_established:
            raise RuntimeError("Şifreleme oturumu kurulmamış")
        
        return self._session.aes_cipher.decrypt(ciphertext)
    
    def is_session_established(self) -> bool:
        """Oturum kurulmuş mu?"""
        return self._session is not None and self._session.is_established
    
    def get_session_id(self) -> Optional[str]:
        """Oturum ID'sini döndür"""
        return self._session.session_id if self._session else None
    
    def close_session(self):
        """Oturumu kapat"""
        self._session = None


class RoomCryptoManager:
    """
    Oda bazlı şifreleme yöneticisi
    Her oda için ayrı AES anahtarı
    """
    
    def __init__(self):
        self._room_keys: dict[str, AESCipher] = {}
    
    def create_room_key(self, room_name: str) -> str:
        """Yeni oda anahtarı oluştur ve base64 döndür"""
        cipher = AESCipher()
        self._room_keys[room_name] = cipher
        return cipher.get_key_base64()
    
    def set_room_key(self, room_name: str, key_b64: str):
        """Oda anahtarını ayarla"""
        self._room_keys[room_name] = AESCipher.from_base64_key(key_b64)
    
    def has_room_key(self, room_name: str) -> bool:
        """Oda anahtarı var mı?"""
        return room_name in self._room_keys
    
    def encrypt_for_room(self, room_name: str, plaintext: str) -> str:
        """Oda için mesaj şifrele"""
        if room_name not in self._room_keys:
            raise KeyError(f"Oda anahtarı bulunamadı: {room_name}")
        return self._room_keys[room_name].encrypt(plaintext)
    
    def decrypt_from_room(self, room_name: str, ciphertext: str) -> str:
        """Oda mesajını çöz"""
        if room_name not in self._room_keys:
            raise KeyError(f"Oda anahtarı bulunamadı: {room_name}")
        return self._room_keys[room_name].decrypt(ciphertext)
    
    def get_room_key_b64(self, room_name: str) -> Optional[str]:
        """Oda anahtarını base64 olarak döndür"""
        if room_name not in self._room_keys:
            return None
        return self._room_keys[room_name].get_key_base64()
    
    def remove_room(self, room_name: str):
        """Oda anahtarını sil"""
        self._room_keys.pop(room_name, None)
