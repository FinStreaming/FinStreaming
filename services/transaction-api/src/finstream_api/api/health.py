from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health/live")
def liveness() -> dict[str, str]:
    """Liveness endpoint to check if the application is running."""
    return {"status": "ok"}


@router.get("/health/ready")
def readiness() -> dict[str, str]:
    """Readiness endpoint to check if the application is ready to serve requests."""
    return {"status": "ready"}
