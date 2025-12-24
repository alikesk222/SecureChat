"""
RSA Şifreleme Modülü
Anahtar değişimi ve dijital imza için RSA-2048/4096
"""

import base64
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend


class RSAKeyPair:
    """RSA anahtar çifti yönetimi"""
    
    def __init__(self, key_size: int = 2048):
        """
        Yeni RSA anahtar çifti oluştur
        
        Args:
            key_size: Anahtar boyutu (2048 veya 4096 önerilir)
        """
        self.private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=key_size,
            backend=default_backend()
        )
        self.public_key = self.private_key.public_key()
    
    @classmethod
    def from_private_pem(cls, pem_data: bytes, password: bytes | None = None) -> "RSAKeyPair":
        """PEM formatındaki özel anahtardan yükle"""
        instance = cls.__new__(cls)
        instance.private_key = serialization.load_pem_private_key(
            pem_data,
            password=password,
            backend=default_backend()
        )
        instance.public_key = instance.private_key.public_key()
        return instance
    
    @classmethod
    def public_only(cls, pem_data: bytes) -> "RSAKeyPair":
        """Sadece public key ile instance oluştur (şifreleme için)"""
        instance = cls.__new__(cls)
        instance.public_key = serialization.load_pem_public_key(
            pem_data,
            backend=default_backend()
        )
        instance.private_key = None
        return instance
    
    def get_public_pem(self) -> bytes:
        """Public key'i PEM formatında döndür"""
        return self.public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
    
    def get_private_pem(self, password: bytes | None = None) -> bytes:
        """Private key'i PEM formatında döndür"""
        if self.private_key is None:
            raise ValueError("Private key mevcut değil")
        
        encryption = serialization.NoEncryption()
        if password:
            encryption = serialization.BestAvailableEncryption(password)
        
        return self.private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=encryption
        )
    
    def encrypt(self, plaintext: str | bytes) -> str:
        """
        Public key ile şifrele (anahtar değişimi için)
        
        Args:
            plaintext: Şifrelenecek veri (max ~190 byte for RSA-2048)
            
        Returns:
            Base64 kodlanmış şifreli veri
        """
        if isinstance(plaintext, str):
            plaintext = plaintext.encode('utf-8')
        
        ciphertext = self.public_key.encrypt(
            plaintext,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        return base64.b64encode(ciphertext).decode('ascii')
    
    def decrypt(self, encrypted: str) -> bytes:
        """
        Private key ile şifre çöz
        
        Args:
            encrypted: Base64 kodlanmış şifreli veri
            
        Returns:
            Çözülmüş veri (bytes)
        """
        if self.private_key is None:
            raise ValueError("Private key mevcut değil - şifre çözme yapılamaz")
        
        ciphertext = base64.b64decode(encrypted.encode('ascii'))
        plaintext = self.private_key.decrypt(
            ciphertext,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        return plaintext
    
    def sign(self, message: str | bytes) -> str:
        """
        Mesajı imzala
        
        Args:
            message: İmzalanacak mesaj
            
        Returns:
            Base64 kodlanmış imza
        """
        if self.private_key is None:
            raise ValueError("Private key mevcut değil - imzalama yapılamaz")
        
        if isinstance(message, str):
            message = message.encode('utf-8')
        
        signature = self.private_key.sign(
            message,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            hashes.SHA256()
        )
        return base64.b64encode(signature).decode('ascii')
    
    def verify(self, message: str | bytes, signature: str) -> bool:
        """
        İmzayı doğrula
        
        Args:
            message: Orijinal mesaj
            signature: Base64 kodlanmış imza
            
        Returns:
            True eğer imza geçerli
        """
        if isinstance(message, str):
            message = message.encode('utf-8')
        
        sig_bytes = base64.b64decode(signature.encode('ascii'))
        
        try:
            self.public_key.verify(
                sig_bytes,
                message,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH
                ),
                hashes.SHA256()
            )
            return True
        except Exception:
            return False


def exchange_session_key(peer_public_pem: bytes, session_key: bytes) -> str:
    """
    Karşı tarafın public key'i ile session key şifrele
    
    Args:
        peer_public_pem: Karşı tarafın public key'i (PEM)
        session_key: AES session key (32 byte)
        
    Returns:
        Base64 kodlanmış şifreli session key
    """
    peer = RSAKeyPair.public_only(peer_public_pem)
    return peer.encrypt(session_key)


def receive_session_key(encrypted_key: str, my_keypair: RSAKeyPair) -> bytes:
    """
    Şifreli session key'i çöz
    
    Args:
        encrypted_key: Base64 kodlanmış şifreli key
        my_keypair: Kendi RSA anahtar çiftimiz
        
    Returns:
        AES session key (32 byte)
    """
    return my_keypair.decrypt(encrypted_key)
