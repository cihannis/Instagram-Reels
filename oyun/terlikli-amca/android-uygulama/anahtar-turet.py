# Play Store yükleme anahtarını tek bir gizli paroladan TÜRETİR: aynı parola her derlemede aynı RSA anahtarını ve
# aynı sertifikayı verir. Böylece anahtar dosyası hiçbir yerde saklanmaz (depo herkese açık); yalnızca GitHub'daki
# ANAHTAR_SIFRE sırrı gerekir. Parola uzun ve rastgele olmalı (en az 6 rastgele kelime ya da 24+ karakter):
# anahtarın gücü parolanın gücüdür.
# Çalıştırma:  ANAHTAR_SIFRE=... python3 anahtar-turet.py cikti.p12   → PKCS#12 dosyası, takma ad "yukleme"
import hashlib, hmac, os, sys, datetime
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12

sifre = os.environ.get('ANAHTAR_SIFRE', '')
if len(sifre) < 16: sys.exit('ANAHTAR_SIFRE en az 16 karakter olmalı')
tohum = hashlib.pbkdf2_hmac('sha256', sifre.encode(), b'terlikli-amca/yukleme-anahtari/v1', 600_000, 64)

class Akis:   # HMAC-SHA256 sayaç kipinde belirlenimci bayt akışı
    def __init__(self, k): self.k, self.n = k, 0
    def bayt(self, m):
        out = b''
        while len(out) < m: self.n += 1; out += hmac.new(self.k, self.n.to_bytes(8, 'big'), 'sha256').digest()
        return out[:m]
    def sayi(self, bit): return int.from_bytes(self.bayt(bit // 8), 'big')

def asal_mi(n, ak):
    if n < 2: return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0: return n == p
    d, s = n - 1, 0
    while d % 2 == 0: d //= 2; s += 1
    for _ in range(40):   # Miller–Rabin, tabanlar akıştan
        a = 2 + ak.sayi(n.bit_length() + 64) % (n - 3)
        x = pow(a, d, n)
        if x in (1, n - 1): continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1: break
        else: return False
    return True

E = 65537
def asal(ak, bit):
    while True:
        p = ak.sayi(bit) | (3 << (bit - 2)) | 1   # en üst iki bit 1: çarpım tam 2*bit uzunlukta
        if p % E != 1 and asal_mi(p, ak): return p

ak = Akis(tohum)
p = asal(ak, 1536); q = asal(ak, 1536)   # 3072 bit RSA
if p < q: p, q = q, p
n, phi = p * q, (p - 1) * (q - 1)
d = pow(E, -1, phi)
anahtar = rsa.RSAPrivateNumbers(p, q, d, d % (p - 1), d % (q - 1), pow(q, -1, p), rsa.RSAPublicNumbers(E, n)).private_key()

ad = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Terlikli Amca'), x509.NameAttribute(NameOID.COUNTRY_NAME, 'TR')])
bas = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
sert = (x509.CertificateBuilder().subject_name(ad).issuer_name(ad).public_key(anahtar.public_key())
        .serial_number(int.from_bytes(tohum[:16], 'big') >> 1).not_valid_before(bas).not_valid_after(bas.replace(year=2076))
        .sign(anahtar, hashes.SHA256()))   # PKCS#1 v1.5 imzası belirlenimci: sertifika her seferinde aynı
veri = pkcs12.serialize_key_and_certificates(b'yukleme', anahtar, sert, None, serialization.BestAvailableEncryption(sifre.encode()))
with open(sys.argv[1], 'wb') as f: f.write(veri)
print('yükleme anahtarı hazır, SHA-256 parmak izi:', sert.fingerprint(hashes.SHA256()).hex(':').upper())
