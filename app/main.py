
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import auth, events, chat, voice, profile, planner,admin
from app.core.config import settings
from app.routers import plans, insights

app = FastAPI(title="Lumine API", version="0.3.0")

# CORS para desarrollo (ajusta en producción)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(profile.router, prefix="/profile", tags=["profile"]) 
app.include_router(events.router, prefix="/events", tags=["events"])
app.include_router(planner.router, prefix="/api", tags=["planner"])
app.include_router(chat.router, prefix="/chat", tags=["chat"])
app.include_router(voice.router, prefix="/chat", tags=["voice"]) 
app.include_router(admin.router, prefix="/api", tags=["admin"])  

app.include_router(plans.router, prefix="/api", tags=["planes"])
app.include_router(insights.router, prefix="/api", tags=["insights"])

@app.get("/")
async def root():
    return {"message": "Lumine API funcionando"}


