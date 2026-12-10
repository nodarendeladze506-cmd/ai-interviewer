"""აპლიკაციის შესასვლელი წერტილი. გაშვება: uvicorn main:app --reload"""

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR
from app.routes import router

app = FastAPI(title="AI გამსაუბრებელი")
app.include_router(router)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "static" / "index.html")
