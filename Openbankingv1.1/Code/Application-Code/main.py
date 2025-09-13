import os
import random
import string
from datetime import datetime, timedelta
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, relationship, Session

# ============================
# Database Config (Windows Auth)
# ============================
DATABASE_URL = (
    "mssql+pyodbc://@192.168.0.107/OpenBanking"
    "?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ============================
# Models
# ============================
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    account_number = Column(String(20), unique=True, nullable=False)
    sort_code = Column(String(10), nullable=False)
    location = Column(String(100), nullable=False)
    balance = Column(Float, default=1000.0)

    sent_transactions = relationship(
        "Transaction",
        foreign_keys="Transaction.sender_id",
        back_populates="sender",
    )
    received_transactions = relationship(
        "Transaction",
        foreign_keys="Transaction.receiver_id",
        back_populates="receiver",
    )


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id"))
    receiver_id = Column(Integer, ForeignKey("users.id"))
    amount = Column(Float, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

    sender = relationship("User", foreign_keys=[sender_id], back_populates="sent_transactions")
    receiver = relationship("User", foreign_keys=[receiver_id], back_populates="received_transactions")


# Create tables
Base.metadata.create_all(bind=engine)

# ============================
# Security & Auth
# ============================
SECRET_KEY = "your-secret-key"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password):
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# ============================
# Helper Functions
# ============================
def generate_account_number():
    return ''.join(random.choices(string.digits, k=10))

def generate_sort_code():
    return "-".join(["".join(random.choices(string.digits, k=2)) for _ in range(3)])

def random_location():
    locations = [
        "London", "Manchester", "Birmingham", "Liverpool", "Leeds",
        "Bristol", "Glasgow", "Edinburgh", "Cardiff", "Belfast"
    ]
    return random.choice(locations)

# ============================
# Pydantic Schemas
# ============================
class UserCreate(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    username: str
    balance: float
    account_number: str
    sort_code: str
    location: str

    class Config:
        orm_mode = True


class Token(BaseModel):
    access_token: str
    token_type: str


class TransferRequest(BaseModel):
    receiver_username: str
    amount: float


class TransactionResponse(BaseModel):
    id: int
    sender: str
    receiver: str
    amount: float
    timestamp: datetime

    class Config:
        orm_mode = True


# ============================
# FastAPI App
# ============================
app = FastAPI(title="OpenBanking Wallet API", version="1.1.0")


# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ============================
# User Auth Routes
# ============================
@app.post("/auth/signup", response_model=UserResponse)
def signup(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.username == user.username).first()
    if db_user:
        raise HTTPException(status_code=409, detail="Username already registered")

    hashed_password = get_password_hash(user.password)
    new_user = User(
        username=user.username,
        hashed_password=hashed_password,
        account_number=generate_account_number(),
        sort_code=generate_sort_code(),
        location=random_location(),
        balance=1000.00,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@app.post("/auth/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


# ============================
# Current User Helper
# ============================
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    return user


# ============================
# Wallet Routes
# ============================
@app.get("/me", response_model=UserResponse)
def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user


@app.post("/wallet/transfer")
def transfer(req: TransferRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    receiver = db.query(User).filter(User.username == req.receiver_username).first()
    if not receiver:
        raise HTTPException(status_code=404, detail="Receiver not found")
    if current_user.balance < req.amount:
        raise HTTPException(status_code=400, detail="Insufficient funds")

    # Deduct & Add
    current_user.balance -= req.amount
    receiver.balance += req.amount

    # Save transaction
    txn = Transaction(sender_id=current_user.id, receiver_id=receiver.id, amount=req.amount)
    db.add(txn)
    db.commit()
    db.refresh(txn)

    return {"message": "Transfer successful", "transaction_id": txn.id}


@app.get("/wallet/transactions", response_model=List[TransactionResponse])
def get_transactions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    txns = db.query(Transaction).filter(
        (Transaction.sender_id == current_user.id) | (Transaction.receiver_id == current_user.id)
    ).all()

    return [
        TransactionResponse(
            id=txn.id,
            sender=txn.sender.username if txn.sender else "N/A",
            receiver=txn.receiver.username if txn.receiver else "N/A",
            amount=txn.amount,
            timestamp=txn.timestamp,
        )
        for txn in txns
    ]


@app.get("/healthz")
def health_check():
    return {"status": "ok"}
