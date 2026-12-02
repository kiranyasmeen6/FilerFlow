"""Application-level AES-256-GCM encryption and SHA-256 fingerprints.

Stored file format:  b"FFE1" | 12-byte nonce | ciphertext + 16-byte GCM tag
The document_id is bound to the ciphertext as associated data, so an encrypted
file copied onto another document record will fail to decrypt.
"""
import base64
import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import get_settings

MAGIC = b"FFE1"
NONCE_LEN = 12


class DecryptionError(Exception):
    pass


def _key() -> bytes:
    raw = get_settings().file_encryption_key
    if not raw:
        raise RuntimeError("FILE_ENCRYPTION_KEY is not set. Run: python scripts/generate_keys.py")
    key = base64.b64decode(raw)
    if len(key) != 32:
        raise RuntimeError("FILE_ENCRYPTION_KEY must be base64 of exactly 32 bytes (AES-256).")
    return key


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encrypt_bytes(plaintext: bytes, associated_data: bytes) -> bytes:
    nonce = os.urandom(NONCE_LEN)
    return MAGIC + nonce + AESGCM(_key()).encrypt(nonce, plaintext, associated_data)


def decrypt_bytes(blob: bytes, associated_data: bytes) -> bytes:
    if not blob.startswith(MAGIC) or len(blob) < len(MAGIC) + NONCE_LEN + 16:
        raise DecryptionError("Stored file is not in FilerFlow encrypted format.")
    nonce = blob[len(MAGIC):len(MAGIC) + NONCE_LEN]
    try:
        return AESGCM(_key()).decrypt(nonce, blob[len(MAGIC) + NONCE_LEN:], associated_data)
    except InvalidTag:
        raise DecryptionError("Encrypted file failed its authentication check (it was changed or the key is wrong).")
