"""
Port Scanner Utility
Hızlı ve güvenli port tarama aracı
"""

import socket
import asyncio
import time
from typing import List, Tuple, Optional
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor


@dataclass
class ScanResult:
    """Port tarama sonucu"""
    port: int
    is_open: bool
    service: Optional[str] = None
    response_time: float = 0.0


# Yaygın servis portları
COMMON_SERVICES = {
    21: "FTP",
    22: "SSH",
    23: "Telnet",
    25: "SMTP",
    53: "DNS",
    80: "HTTP",
    110: "POP3",
    143: "IMAP",
    443: "HTTPS",
    445: "SMB",
    993: "IMAPS",
    995: "POP3S",
    3306: "MySQL",
    3389: "RDP",
    5432: "PostgreSQL",
    5900: "VNC",
    6379: "Redis",
    8080: "HTTP-Alt",
    8443: "HTTPS-Alt",
    27017: "MongoDB"
}


def scan_port(host: str, port: int, timeout: float = 1.0) -> ScanResult:
    """
    Tek bir portu tara
    
    Args:
        host: Hedef IP/hostname
        port: Port numarası
        timeout: Bağlantı timeout süresi
        
    Returns:
        ScanResult
    """
    start_time = time.time()
    is_open = False
    
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            is_open = result == 0
    except Exception:
        is_open = False
    
    response_time = time.time() - start_time
    service = COMMON_SERVICES.get(port) if is_open else None
    
    return ScanResult(
        port=port,
        is_open=is_open,
        service=service,
        response_time=response_time
    )


def scan_ports_sync(
    host: str,
    ports: List[int],
    timeout: float = 1.0,
    max_workers: int = 100
) -> List[ScanResult]:
    """
    Birden fazla portu senkron olarak tara (thread pool)
    
    Args:
        host: Hedef IP/hostname
        ports: Port listesi
        timeout: Her bağlantı için timeout
        max_workers: Maksimum iş parçacığı sayısı
    
    Returns:
        ScanResult listesi
    """
    results = []
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(scan_port, host, port, timeout): port
            for port in ports
        }
        
        for future in futures:
            try:
                result = future.result(timeout=timeout + 1)
                results.append(result)
            except Exception:
                port = futures[future]
                results.append(ScanResult(port=port, is_open=False))
    
    return sorted(results, key=lambda x: x.port)


async def scan_port_async(
    host: str,
    port: int,
    timeout: float = 1.0
) -> ScanResult:
    """Asenkron port tarama"""
    start_time = time.time()
    is_open = False
    
    try:
        conn = asyncio.open_connection(host, port)
        reader, writer = await asyncio.wait_for(conn, timeout=timeout)
        is_open = True
        writer.close()
        await writer.wait_closed()
    except (asyncio.TimeoutError, ConnectionRefusedError, OSError):
        is_open = False
    except Exception:
        is_open = False
    
    response_time = time.time() - start_time
    service = COMMON_SERVICES.get(port) if is_open else None
    
    return ScanResult(
        port=port,
        is_open=is_open,
        service=service,
        response_time=response_time
    )


async def scan_ports_async(
    host: str,
    ports: List[int],
    timeout: float = 1.0,
    concurrency: int = 100
) -> List[ScanResult]:
    """
    Asenkron port tarama (yüksek performans)
    
    Args:
        host: Hedef IP/hostname
        ports: Port listesi
        timeout: Her bağlantı için timeout
        concurrency: Eşzamanlı bağlantı sayısı
        
    Returns:
        ScanResult listesi
    """
    semaphore = asyncio.Semaphore(concurrency)
    
    async def scan_with_limit(port: int) -> ScanResult:
        async with semaphore:
            return await scan_port_async(host, port, timeout)
    
    tasks = [scan_with_limit(port) for port in ports]
    results = await asyncio.gather(*tasks)
    
    return sorted(results, key=lambda x: x.port)


def find_available_ports(
    host: str = "127.0.0.1",
    start_port: int = 49152,
    end_port: int = 65535,
    count: int = 10,
    timeout: float = 0.5
) -> List[int]:
    """
    Kullanılabilir (kapalı) port bul
    
    Args:
        host: Kontrol edilecek host
        start_port: Başlangıç portu
        end_port: Bitiş portu
        count: Bulunacak port sayısı
        timeout: Timeout süresi
        
    Returns:
        Kullanılabilir port listesi
    """
    available = []
    
    for port in range(start_port, end_port):
        if len(available) >= count:
            break
        
        result = scan_port(host, port, timeout)
        if not result.is_open:
            available.append(port)
    
    return available


async def find_available_ports_async(
    host: str = "127.0.0.1",
    start_port: int = 49152,
    end_port: int = 65535,
    count: int = 10,
    timeout: float = 0.5
) -> List[int]:
    """Asenkron kullanılabilir port bulma"""
    ports_to_check = list(range(start_port, min(start_port + count * 10, end_port)))
    
    results = await scan_ports_async(host, ports_to_check, timeout)
    
    available = [r.port for r in results if not r.is_open]
    return available[:count]


def get_local_ip() -> str:
    """Yerel IP adresini bul"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """Port kullanımda mı?"""
    result = scan_port(host, port, timeout=0.5)
    return result.is_open


# CLI için yardımcı fonksiyon
def print_scan_results(results: List[ScanResult], show_closed: bool = False):
    """Tarama sonuçlarını yazdır"""
    print("\n" + "=" * 50)
    print(f"{'Port':<10} {'Durum':<10} {'Servis':<15} {'Süre (ms)':<10}")
    print("=" * 50)
    
    open_count = 0
    for result in results:
        if result.is_open:
            open_count += 1
            status = "AÇIK"
            service = result.service or "?"
        else:
            if not show_closed:
                continue
            status = "KAPALI"
            service = "-"
        
        print(f"{result.port:<10} {status:<10} {service:<15} {result.response_time*1000:.1f}")
    
    print("=" * 50)
    print(f"Toplam açık port: {open_count}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Port Scanner")
    parser.add_argument("host", nargs="?", default="127.0.0.1", help="Hedef host")
    parser.add_argument("-p", "--ports", default="1-1000", help="Port aralığı (örn: 1-1000 veya 22,80,443)")
    parser.add_argument("-t", "--timeout", type=float, default=1.0, help="Timeout (saniye)")
    parser.add_argument("--show-closed", action="store_true", help="Kapalı portları da göster")
    
    args = parser.parse_args()
    
    # Port aralığını parse et
    if "-" in args.ports:
        start, end = map(int, args.ports.split("-"))
        ports = list(range(start, end + 1))
    else:
        ports = [int(p.strip()) for p in args.ports.split(",")]
    
    print(f"Taranıyor: {args.host} ({len(ports)} port)...")
    
    # Asenkron tarama
    results = asyncio.run(scan_ports_async(args.host, ports, args.timeout))
    print_scan_results(results, args.show_closed)
