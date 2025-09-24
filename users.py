from fastapi import FastAPI, Depends, HTTPException
from typing import Optional
from sqlmodel import SQLModel, Field, Session, select
from db import get_session
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from dataclasses import dataclass
from db_model import User
import dto_model as dm

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 180
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
SECRET_KEY="09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7"



from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def authenticate_user(session: Session, username: str, password: str):
    user = await session.exec(select(User).where(User.username == username))
    user = user.first()
    if not user:
        return False
    if not verify_password(password, user.hashed_password):
        return False
    return user

async def get_current_user(token: str = Depends(oauth2_scheme), session: Session = Depends(get_session)):
    credentials_exception = HTTPException(status_code=401, detail="Could not validate credentials")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    user = await session.exec(select(User).where(User.username == username))
    user = user.first()
    if user is None:
        raise credentials_exception
    return user

def require_admin(current_user: User = Depends(get_current_user)):
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return current_user

def setup_users(app: FastAPI):
    @app.post("/register_user")
    async def register_user(user_data: dm.User, session: Session = Depends(get_session)):
        existing = session.exec(select(User).where(User.username == user_data.username))
        existing_em = session.exec(select(User).where(User.email == user_data.email))
        existing = (await existing).first()
        if existing:
            raise HTTPException(status_code=400, detail="Username already taken")
        existing_em = (await existing_em).first()
        if existing_em:
            raise HTTPException(status_code=400, detail="Email already taken")

        hashed_pw = hash_password(user_data.password)
        user = User(
            username=user_data.username,
            email=user_data.email,
            hashed_password=hashed_pw,
            is_admin=user_data.is_admin,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return {"msg": "User created"}


    @app.post("/login")
    async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)):
        user = await authenticate_user(session, form_data.username, form_data.password)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        access_token = create_access_token(data={"sub": user.username}, expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
        return {"access_token": access_token, "token_type": "bearer"}

    @app.get("/users/me")
    async def read_users_me(current_user: User = Depends(get_current_user)):
        return current_user

    @app.get("/admin-only")
    async def admin_data(current_admin: User = Depends(require_admin)):
        return {"msg": "Welcome, admin!"}

    @app.get("/users/all")
    async def list_users(session: Session = Depends(get_session), current_admin: User = Depends(require_admin)):
    # async def list_users(session: Session = Depends(get_session)):
        users = await session.exec(select(User))
        return users.all()
