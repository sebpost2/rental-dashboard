from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user, verify_origin
from app.core.limiter import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.user import Token, UserCreate, UserRead

COOKIE_NAME = "access_token"


def _cookie_attributes() -> dict:
    """Attributes shared by the Set-Cookie that creates the session cookie and
    the one that clears it. In production the frontend is on another site, so
    the cookie is SameSite=None; Secure. The clearing cookie has to match:
    browsers drop a SameSite=Lax Set-Cookie that arrives on a cross-site
    response, which would leave the session cookie in place after logout."""
    return {
        "key": COOKIE_NAME,
        "httponly": True,
        "secure": settings.is_production,
        "samesite": "none" if settings.is_production else "lax",
        "path": "/",
    }


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        value=token,
        max_age=settings.access_token_expire_minutes * 60,
        **_cookie_attributes(),
    )


def _normalize_email(email: str) -> str:
    """Emails are matched case-insensitively, so "Ana@x.com" and "ana@x.com"
    are the same account both at registration and at login."""
    return email.strip().lower()


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def register(request: Request, payload: UserCreate, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    existing = db.query(User).filter(func.lower(User.email) == email).first()
    if existing is not None:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(email=email, hashed_password=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token, dependencies=[Depends(verify_origin)])
@limiter.limit("10/minute")
def login(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = _normalize_email(form_data.username)
    user = db.query(User).filter(func.lower(User.email) == email).first()
    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(subject=user.email)
    _set_auth_cookie(response, access_token)
    return Token(access_token=access_token)


@router.post("/logout", dependencies=[Depends(verify_origin)])
def logout(response: Response):
    response.delete_cookie(**_cookie_attributes())
    return {"status": "ok"}


@router.get("/me", response_model=UserRead)
def me(current_user: User = Depends(get_current_user)):
    return current_user
