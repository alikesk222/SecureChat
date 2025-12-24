# 🤝 Katkıda Bulunma Rehberi

SecureChat projesine katkıda bulunmak istediğiniz için teşekkür ederiz! Bu rehber, katkı sürecini açıklamaktadır.

## 📋 İçindekiler

- [Davranış Kuralları](#davranış-kuralları)
- [Nasıl Katkıda Bulunabilirim?](#nasıl-katkıda-bulunabilirim)
- [Geliştirme Ortamı](#geliştirme-ortamı)
- [Kod Standartları](#kod-standartları)
- [Pull Request Süreci](#pull-request-süreci)
- [Commit Mesajları](#commit-mesajları)

---

## 📜 Davranış Kuralları

Bu proje, tüm katılımcıların saygılı ve yapıcı bir ortamda çalışmasını bekler. Lütfen:

- Saygılı ve profesyonel olun
- Yapıcı eleştiriler sunun
- Farklı bakış açılarını kabul edin
- Topluluk için en iyi olanı düşünün

---

## 🚀 Nasıl Katkıda Bulunabilirim?

### 🐛 Bug Raporlama

1. Önce [mevcut issue'ları](https://github.com/yourusername/securechat/issues) kontrol edin
2. Yeni bir issue açın ve şunları belirtin:
   - Bug'ın açık bir açıklaması
   - Yeniden üretme adımları
   - Beklenen vs gerçekleşen davranış
   - Ortam bilgileri (OS, Python sürümü, vb.)

### 💡 Özellik Önerisi

1. [Discussions](https://github.com/yourusername/securechat/discussions) bölümünde önerin
2. Özelliğin neden faydalı olacağını açıklayın
3. Topluluk geri bildirimi bekleyin

### 🔧 Kod Katkısı

1. Projeyi fork edin
2. Feature branch oluşturun
3. Değişikliklerinizi yapın
4. Testleri çalıştırın
5. Pull Request açın

---

## 🛠️ Geliştirme Ortamı

### Kurulum

```bash
# Repository'yi klonla
git clone https://github.com/yourusername/securechat.git
cd securechat

# Sanal ortam oluştur
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# veya
.venv\Scripts\activate  # Windows

# Bağımlılıkları yükle
pip install -r requirements.txt

# Geliştirme araçlarını yükle
pip install ruff mypy pytest pytest-asyncio bandit

# Pre-commit hooks kur
pip install pre-commit
pre-commit install
```

### Testleri Çalıştırma

```bash
# Tüm testler
pytest

# Belirli test dosyası
pytest tests/test_encryption.py -v

# Coverage ile
pytest --cov=. --cov-report=html
```

### Linting

```bash
# Ruff linter
ruff check .

# Ruff formatter
ruff format .

# Type checking
mypy .

# Security check
bandit -r . -x ./tests
```

---

## 📏 Kod Standartları

### Python Stili

- **Line length**: Maksimum 120 karakter
- **Formatter**: Ruff
- **Import sıralaması**: isort (ruff ile)
- **Type hints**: Mümkün olduğunca kullanın

### Docstring Formatı

```python
def example_function(param1: str, param2: int) -> bool:
    """
    Fonksiyonun kısa açıklaması.
    
    Daha uzun açıklama gerekiyorsa buraya yazılır.
    
    Args:
        param1: Birinci parametre açıklaması
        param2: İkinci parametre açıklaması
        
    Returns:
        Dönüş değeri açıklaması
        
    Raises:
        ValueError: Hata durumu açıklaması
    """
    pass
```

### Test Yazımı

- Her yeni özellik için test yazın
- Test dosyaları `tests/` dizininde olmalı
- Test fonksiyonları `test_` ile başlamalı
- pytest fixtures kullanın

---

## 🔀 Pull Request Süreci

### Açmadan Önce

1. ✅ Tüm testler geçiyor mu?
2. ✅ Linting hataları düzeltildi mi?
3. ✅ Yeni özellik için test yazıldı mı?
4. ✅ Dokümantasyon güncellendi mi?

### PR Açarken

1. Açıklayıcı bir başlık kullanın
2. Değişiklikleri detaylı açıklayın
3. İlgili issue'ları referans verin (`Fixes #123`)
4. Gerekli kontrolleri bekleyin

### İnceleme Süreci

- En az 1 onay gerekli
- CI/CD kontrolleri geçmeli
- Çakışmalar çözülmeli

---

## 📝 Commit Mesajları

[Conventional Commits](https://www.conventionalcommits.org/) standardını kullanıyoruz:

```
<type>(<scope>): <description>

[optional body]

[optional footer(s)]
```

### Tipler

| Tip | Açıklama |
|-----|----------|
| `feat` | Yeni özellik |
| `fix` | Bug düzeltmesi |
| `docs` | Dokümantasyon |
| `style` | Kod stili (formatting) |
| `refactor` | Refactoring |
| `test` | Test ekleme/düzeltme |
| `chore` | Bakım işleri |

### Örnekler

```
feat(encryption): add AES-256-GCM support

fix(server): resolve rate limiting issue

docs(readme): update installation instructions

test(security): add anomaly detector tests
```

---

## 🙏 Teşekkürler

Katkılarınız bu projeyi daha iyi hale getiriyor. Sorularınız için [Discussions](https://github.com/yourusername/securechat/discussions) bölümünü kullanabilirsiniz.

---

<div align="center">

**SecureChat** - *Güvenli iletişim, her yerde.*

</div>
