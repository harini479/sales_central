import hashlib
import base64
from cryptography.fernet import Fernet
from app.core.config import settings

class PhoneSecurity:
    @staticmethod
    def get_fernet() -> Fernet:
        # Generate stable fernet key if none or fallback
        key = settings.PHONE_ENCRYPTION_KEY
        # If key is not valid 32 url-safe base64, hash it to create valid Fernet key
        try:
            return Fernet(key.encode() if isinstance(key, str) else key)
        except Exception:
            derived_key = base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest())
            return Fernet(derived_key)

    @classmethod
    def encrypt_phone(cls, phone: str) -> str:
        f = cls.get_fernet()
        return f.encrypt(phone.strip().encode()).decode()

    @classmethod
    def decrypt_phone(cls, encrypted_token: str) -> str:
        f = cls.get_fernet()
        return f.decrypt(encrypted_token.strip().encode()).decode()

    @staticmethod
    def hash_phone(phone: str) -> str:
        # Standardize: digits only or clean string
        normalized = "".join(filter(str.isdigit, phone.strip()))
        salt = settings.PHONE_HASH_SALT
        salted = f"{salt}:{normalized}"
        return hashlib.sha256(salted.encode()).hexdigest()
