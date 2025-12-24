# SecureChat

Güvenli, anonim ve adaptif port savunmasına sahip TCP sohbet platformu.

---

## Proje Açıklaması

SecureChat, WebSocket protokolü üzerinden çalışan, çok kullanıcılı ve uçtan uca şifreleme destekli güvenli bir sohbet uygulamasıdır. Python'un asyncio kütüphanesi kullanılarak asenkron istemci-sunucu mimarisi kurulmuş, mesajların şifreli şekilde iletimi sağlanmıştır.

### Temel Özellikler

| Özellik | Açıklama |
|---------|----------|
| AES-256-GCM Şifreleme | Tüm mesajlar uçtan uca şifrelenir |
| RSA Anahtar Değişimi | Güvenli oturum anahtarı paylaşımı |
| Anomali Tespiti | Port tarama, flood ve brute-force algılama |
| Dinamik Port Yönetimi | Tehdit algılandığında otomatik port göçü |
| Anonim Kimlikler | Kullanıcı adları SHA-256 ile hashlenir |
| Terminal UI | CMD/Terminal tarzı modern arayüz |

---

## Kurulum

### Gereksinimler

- Python 3.10 veya üzeri
- pip paket yöneticisi

### Adımlar

```bash
# 1. Repository'yi klonla
git clone https://github.com/alikesk222/SecureChat.git
cd SecureChat

# 2. Sanal ortam oluştur (önerilen)
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/macOS

# 3. Bağımlılıkları yükle
pip install -r requirements.txt
```

---

## Kullanım

### Sunucuyu Başlat

```bash
python main.py --mode websocket
```

### Web Arayüzünü Başlat

```bash
cd web
python -m http.server 8080
```

Tarayıcıda `http://localhost:8080` adresine gidin.

### Admin Paneli

`http://localhost:8080/admin.html` adresinden yönetim paneline erişin.

---

## Proje Yapısı

```
SecureChat/
|
+-- main.py                  # Ana giriş noktası
|
+-- server/
|   +-- websocket_server.py  # WebSocket sunucusu
|   +-- auth_db.py           # Kimlik doğrulama ve veritabanı
|   +-- admin_manager.py     # Admin yönetimi ve tehdit algılama
|
+-- web/
|   +-- index.html           # Chat arayüzü
|   +-- admin.html           # Admin paneli
|   +-- presentation/        # Proje sunumu
|
+-- chat.db                  # SQLite veritabanı
+-- requirements.txt         # Python bağımlılıkları
+-- README.md
```

---

## Güvenlik Mimarisi

### Şifreleme Katmanları

1. **Şifre Hashleme (bcrypt)**
   - Kullanıcı şifreleri bcrypt algoritması ile hashlenir
   - Salt otomatik eklenir, rainbow table saldırılarına karşı koruma

2. **Kullanıcı Adı Şifreleme (SHA-256)**
   - Kullanıcı adları SHA-256 ile hashlenerek anonim gösterilir
   - Diğer kullanıcılara sadece hash'in ilk 8 karakteri gösterilir

3. **Oda Şifreleri (bcrypt)**
   - Her sohbet odası minimum 15 karakterlik güçlü şifre ile korunur
   - Şifreler veritabanında hashli saklanır

### Anomali Tespiti

| Saldırı Türü | Tespit Yöntemi | Önlem |
|--------------|----------------|-------|
| Port Taraması | Çoklu port bağlantı takibi | IP engelleme |
| Flood Saldırısı | Hız sınırlama | Geçici engel |
| Brute Force | Başarısız giriş sayacı | Hesap kilitleme |
| Çoklu IP Girişi | Aktif kullanıcı takibi | Yeni giriş engeli |

### Adaptif Port Savunması

Sistem, saldırılara karşı dinamik port göçü mekanizması kullanır. Tehdit algılandığında sohbet otomatik olarak güvenli bir porta taşınır ve tüm istemcilere bildirim gönderilir.

---

## Teknolojiler

| Teknoloji | Kullanım Amacı |
|-----------|---------------|
| Python 3.10+ | Backend sunucu |
| WebSocket | Gerçek zamanlı iletişim |
| AsyncIO | Asenkron I/O operasyonları |
| SQLite | Veritabanı |
| bcrypt | Şifre hashleme |
| hashlib | SHA-256 hash işlemleri |

### Python Kütüphaneleri

```
websockets>=12.0
aiosqlite>=0.19.0
bcrypt>=4.1.0
```

---

## Platform Desteği

| Platform | Durum |
|----------|-------|
| Windows | Destekleniyor |
| Linux | Destekleniyor |
| macOS | Destekleniyor |
| Android (Termux) | Planlanan |

---

## Gelecek Geliştirmeler

- CLI İstemci: Terminal üzerinden doğrudan sohbet
- Dosya Paylaşımı: Şifreli dosya transferi
- ML Tabanlı IDS: Makine öğrenimi ile saldırı tespiti
- Mobil Uygulama: iOS ve Android native istemci

---

## Ekran Görüntüleri

Proje sunumu için `http://localhost:8080/presentation/` adresini ziyaret edin.

---

## Geliştiriciler

- Ali Kesik
- Mustafa Selim Ateşmen

---

## Lisans

Bu proje MIT lisansı altında lisanslanmıştır.

---

SecureChat - Güvenli iletişim, her yerde.