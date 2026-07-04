from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.exceptions import ApprovalError
from app.logger import logger
from app.routers import approval_requests, health


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Approval Service started succussfully")
    yield
    logger.info("Approval Service stopped")


limiter = Limiter(key_func=get_remote_address)


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title="Approval Service",
        version="1.0.0",
        description="""
# API для согласования контента

## Аутентификация
Используйте **кнопку Authorize** в Swagger UI для ввода заголовков:
- **X-Workspace-Id**: Идентификатор workspace (например: `ws_1`)
- **X-User-Id**: Идентификатор пользователя (например: `usr_1`)
- **X-Actions**: Список разрешённых действий через запятую (например: `approval:read,approval:create,approval:decide,approval:cancel`)

## Доступные действия
- `approval:read` — чтение заявок
- `approval:create` — создание заявок
- `approval:decide` — одобрение/отклонение заявок
- `approval:cancel` — отмена заявок
        """,
        routes=app.routes,
    )
    openapi_schema["components"] = openapi_schema.get("components", {})
    openapi_schema["components"]["securitySchemes"] = {
        "WorkspaceAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "X-Workspace-Id",
            "description": "Идентификатор workspace (например: ws_1)",
        },
        "UserAuth": {
            "type": "apiKey",
            "in": "header", 
            "name": "X-User-Id",
            "description": "Идентификатор пользователя (например: usr_1)",
        },
        "ActionsAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "X-Actions",
            "description": "Список действий через запятую (например: approval:read,approval:create)",
        },
    }
    openapi_schema["security"] = [
        {"WorkspaceAuth": []},
        {"UserAuth": []},
        {"ActionsAuth": []},
    ]
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app = FastAPI(
    title="Approval Service",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)
app.openapi = custom_openapi
app.state.limiter = limiter

app.include_router(health.router)
app.include_router(approval_requests.router)


@app.middleware("http")
async def add_limiter_header(request: Request, call_next):
    """Добавляет заголовки rate limiting в ответ."""
    response = await call_next(request)
    response.headers["X-RateLimit-Limit"] = "100"
    response.headers["X-RateLimit-Remaining"] = "99"
    return response


@app.exception_handler(ApprovalError)
async def approval_error_handler(request: Request, exc: ApprovalError):
    logger.warning("request_failed",
                   extra={
                       "path": request.url.path,
                       "method": request.method,
                       "status_code": exc.status_code,
                   })
    return JSONResponse(status_code=exc.status_code,
                        content={"detail": exc.message})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request,
                                    exc: RequestValidationError):
    logger.warning("validation_failed",
                   extra={
                       "path": request.url.path,
                       "method": request.method,
                   })
    return JSONResponse(status_code=422,
                        content=jsonable_encoder({"detail": exc.errors()}))
