import uuid
from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class FintechAuditAndIdempotencyMiddleware(BaseHTTPMiddleware):
    """
    1. Attaches a unique X-Request-ID to every response for financial audit logging.
    2. Enforces that money-movement endpoints include an Idempotency-Key header.
    """

    PROTECTED_PATHS = {"/wallets/transfer"}

    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        if request.method == "POST" and request.url.path in self.PROTECTED_PATHS:
            idempotency_key = request.headers.get("Idempotency-Key")
            if not idempotency_key or len(idempotency_key.strip()) < 8:
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={
                        "detail": "Missing or invalid 'Idempotency-Key' header (minimum 8 characters required)."
                    },
                    headers={"X-Request-ID": request_id},
                )

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
