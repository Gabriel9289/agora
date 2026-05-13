from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from database import Base, engine
import models  # noqa

from auth import router as auth_router
from friends import router as friends_router
from posts import router as posts_router
from notifications import router as notifications_router
from groups import router as groups_router
from events import router as events_router
from marketplace import router as marketplace_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Agora API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/app", StaticFiles(directory="frontend", html=True), name="frontend")

app.include_router(auth_router)
app.include_router(friends_router)
app.include_router(posts_router)
app.include_router(notifications_router)
app.include_router(groups_router)
app.include_router(events_router)
app.include_router(marketplace_router)

@app.get("/")
def root():
    return {"message": "Agora API is running"}