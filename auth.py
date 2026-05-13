
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from datetime import datetime, timedelta
from typing import Optional
from dotenv import load_dotenv
import os

from database import get_db
from models import User, FriendRequest, FriendStatus

load_dotenv()

SECRET_KEY                  = os.getenv("SECRET_KEY")
ALGORITHM                   = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60))

router      = APIRouter(prefix="/auth", tags=["Auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
http_bearer = HTTPBearer()


# --- Schemas ||||||||||||||-------------

class RegisterData(BaseModel):
    username:     str
    email:        str
    password:     str
    display_name: Optional[str] = None
    location:     Optional[str] = None
    work:         Optional[str] = None

class LoginData(BaseModel):
    email:    str
    password: str

class ProfileUpdate(BaseModel):
    display_name: Optional[str] = None
    bio:          Optional[str] = None
    location:     Optional[str] = None
    work:         Optional[str] = None


# --- Helpers ||||||||||||||-------------

def hash_password(p: str) -> str:
    return pwd_context.hash(p)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire    = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(http_bearer),
    db: Session = Depends(get_db)
) -> User:
    err = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token"
    )
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise err
    except JWTError:
        raise err

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise err
    return user


# --- Friend status helper ||||||||||||||
# Returns the friendship status between two users.
# Used by serialize_user so every profile knows the relationship state.

def get_friend_status(user_a_id: int, user_b_id: int, db: Session) -> dict:
    if user_a_id == user_b_id:
        return {"status": "self"}

    req = db.query(FriendRequest).filter(
        or_(
            and_(
                FriendRequest.sender_id   == user_a_id,
                FriendRequest.receiver_id == user_b_id
            ),
            and_(
                FriendRequest.sender_id   == user_b_id,
                FriendRequest.receiver_id == user_a_id
            )
        )
    ).first()

    if not req:
        return {"status": "none"}

    if req.status == FriendStatus.accepted:
        return {"status": "friends"}

    if req.status == FriendStatus.pending:
        # Did I send it or receive it?
        if req.sender_id == user_a_id:
            return {"status": "request_sent", "request_id": req.id}
        else:
            return {"status": "request_received", "request_id": req.id}

    return {"status": "none"}


def serialize_user(user: User, db: Session, current_user_id: int = None) -> dict:
    friend_count = db.query(FriendRequest).filter(
        FriendRequest.status == FriendStatus.accepted,
        or_(
            FriendRequest.sender_id   == user.id,
            FriendRequest.receiver_id == user.id
        )
    ).count()

    data = {
        "id":           user.id,
        "username":     user.username,
        "display_name": user.display_name,
        "bio":          user.bio,
        "avatar_url":   user.avatar_url,
        "cover_url":    user.cover_url,
        "location":     user.location,
        "work":         user.work,
        "friend_count": friend_count,
        "joined":       user.created_at.isoformat(),
    }

    if current_user_id and current_user_id != user.id:
        data["friendship"] = get_friend_status(current_user_id, user.id, db)

    return data


# --- Routes ||||||||||||||--------------

@router.post("/register", status_code=201)
def register(data: RegisterData, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if db.query(User).filter(User.username == data.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")

    user = User(
        username        = data.username.strip().lower(),
        email           = data.email.strip().lower(),
        hashed_password = hash_password(data.password),
        display_name    = data.display_name or data.username,
        location        = data.location,
        work            = data.work,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return serialize_user(user, db)


@router.post("/login")
def login(data: LoginData, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email.lower()).first()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token({"sub": str(user.id)})
    return {
        "access_token": token,
        "token_type":   "bearer",
        "user":         serialize_user(user, db, user.id)
    }


@router.get("/me")
def me(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    return serialize_user(current_user, db, current_user.id)


@router.patch("/me")
def update_profile(
    data:         ProfileUpdate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    if data.display_name is not None:
        current_user.display_name = data.display_name
    if data.bio is not None:
        current_user.bio = data.bio
    if data.location is not None:
        current_user.location = data.location
    if data.work is not None:
        current_user.work = data.work
    db.commit()
    db.refresh(current_user)
    return serialize_user(current_user, db, current_user.id)


@router.get("/search")
def search_users(
    q:            str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    users = (
        db.query(User)
        .filter(
            User.id != current_user.id,
            or_(
                User.username.ilike(f"%{q}%"),
                User.display_name.ilike(f"%{q}%")
            )
        )
        .limit(10)
        .all()
    )
    return [serialize_user(u, db, current_user.id) for u in users]


@router.get("/users/{username}")
def get_profile(
    username:     str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return serialize_user(user, db, current_user.id)