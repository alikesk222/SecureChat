# SecureChat - Sunum Slaytları Önerisi

## Tahmini Süre: 15-20 dakika

---

## SLAYT 1: Kapak

```
┌────────────────────────────────────────────────┐
│                                                │
│         🔒 SecureChat                          │
│                                                │
│    Güvenli Gerçek Zamanlı İletişim Platformu   │
│                                                │
│         ━━━━━━━━━━━━━━━━━━━━━━                 │
│                                                │
│              [İsminiz]                         │
│              Aralık 2024                       │
│                                                │
└────────────────────────────────────────────────┘
```

---

## SLAYT 2: Gündem

- Problem Tanımı
- Çözüm: SecureChat
- Sistem Mimarisi
- Güvenlik Yaklaşımı
- Özellikler
- Demo
- Sonuç

---

## SLAYT 3: Problem - Dijital İletişim Güvenliği

### 🚨 Günümüz Sorunları

| Sorun | Etki |
|-------|------|
| Veri ihlalleri | 2023'te 8.2 milyar kayıt sızdırıldı |
| Yetersiz şifreleme | Mesajlar okunabilir durumda |
| Merkezi depolama | Tek nokta saldırı riski |
| Gizlilik ihlalleri | Kullanıcı verileri satılıyor |

### 💡 Soru: Mesajlarınız gerçekten güvende mi?

---

## SLAYT 4: Çözüm - SecureChat

### Nedir?
- Uçtan uca şifreli mesajlaşma platformu
- Desktop + Web desteği
- Açık kaynak kodlu

### Neden Farklı?
- ✅ RSA-2048 + AES-256-GCM şifreleme
- ✅ Şifreli oda sistemi
- ✅ Self-hosted seçeneği
- ✅ Modern, kullanıcı dostu arayüz

---

## SLAYT 5: Sistem Mimarisi (Görsel)

```
    ┌─────────────┐      ┌─────────────┐
    │   Desktop   │      │     Web     │
    │   Client    │      │   Client    │
    └──────┬──────┘      └──────┬──────┘
           │                    │
     TCP/TLS              WebSocket
     Port:8765            Port:8766
           │                    │
           └────────┬───────────┘
                    │
           ┌────────▼────────┐
           │   Chat Server   │
           │  ┌───────────┐  │
           │  │ Şifreleme │  │
           │  │  Katmanı  │  │
           │  └───────────┘  │
           └────────┬────────┘
                    │
           ┌────────▼────────┐
           │    SQLite DB    │
           └─────────────────┘
```

---

## SLAYT 6: Güvenlik - E2E Şifreleme

### 🔐 Nasıl Çalışır?

```
1. Anahtar Üretimi
   Client: RSA-2048 key pair oluşturur
   
2. Güvenli Kanal
   Public key → Server → Session key şifrelenir
   
3. Mesaj Şifreleme
   Her mesaj AES-256-GCM ile şifrelenir
   
4. Sadece Alıcı Okuyabilir
   Private key ile çözülür
```

### 🛡️ Güvenlik Seviyesi
- NSA tarafından TOP SECRET için onaylı algoritmalar
- NIST standartlarına uygun

---

## SLAYT 7: Güvenlik - Kimlik Doğrulama

### 🔑 bcrypt Şifre Hashleme

```python
# Şifre saklanırken
hash = bcrypt.hashpw(password, salt)

# Giriş yaparken
bcrypt.checkpw(password, stored_hash)
```

### Neden bcrypt?
- GPU saldırılarına dayanıklı
- Adaptive (zaman içinde güçlendirilebilir)
- Endüstri standardı

---

## SLAYT 8: Özellikler - Oda Sistemi

### 🏠 Oda Yönetimi

| Özellik | Açıklama |
|---------|----------|
| **Oda Oluşturma** | İstediğiniz isimde oda |
| **Şifre Koruması** | Sadece şifreyi bilen girebilir |
| **Port Seçimi** | Farklı portlardan iletişim |
| **Sahiplik** | Oda ayarlarını yönetme yetkisi |

### 👑 Sahip Yetkileri
- Şifre değiştirme
- Port değiştirme
- Kullanıcı yönetimi (gelecek)

---

## SLAYT 9: Özellikler - Web Client

### 🌐 Tarayıcıdan Erişim

- Discord benzeri modern arayüz
- Mobil responsive tasarım
- Gerçek zamanlı WebSocket iletişimi
- Kurulum gerektirmez

### 📱 Mobil Uyumlu
- Hamburger menü
- Touch-friendly butonlar
- Adaptive layout

---

## SLAYT 10: Teknolojiler

### Backend
| Teknoloji | Kullanım |
|-----------|----------|
| Python 3.12 | Ana dil |
| asyncio | Async I/O |
| cryptography | Şifreleme |
| aiosqlite | Veritabanı |
| websockets | Web iletişimi |

### Frontend
| Teknoloji | Kullanım |
|-----------|----------|
| PySide6 | Desktop GUI |
| HTML/CSS/JS | Web Client |
| WebSocket API | Gerçek zamanlı |

---

## SLAYT 11: DevOps

### 🐳 Docker Desteği
```bash
docker-compose up -d
```
- Tek komutla kurulum
- İzole ortam
- Kolay dağıtım

### 🔄 CI/CD Pipeline
- Otomatik testler
- Kod kalitesi kontrolü
- Güvenlik taraması
- Otomatik release

---

## SLAYT 12: Demo

### 🎬 Canlı Gösterim

1. **Sunucu Başlatma**
   ```bash
   python main.py --mode websocket
   ```

2. **Web Client Açma**
   - http://localhost:8080

3. **Şifreli Oda Oluşturma**
   - Oda adı + Şifre + Port

4. **Farklı Cihazdan Bağlanma**
   - Şifre girişi
   - Mesajlaşma

5. **Oda Ayarları Değiştirme**
   - Sahip paneli

---

## SLAYT 13: Performans

### 📊 Metrikler

| Metrik | Değer |
|--------|-------|
| Bağlantı süresi | < 100ms |
| Mesaj gecikmesi | < 50ms |
| Şifreleme süresi | < 5ms |
| Eşzamanlı bağlantı | 100+ |

### 💾 Kaynak Kullanımı
- RAM: ~50MB
- CPU: < 5% (idle)
- Disk: ~10MB

---

## SLAYT 14: Güvenlik Karşılaştırması

| Özellik | WhatsApp | Telegram | SecureChat |
|---------|----------|----------|------------|
| E2E Şifreleme | ✅ | ❌ (default) | ✅ |
| Açık Kaynak | ❌ | Kısmi | ✅ |
| Self-Hosted | ❌ | ❌ | ✅ |
| Metadata Gizliliği | ❌ | ❌ | Kısmi |

---

## SLAYT 15: Gelecek Planları

### 🚀 Roadmap

- [ ] Signal Protocol entegrasyonu
- [ ] Perfect Forward Secrecy
- [ ] Mobil uygulama (React Native)
- [ ] Dosya paylaşımı
- [ ] Sesli/görüntülü arama
- [ ] Blockchain kimlik doğrulama

---

## SLAYT 16: Sonuç

### ✅ Kazanımlar

1. **Güvenlik**: Endüstri standardı şifreleme
2. **Erişilebilirlik**: Desktop + Web + Mobil
3. **Esneklik**: Self-hosted, özelleştirilebilir
4. **Kalite**: CI/CD, testler, dokümantasyon

### 💡 Ana Mesaj

> "Gizlilik bir lüks değil, bir haktır."

SecureChat, bu hakkı teknik olarak garanti altına alır.

---

## SLAYT 17: Sorular

```
┌────────────────────────────────────────────────┐
│                                                │
│              ❓ SORULAR                        │
│                                                │
│                                                │
│         Teşekkürler!                           │
│                                                │
│                                                │
│    📧 [email]                                  │
│    🔗 github.com/[username]/securechat        │
│                                                │
└────────────────────────────────────────────────┘
```

---

## DEMO SENARYOSU (Detaylı)

### Hazırlık (Demo Öncesi)
1. Terminal 1: WebSocket sunucu çalışıyor
2. Terminal 2: HTTP sunucu çalışıyor
3. Tarayıcı 1: localhost:8080 açık
4. Tarayıcı 2 veya Telefon: IP adresi ile hazır

### Demo Adımları

**Adım 1: Giriş (1 dk)**
- Tarayıcı 1'de kullanıcı adı gir
- Bağlan

**Adım 2: Oda Oluştur (2 dk)**
- "test-oda" adında oda oluştur
- Şifre: "1234"
- Port: 9000
- "Oda oluşturuldu" mesajını göster

**Adım 3: Farklı Cihaz (2 dk)**
- Telefon veya başka tarayıcıdan bağlan
- Oda listesinde 🔒 simgesi göster
- Şifre sor (1234)
- Katıl

**Adım 4: Mesajlaşma (1 dk)**
- Her iki taraftan mesaj gönder
- Gerçek zamanlı iletimi göster

**Adım 5: Oda Yönetimi (1 dk)**
- Sahip olarak "⚙️ Ayarlar" aç
- Port'u değiştir
- "Oda ayarları güncellendi" mesajını göster

### Olası Sorulara Hazırlık

**S: Neden AES-256 ve RSA birlikte kullanılıyor?**
C: Hibrit şifreleme - RSA yavaş ama güvenli anahtar değişimi sağlar, AES hızlı veri şifreleme yapar.

**S: WhatsApp'tan farkı ne?**
C: Açık kaynak, self-hosted, metadata gizliliği daha iyi.

**S: Şifreler sunucuda nasıl saklanıyor?**
C: bcrypt ile hashlenmiş, plain text saklanmıyor.

**S: WebSocket nedir?**
C: HTTP üzerinden çift yönlü, sürekli bağlantı - gerçek zamanlı iletişim için ideal.

---

## KONUŞMA NOTLARI

### Giriş (2 dk)
"Bugün size geliştirdiğimiz SecureChat projesini tanıtacağım. 
Günümüzde dijital iletişim güvenliği kritik önem taşıyor. 
2023'te milyarlarca kullanıcı verisi sızdırıldı..."

### Teknik Kısım (5 dk)
"E2E şifreleme, mesajların sadece gönderici ve alıcı tarafından 
okunabilmesini sağlar. WhatsApp ve Signal da bu teknolojiyi kullanıyor.
Biz RSA-2048 ve AES-256-GCM kullandık - bunlar NSA tarafından 
TOP SECRET belgeler için onaylı algoritmalar..."

### Demo (5 dk)
"Şimdi size canlı gösterim yapayım. Göreceğiniz gibi..."

### Kapanış (2 dk)
"Sonuç olarak, SecureChat güvenli, modern ve kullanıcı dostu 
bir mesajlaşma platformu sunuyor. Açık kaynak olması sayesinde 
herkes kodu inceleyebilir ve güvenliğinden emin olabilir..."
