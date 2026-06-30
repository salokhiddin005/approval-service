import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.exceptions import DomainError
from app.logging_config import configure_logging
from app.routers import approval_requests, health

configure_logging()

app = FastAPI(title="approval-service", version="1.0.0")

app.include_router(health.router)
app.include_router(approval_requests.router)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id", str(uuid.uuid4()))
    response = await call_next(request)
    response.headers["X-Request-Id"] = request_id
    return response


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )
