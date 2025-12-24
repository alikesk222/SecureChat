Secure Multi-Platform TCP Chat Room with Adaptive Port Defense

Güvenli, çok platformlu ve saldırılara adaptif bir TCP sohbet sistemi.

📝 Overview

Bu proje, Windows, Linux, macOS ve Android (Termux) üzerinde çalışan, tamamen uçtan uca şifreli bir TCP sohbet uygulamasıdır.
Sabit portlara bağlı klasik sohbet sistemlerinden farklı olarak, uygulama dinamik port kontrolü, port mentor yapısı ve gerçek zamanlı anomali tespiti ile gelişmiş bir güvenlik mimarisi sunar.

Kullanıcı uygulamayı başlattığında uygun TCP portları otomatik olarak taranır.
Boş bir porta ilk bağlanan kişi, o portun mentor kullanıcısı olur ve iletişimi başlatan güvenli ana otorite görevini üstlenir.
Bağlanmak isteyen diğer kullanıcılar port için belirlenen şifreyi bilmek zorundadır.

Sistem, bağlantıları sürekli izleyerek port taraması, unauthorized access, flood girişimleri gibi saldırıları algılar. Tehlike algılandığında:

Anında güvenlik uyarısı gönderir

Gerektiğinde oturumu otomatik olarak daha güvenli bir porta taşır

🚀 Features

🔐 AES / RSA şifreleme ile güvenli iletişim

💻 Çoklu platform desteği: Windows, macOS, Linux, Android (Termux)

🔎 Dinamik port tarama: Uygulama başlangıcında kullanılabilir portları listeler

🧩 Port Mentor Sistemi: İlk bağlanan kullanıcı portun yöneticisi olur

🔑 Şifre korumalı erişim: Portu bilmek yetmez; giriş şifresi zorunlu

🛡️ Anomali Tespiti: Port scanning, flood ve yetkisiz erişimi algılama

🔄 Adaptif Port Göçü: Saldırı anında sohbeti güvenli bir porta aktarma

📢 Gerçek Zamanlı Uyarılar: Güvenlik olaylarında tüm istemcilere bildirim

📜 Opsiyonel Loglama: Şüpheli IP, başarısız bağlantılar, saldırı verileri

🧰 Technologies Used

Python 3.x

socket, threading, asyncio

cryptography (AES / RSA)

scapy veya psutil (network anomaly monitoring)

Cross-platform CLI uyumluluğu

📦 Installation
1️⃣ Repository'yi klonla
git clone https://github.com/yourusername/secure-tcp-chat.git
cd secure-tcp-chat

2️⃣ Gerekli paketleri yükle
pip install -r requirements.txt

▶️ Usage
Chat uygulamasını başlat
python main.py


Açılışta:

kullanılabilir portlar listelenir,

kullanıcı bir port seçer,

mentor olarak mı yoksa katılımcı olarak mı giriş yapacağı sorulur.

🧪 Expected Outcome

Bu proje sonunda elde edilen sistem:

✔️ Merkezi sunucuya bağlı olmayan
✔️ Güvenli, şifreli
✔️ Saldırılara adaptif davranabilen
✔️ Taşınabilir
✔️ Siber güvenlik prensipleriyle güçlendirilmiş

bir TCP chat ortamı sağlar.

Chat sistemi hem güvenlik hem yazılım geliştirme açısından gerçek bir "pratik savunma platformu" gibi çalışır.

📁 Folder Structure (Önerilen)
secure-tcp-chat/
│
├── main.py
├── mentor.py
├── client.py
├── encryption/
│   ├── aes.py
│   ├── rsa.py
│
├── security/
│   ├── anomaly_detector.py
│   ├── port_monitor.py
│
├── utils/
│   ├── logger.py
│   ├── port_scanner.py
│
├── requirements.txt
└── README.md

📌 Future Improvements

WebSocket adaptasyonu

Mobil arayüz (Kivy / React Native)

Dağıtık anahtar yönetim sistemi

Daha gelişmiş IDS algoritmaları (ML tabanlı)

🤝 Contributing

Pull request açabilir, issue oluşturabilir veya geliştirme önerileri sunabilirsiniz.

📜 License

MIT License (koymak istersen eklerim Dayı)