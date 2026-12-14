"""FastAPI-приложение: 9 эндпоинтов из ТЗ §5, orjson-ответы, обработка ошибок."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, ORJSONResponse

from degradation import __version__
from degradation.api.errors import ApiError
from degradation.api.routes import router
from degradation.api.schemas import ErrorBody

app = FastAPI(
    title="MI-Degradation-Lab API",
    version=__version__,
    description="Устойчивость MI-декодеров к деградации ЭЭГ (ТЗ §5)",
    default_response_class=ORJSONResponse,
)
app.include_router(router)


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    body = ErrorBody(error=exc.error, detail=exc.detail)
    return JSONResponse(status_code=exc.status_code, content=body.model_dump())


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content=ErrorBody(error="unprocessable", detail=str(exc.errors()[:3])).model_dump(),
    )
