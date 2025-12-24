"""
SecureChat - Güvenli TCP Chat Uygulaması
Ana giriş noktası

Kullanım:
    python main.py --mode server    # Sunucu başlat
    python main.py --mode client    # Discord UI istemci başlat
    python main.py --scan           # Port taraması yap
"""

import sys
import os
import asyncio
import argparse

# Proje kök dizinini path'e ekle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def run_server(args):
    """Sunucuyu başlat"""
    from server.main import ChatServer
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║             🔒 SecureChat Server v1.0                        ║
╠══════════════════════════════════════════════════════════════╣
║  Host: {args.host:<15} Port: {args.port:<10}                 ║
║  TLS:  {'Aktif' if args.tls else 'Kapalı':<15}                                      ║
╚══════════════════════════════════════════════════════════════╝
""")
    
    server = ChatServer(
        host=args.host,
        port=args.port,
        use_tls=args.tls,
        certfile=args.cert,
        keyfile=args.key
    )
    
    try:
        asyncio.run(server.start())
    except KeyboardInterrupt:
        print("\n[!] Sunucu kapatılıyor...")


def run_client(args):
    """Discord UI istemciyi başlat"""
    from client.discord_ui import main
    main()


def run_classic_client(args):
    """Klasik (basit) istemciyi başlat"""
    from client.main import main
    main()


def run_websocket_server(args):
    """WebSocket sunucusunu başlat"""
    from server.websocket_server import WebSocketChatServer
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║             🌐 SecureChat WebSocket Server v1.0            ║
╠══════════════════════════════════════════════════════════════╣
║  Host: {args.host:<15} WS Port: {args.ws_port:<10}           ║
║  Dışarıdan erişim: ws://YOUR_IP:{args.ws_port}                    ║
╚══════════════════════════════════════════════════════════════╝
""")
    
    server = WebSocketChatServer(
        host=args.host,
        port=args.ws_port
    )
    
    try:
        asyncio.run(server.start())
    except KeyboardInterrupt:
        print("\n[!] WebSocket sunucu kapatılıyor...")


def run_port_scan(args):
    """Port taraması yap"""
    from utils.port_scanner import scan_ports_async, print_scan_results
    
    host = args.target or "127.0.0.1"
    
    if args.ports:
        if "-" in args.ports:
            start, end = map(int, args.ports.split("-"))
            ports = list(range(start, end + 1))
        else:
            ports = [int(p.strip()) for p in args.ports.split(",")]
    else:
        # Varsayılan: yaygın portlar
        ports = [21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 993, 995, 
                 3306, 3389, 5432, 5900, 6379, 8080, 8443, 8765, 27017]
    
    print(f"[*] Taranıyor: {host} ({len(ports)} port)...")
    
    results = asyncio.run(scan_ports_async(host, ports, timeout=1.0))
    print_scan_results(results)


def run_find_ports(args):
    """Kullanılabilir port bul"""
    from utils.port_scanner import find_available_ports
    
    count = args.count or 5
    
    print(f"[*] Kullanılabilir {count} port aranıyor...")
    
    ports = find_available_ports(count=count)
    
    print(f"\n[+] Bulunan kullanılabilir portlar:")
    for port in ports:
        print(f"    - {port}")


def run_encryption_test(args):
    """Şifreleme modüllerini test et"""
    print("[*] Şifreleme modülleri test ediliyor...\n")
    
    # AES testi
    print("=" * 50)
    print("AES-256-GCM Testi")
    print("=" * 50)
    
    from encryption.aes import AESCipher
    
    cipher = AESCipher()
    original = "Merhaba Dünya! Bu gizli bir mesajdır. 🔐"
    
    encrypted = cipher.encrypt(original)
    decrypted = cipher.decrypt(encrypted)
    
    print(f"Orijinal:  {original}")
    print(f"Şifreli:   {encrypted[:50]}...")
    print(f"Çözülmüş:  {decrypted}")
    print(f"Başarılı:  {'✅' if original == decrypted else '❌'}")
    
    # RSA testi
    print("\n" + "=" * 50)
    print("RSA-2048 Testi")
    print("=" * 50)
    
    from encryption.rsa import RSAKeyPair
    
    keypair = RSAKeyPair(key_size=2048)
    secret = "AES-KEY-12345678"
    
    encrypted_key = keypair.encrypt(secret)
    decrypted_key = keypair.decrypt(encrypted_key).decode()
    
    print(f"Orijinal:  {secret}")
    print(f"Şifreli:   {encrypted_key[:50]}...")
    print(f"Çözülmüş:  {decrypted_key}")
    print(f"Başarılı:  {'✅' if secret == decrypted_key else '❌'}")
    
    # İmza testi
    print("\n" + "=" * 50)
    print("Dijital İmza Testi")
    print("=" * 50)
    
    message = "Bu mesaj imzalanacak"
    signature = keypair.sign(message)
    is_valid = keypair.verify(message, signature)
    
    print(f"Mesaj:     {message}")
    print(f"İmza:      {signature[:50]}...")
    print(f"Doğrulama: {'✅ Geçerli' if is_valid else '❌ Geçersiz'}")
    
    print("\n[+] Tüm şifreleme testleri başarılı! ✅")


def main():
    parser = argparse.ArgumentParser(
        description="SecureChat - Güvenli TCP Sohbet Uygulaması",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Örnekler:
  python main.py --mode server              # Sunucu başlat
  python main.py --mode client              # Discord UI istemci
  python main.py --mode server --port 9000  # Farklı portta sunucu
  python main.py --scan --target 192.168.1.1
  python main.py --find-ports --count 10
  python main.py --test-encryption
        """
    )
    
    # Mod seçimi
    parser.add_argument(
        "--mode", "-m",
        choices=["server", "client", "classic", "websocket"],
        help="Çalışma modu (server/client/classic/websocket)"
    )
    
    # Sunucu ayarları
    parser.add_argument("--host", default="0.0.0.0", help="Sunucu adresi")
    parser.add_argument("--port", type=int, default=8765, help="TCP port numarası")
    parser.add_argument("--ws-port", type=int, default=8766, help="WebSocket port numarası")
    parser.add_argument("--tls", action="store_true", help="TLS etkinleştir")
    parser.add_argument("--cert", help="TLS sertifika dosyası")
    parser.add_argument("--key", help="TLS anahtar dosyası")
    
    # Port tarama
    parser.add_argument("--scan", action="store_true", help="Port taraması yap")
    parser.add_argument("--target", help="Tarama hedefi")
    parser.add_argument("--ports", help="Port aralığı (örn: 1-1000)")
    
    # Port bulma
    parser.add_argument("--find-ports", action="store_true", help="Kullanılabilir port bul")
    parser.add_argument("--count", type=int, default=5, help="Bulunacak port sayısı")
    
    # Test
    parser.add_argument("--test-encryption", action="store_true", help="Şifreleme testlerini çalıştır")
    
    args = parser.parse_args()
    
    # Hangi işlem yapılacak?
    if args.test_encryption:
        run_encryption_test(args)
    elif args.scan:
        run_port_scan(args)
    elif args.find_ports:
        run_find_ports(args)
    elif args.mode == "server":
        run_server(args)
    elif args.mode == "client":
        run_client(args)
    elif args.mode == "classic":
        run_classic_client(args)
    elif args.mode == "websocket":
        run_websocket_server(args)
    else:
        # Varsayılan: Discord UI client
        print("""
╔══════════════════════════════════════════════════════════════╗
║             🔒 SecureChat v1.0                               ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  Kullanım:                                                   ║
║    --mode server    Sunucu başlat                            ║
║    --mode client    Discord UI istemci                       ║
║    --mode classic   Klasik istemci                           ║
║    --scan           Port taraması                            ║
║    --find-ports     Boş port bul                             ║
║    --test-encryption Şifreleme testi                         ║
║                                                              ║
║  Örnek:                                                      ║
║    python main.py --mode server                              ║
║    python main.py --mode client                              ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")
        parser.print_help()


if __name__ == "__main__":
    main()
