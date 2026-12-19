from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from finstream_api.api.health import router as health_router
from finstream_api.api.v1.router import router as v1_router
from finstream_api.core.config import Settings
from finstream_api.core.errors import register_exception_handlers
from finstream_api.middleware.correlation import CorrelationIdMiddleware
from finstream_api.services.transactions import UnconfiguredTransactionService

# AsyncIterator and asynccontextmanager support FASTAPI's startup/shutdown lifespan hook
# For example, you can use asynccontextmanager to create a database connection pool that is shared across all requests, and then close the pool when the application shuts down.
# For example, you can use AsyncIterator to create a generator that yields a database connection for each request, and then close the connection when the request is done.


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Lifespan hook for the FastAPI application."""
    # Perform startup tasks here (e.g., connect to a database, initialize resources)
    yield
    # Perform shutdown tasks here (e.g., close database connections, clean up resources)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    app_settings = settings if settings is not None else Settings()

    application = FastAPI(
        title=app_settings.app_name,
        description="FinStream Transaction API",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.transaction_service = UnconfiguredTransactionService()
    register_exception_handlers(application)
    application.add_middleware(CorrelationIdMiddleware)
    application.include_router(v1_router, prefix="/api/v1")
    application.include_router(health_router)

    return application


app = create_app()
