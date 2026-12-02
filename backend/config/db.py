import asyncio
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from fastapi import HTTPException
from psycopg import AsyncConnection



load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


async def createConnection():
    try:
        conn = await AsyncConnection.connect(
            host=os.environ.get("DB_HOST", "localhost"),
            port=int(os.environ.get("DB_PORT", 5432)),
            user=os.environ.get("DB_USER"),
            password=os.environ.get("DB_PASSWORD"),
            dbname=os.environ.get("DB_NAME"),
        )
        print("Database connection established", os.getenv("DB_NAME"))
        return conn
    except Exception as e:
        print("Error occurred while connecting to the database:", e)
        raise HTTPException(status_code=500, detail="Database connection error")


async def main():
    conn = await createConnection()
    await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
