from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from app.core.config import JWT_SECRET
def hash_password(password):
    raw = password.encode()
    if len(raw) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode()
def verify_password(password, hashed):
    return len(password.encode()) <= 72 and bcrypt.checkpw(password.encode(), hashed.encode())
def token(user_id):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=30),
                       "iss": "sirius-food", "aud": "sirius-api"}, JWT_SECRET, algorithm="HS256")
def decode(value):
    return jwt.decode(value, JWT_SECRET, algorithms=["HS256"], issuer="sirius-food",
                      audience="sirius-api", options={"require": ["sub", "exp", "iat"]})
