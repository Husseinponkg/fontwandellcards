from datetime import datetime, timedelta, timezone
from bcrypt import hashpw, gensalt, checkpw
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request, status
from jwt import decode, encode, exceptions
from pathlib import Path
from dotenv import load_dotenv
import os


# Load environment variables from .env file
load_dotenv(Path(__file__).parent.parent / ".env")

class AuthMiddleware:
    def __init__(self, secret_key: str | None = None, algorithm: str = "HS256"):
        self.secret_key = os.getenv("SECRET_KEY") or secret_key
        self.algorithm = algorithm

    # Use with Depends(auth_middleware) on protected FastAPI routes
    async def __call__(self, request: Request) -> dict:
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authorization header missing",
            )

        parts = auth_header.split(" ")
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Authorization header format. Expected: Bearer <token>",
            )

        token = parts[1]
        payload = await self.verify_token(token)
        request.state.user = payload
        return payload

    async def hash_password(self, password: str) -> str:
        salt = gensalt()
        hashed_password = hashpw(password.encode("utf-8"), salt)
        return hashed_password.decode("utf-8")

    async def verify_password(self, password: str, hashed_password: str) -> bool:
        if not hashed_password or not isinstance(hashed_password, str):
            return False
        if not hashed_password.startswith(("$2a$", "$2b$", "$2y$")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Stored password is not a bcrypt hash. Reset this account password.",
            )
        try:
            return checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Stored password hash is invalid. Reset this account password.",
            )

    async def encrypt_data(self, data: str, encryption_key: str) -> str:
        fernet = Fernet(encryption_key.encode("utf-8"))
        encrypted_data = fernet.encrypt(data.encode("utf-8"))
        return encrypted_data.decode("utf-8")

    async def decrypt_data(self, encrypted_data: str, encryption_key: str) -> str:
        try:
            fernet = Fernet(encryption_key.encode("utf-8"))
            decrypted_data = fernet.decrypt(encrypted_data.encode("utf-8"))
            return decrypted_data.decode("utf-8")
        except InvalidToken:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid encryption key or corrupted data",
            )

    async def generate_token(self, payload: dict, expires_in_minutes: int = 1440) -> str:
        to_encode = payload.copy()
        expire = datetime.now(timezone.utc) + timedelta(minutes=expires_in_minutes)
        to_encode["exp"] = expire
        return encode(to_encode, self.secret_key, algorithm=self.algorithm)

    async def verify_token(self, token: str) -> dict:
        try:
            return decode(token, self.secret_key, algorithms=[self.algorithm])
        except exceptions.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired",
            )
        except exceptions.InvalidTokenError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            )

    async def get_user_from_token(self, token: str) -> dict:
        return await self.verify_token(token)
