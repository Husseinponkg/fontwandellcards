import logging
import os

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from routes.auth import router as auth_router
from routes.admin import admin as admin_router
from services.cards import STATIC_DIR, router as cards_router
from routes.sms import router_sms as sms_router
from routes.packages import router_package as package_router
from routes.payments import router as payments_router
   
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")


default_origins = [
    "https://fontwandelevents.com",
    "https://www.fontwandelevents.com",
    "http://localhost:5173",
    "http://localhost:3000",
]
origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", ",".join(default_origins)).split(",")
    if origin.strip()
]

app = FastAPI(
    title="FontSmartCards API",
    description="API for FontSmartCards application",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/auth", tags=["Authentication"])
app.include_router(cards_router, prefix="/cards", tags=["Cards"])
app.include_router(admin_router,prefix="/admin",tags=["admins"])
app.mount("/cards/static", StaticFiles(directory=STATIC_DIR), name="cards_static")
app.include_router(sms_router,prefix='/sms')
app.include_router(package_router,prefix="/package")
app.include_router(payments_router,prefix="/payments",tags=["Payments"])

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, log_level="info")