import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from routes.auth import router as auth_router
from services.cards import STATIC_DIR, router as cards_router


app = FastAPI(
    title="FontSmartCards API",
    description="API for FontSmartCards application",
    version="1.0.0",
)


app.include_router(auth_router, prefix="/auth", tags=["Authentication"])
app.include_router(cards_router, prefix="/cards", tags=["Cards"])
app.mount("/cards/static", StaticFiles(directory=STATIC_DIR), name="cards_static")


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, log_level="info")