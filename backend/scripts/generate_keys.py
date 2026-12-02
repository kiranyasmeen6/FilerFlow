"""Print fresh secrets for your .env file.

    python scripts/generate_keys.py
"""
import base64
import os
import secrets

print("# Copy these two lines into backend/.env")
print(f"JWT_SECRET={secrets.token_urlsafe(48)}")
print(f"FILE_ENCRYPTION_KEY={base64.b64encode(os.urandom(32)).decode()}")
print("# Keep FILE_ENCRYPTION_KEY safe: if you lose it, uploaded documents cannot be decrypted.")
