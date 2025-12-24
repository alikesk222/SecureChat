import os
from datetime import datetime, timedelta
from pathlib import Path
import ipaddress

from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)


def generate_ca(certs_dir: Path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "TR"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Dev CA"),
        x509.NameAttribute(NameOID.COMMON_NAME, "Dev Chat CA"),
    ])
    now = datetime.utcnow()
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), critical=False)
        .sign(private_key=key, algorithm=hashes.SHA256())
    )
    (certs_dir / "ca.key").write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    (certs_dir / "ca.crt").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return key, cert


def generate_server_cert(certs_dir: Path, ca_key, ca_cert):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "TR"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Dev Server"),
        x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
    ])
    now = datetime.utcnow()
    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(ca_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=825))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName("localhost"),
            x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
        ]), critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
    )
    cert = builder.sign(private_key=ca_key, algorithm=hashes.SHA256())

    (certs_dir / "server.key").write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    (certs_dir / "server.crt").write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def main():
    root = Path(__file__).resolve().parents[1]
    certs = root / "certs"
    ensure_dir(certs)

    ca_key_path = certs / "ca.key"
    ca_crt_path = certs / "ca.crt"
    if ca_key_path.exists() and ca_crt_path.exists():
        print("CA already exists, reusing existing ca.key/ca.crt")
        ca_key = serialization.load_pem_private_key(ca_key_path.read_bytes(), password=None)
        ca_cert = x509.load_pem_x509_certificate(ca_crt_path.read_bytes())
    else:
        ca_key, ca_cert = generate_ca(certs)
        print("Generated new CA: certs/ca.crt")

    generate_server_cert(certs, ca_key, ca_cert)
    print("Generated server certificate: certs/server.crt and certs/server.key")
    print("Usage:")
    print("  Server: CHAT_TLS=true CHAT_TLS_CERT=certs/server.crt CHAT_TLS_KEY=certs/server.key python -m server.main")
    print("  Client: CHAT_TLS=true CHAT_TLS_CA=certs/ca.crt python -m client.main")


if __name__ == "__main__":
    main()
