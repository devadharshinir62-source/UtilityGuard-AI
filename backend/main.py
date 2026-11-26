from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.config import settings
from backend.routes import router

app = FastAPI(
    title="AI Powered Troubleshooting Assistant API",
    description="Backend API for interactive troubleshooting of Air Compressors and VRV Units.",
    version="1.0.0",
)

# CORS middleware to permit seamless React frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routes
app.include_router(router)


@app.get("/health", tags=["System"])
async def health_check():
    """Health check endpoint to verify backend status."""
    return {
        "status": "ok",
        "service": "AI Powered Troubleshooting Assistant",
        "configured_provider": settings.LLM_PROVIDER,
        "configured_model": settings.LLM_MODEL or "Not Set",
    }
