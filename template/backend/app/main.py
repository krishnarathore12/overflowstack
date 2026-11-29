from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute

from app.core import health
from app.core.errors import install_error_handlers
from app.registry import feature_routers


def operation_id(route: APIRoute) -> str:
    return route.name


def create_app() -> FastAPI:
    application = FastAPI(
        title="API",
        version="0.1.0",
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url=None,
        generate_unique_id_function=operation_id,
    )
    api = APIRouter(prefix="/api")
    api.include_router(health.router)
    for router in feature_routers():
        api.include_router(router)
    application.include_router(api)
    install_error_handlers(application)
    return application


app = create_app()
