"""
AES Şifreleme Modülü
Uçtan uca güvenli mesajlaşma için AES-256-GCM şifreleme
"""

import os
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


class AESCipher:
    """AES-256-GCM şifreleme sınıfı"""
    
    def __init__(self, key: bytes | None = None):
        """
        Args:
            key: 32 byte (256 bit) AES anahtarı. None ise rastgele üretilir.
        """
        if key is None:
            self.key = AESGCM.generate_key(bit_length=256)
        else:
            if len(key) != 32:
                raise ValueError("AES-256 için 32 byte anahtar gerekli")
            self.key = key
        self._aesgcm = AESGCM(self.key)
    
    @classmethod
    def from_password(cls, password: str, salt: bytes | None = None) -> tuple["AESCipher", bytes]:
        """
        Şifreden AES anahtarı türet (PBKDF2 kullanarak)
        
        Args:
            password: Kullanıcı şifresi
            salt: Tuz değeri. None ise rastgele üretilir.
            
        Returns:
            (AESCipher instance, salt) tuple
        """
        if salt is None:
            salt = os.urandom(16)
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=480000,  # OWASP önerisi
        )
        key = kdf.derive(password.encode('utf-8'))
        return cls(key), salt
    
    def encrypt(self, plaintext: str | bytes, associated_data: bytes | None = None) -> str:
        """
        Mesajı şifrele
        
        Args:
            plaintext: Şifrelenecek metin veya bytes
            associated_data: İsteğe bağlı ek doğrulama verisi (AAD)
            
        Returns:
            Base64 kodlanmış şifreli metin (nonce + ciphertext)
        """
        if isinstance(plaintext, str):
            plaintext = plaintext.encode('utf-8')
        
        # 96-bit (12 byte) nonce - GCM için standart
        nonce = os.urandom(12)
        ciphertext = self._aesgcm.encrypt(nonce, plaintext, associated_data)
        
        # nonce + ciphertext birleştir ve base64 kodla
        return base64.b64encode(nonce + ciphertext).decode('ascii')
    
    def decrypt(self, encrypted: str, associated_data: bytes | None = None) -> str:
        """
        Şifreli mesajı çöz
        
        Args:
            encrypted: Base64 kodlanmış şifreli metin
            associated_data: Şifreleme sırasında kullanılan AAD
            
        Returns:
            Çözülmüş metin
            
        Raises:
            InvalidTag: Şifre çözme veya doğrulama başarısız
        """
        data = base64.b64decode(encrypted.encode('ascii'))
        nonce = data[:12]
        ciphertext = data[12:]
        
        plaintext = self._aesgcm.decrypt(nonce, ciphertext, associated_data)
        return plaintext.decode('utf-8')
    
    def get_key_base64(self) -> str:
        """Anahtarı base64 formatında döndür"""
        return base64.b64encode(self.key).decode('ascii')
    
    @classmethod
    def from_base64_key(cls, key_b64: str) -> "AESCipher":
        """Base64 kodlu anahtardan instance oluştur"""
        key = base64.b64decode(key_b64.encode('ascii'))
        return cls(key)


# Oda anahtarları için yardımcı fonksiyonlar
def generate_room_key() -> str:
    """Yeni bir oda için AES anahtarı üret"""
    cipher = AESCipher()
    return cipher.get_key_base64()


def encrypt_message(message: str, room_key_b64: str) -> str:
    """Mesajı oda anahtarıyla şifrele"""
    cipher = AESCipher.from_base64_key(room_key_b64)
    return cipher.encrypt(message)


def decrypt_message(encrypted: str, room_key_b64: str) -> str:
    """Şifreli mesajı çöz"""
    cipher = AESCipher.from_base64_key(room_key_b64)
    return cipher.decrypt(encrypted)
