import sqlite3
import bcrypt
import hashlib

conn = sqlite3.connect('chat.db')
cursor = conn.cursor()

print("=== KULLANICI DUZENLEME ===\n")

# 1. Diğer kullanıcıları sil (ID 2 ve 3)
cursor.execute("DELETE FROM users WHERE id != 1")
print(f"Silinen kullanıcı sayısı: {cursor.rowcount}")

# 2. ksk2211 için güçlü şifre oluştur
new_password = "SecurePassword2024!!"  # 20 karakter
salt = bcrypt.gensalt(rounds=12)
password_hash = bcrypt.hashpw(new_password.encode('utf-8'), salt).decode('utf-8')

# username_hash oluştur
ENCRYPTION_KEY = "SecureChatAnonymousKey2024"
username_hash = hashlib.sha256(f"{ENCRYPTION_KEY}:ksk2211".encode()).hexdigest()

# Kullanıcıyı güncelle
cursor.execute("""
    UPDATE users 
    SET password_hash = ?, username_hash = ?, is_active = 1
    WHERE id = 1
""", (password_hash, username_hash))

conn.commit()

print(f"\nksk2211 kullanicisina sifre atandi!")
print(f"  Kullanici: ksk2211")
print(f"  Sifre: {new_password}")

# Kontrol et
cursor.execute("SELECT id, username FROM users")
users = cursor.fetchall()
print(f"\nKalan kullanicilar ({len(users)} adet):")
for u in users:
    print(f"  - {u[1]} (ID: {u[0]})")

conn.close()
print("\nBasarili!")
