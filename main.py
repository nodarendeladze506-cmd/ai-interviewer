"""Application entry point. Run with: uvicorn main:app --reload"""

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR
from app.routes import router
from app.voiceprints import router as voiceprint_router

app = FastAPI(title="AI გამსაუბრებელი")
app.include_router(router)
app.include_router(voiceprint_router)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "static" / "index.html")
