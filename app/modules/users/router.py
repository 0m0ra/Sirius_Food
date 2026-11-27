from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from app.database import get_db
from app.schemas import Register
from app.core.dependencies import get_current_user
from app.core.security import hash_password, verify_password, token
from app.core.rate_limit import check_login
from .repository import UserRepository
from .service import UserService
router = APIRouter()
def public(user):
    return {"id": user.id, "name": user.name, "email": user.email,
            "role": user.role, "balance": str(user.balance)}
@router.post("/users/register", status_code=201)
def register(p: Register, db=Depends(get_db)):
    return public(UserService(UserRepository(db), hash_password).register(p.name, str(p.email), p.password))
@router.post("/auth/login")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)):
    check_login(request.client.host if request.client else "unknown", form.username)
    user = UserRepository(db).by_email(form.username.lower())
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")
    return {"access_token": token(user.id), "token_type": "bearer"}
@router.get("/users/me")
def me(user=Depends(get_current_user)):
    return public(user)
