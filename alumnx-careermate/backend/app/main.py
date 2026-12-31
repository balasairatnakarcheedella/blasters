from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import analytics, auth, chat, health, jobs, resume
from app.database import initialize_database

app = FastAPI(title="Alumnx AI CareerMate API", version="0.1.0")

# Development only: restrict this to your deployed frontend domain in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(resume.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")

initialize_database()

@app.get("/")
def root():
    return {"message": "Alumnx AI CareerMate API"}
