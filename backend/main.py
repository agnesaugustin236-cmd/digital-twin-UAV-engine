
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes.engine import router as engine_router
from backend.api.routes.history import router as history_router
from backend.api.routes.auth import router as auth_router
from backend.api.routes.admin import router as admin_router
from backend.api.routes.assets import router as assets_router
from backend.api.routes.tasks import router as tasks_router
from backend.api.routes.operations import router as operations_router
from backend.auth.route_policy import enforce_route_policy


app = FastAPI(
    title="MALE UAV Aero-Piston Digital Twin",
    description=(
        "Backend API for the MALE UAV Aero-Piston Digital Twin system. "
        "Provides engine digital-twin and telemetry-related API services."
    ),
    version="1.0.0",
)


# ---------------------------------------------------------
# CORS CONFIGURATION
# ---------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost",
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5500",
        "http://localhost:5501",
        "http://localhost:5502",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5500",
        "http://127.0.0.1:5501",
        "http://127.0.0.1:5502",
    ],
    # Any local dev server port (Live Server, http.server, Vite, ...).
    # Without this, a dashboard served from an unlisted port is blocked
    # by CORS and silently shows zeros.
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------
# API ROUTERS
# ---------------------------------------------------------

# Existing routes: authentication + role/scope policy per route
# (backend/auth/route_policy.py). Route functions are unchanged.
app.include_router(engine_router, dependencies=[Depends(enforce_route_policy)])

app.include_router(history_router, dependencies=[Depends(enforce_route_policy)])

# Access control, workflow and audit routes (permission checks per endpoint).
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(assets_router)
app.include_router(tasks_router)
app.include_router(operations_router)


# ---------------------------------------------------------
# ROOT ENDPOINT
# ---------------------------------------------------------

@app.get("/")
def root():
    return {
        "system": "MALE UAV Aero-Piston Digital Twin",
        "status": "online",
        "version": "1.0.0",
    }


# ---------------------------------------------------------
# HEALTH CHECK
# ---------------------------------------------------------

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "MALE UAV Aero-Piston Digital Twin",
    }


# ---------------------------------------------------------
# APPLICATION INFO
# ---------------------------------------------------------

@app.get("/info")
def application_info():
    return {
        "system": "MALE UAV Aero-Piston Digital Twin",
        "version": "1.0.0",
        "status": "online",
        "components": [
            "Engine Digital Twin",
            "Telemetry",
            "Health Monitoring",
            "Anomaly Detection",
            "Fault Prediction",
            "Degradation Tracking",
            "Remaining Useful Life Prediction",
            "Fault Explainability",
            "Maintenance Advisory",
        ],
    }
