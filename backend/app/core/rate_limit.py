import structlog
from fastapi import Request, Response, HTTPException
from fastapi_limiter.depends import RateLimiter
from fastapi_limiter import FastAPILimiter

logger = structlog.get_logger(__name__)

class SafeRateLimiter(RateLimiter):
    """
    A graceful wrapper around fastapi_limiter's RateLimiter.
    If Redis is unavailable (either at startup or during runtime),
    it allows the request to pass instead of crashing the API with a 500 error.
    """
    async def __call__(self, request: Request, response: Response):
        # Check if FastAPILimiter was successfully initialized
        if getattr(FastAPILimiter, "redis", None) is None:
            return

        try:
            await super().__call__(request, response)
        except Exception as e:
            # Re-raise actual 429 Too Many Requests errors
            if isinstance(e, HTTPException):
                raise e
            # Fail-open: log connection/timeout errors and allow the request
            logger.warning("rate_limit_bypassed_error", error=str(e))
