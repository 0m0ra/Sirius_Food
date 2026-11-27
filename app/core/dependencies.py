import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from app.database import get_db
from app.models import User
from app.core.security import decode
oauth2 = OAuth2PasswordBearer(tokenUrl="auth/login")
def get_current_user(value=Depends(oauth2), db=Depends(get_db)):
    try:
        user = db.get(User, int(decode(value)["sub"]))
    except (jwt.InvalidTokenError, ValueError, KeyError):
        user = None
    if user is None:
        raise HTTPException(401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})
    return user
def require_role(*roles):
    def check(user=Depends(get_current_user)):
        if user.role not in roles:
            raise HTTPException(403, "Role not allowed")
        return user
    return check
