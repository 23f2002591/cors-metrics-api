import time
import uuid
from statistics import mean as _mean

from fastapi import FastAPI, Request, Query
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
ALLOWED_ORIGIN = "https://dash-ff2eet.example.com"
EMAIL = "23f2002591@ds.study.iitm.ac.in"

app = FastAPI()


# ----------------------------------------------------------------------------
# Middleware: X-Request-ID + X-Process-Time on EVERY response
# ----------------------------------------------------------------------------
class TimingAndRequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{duration:.6f}"
        return response


app.add_middleware(TimingAndRequestIdMiddleware)


# ----------------------------------------------------------------------------
# Middleware: strict per-origin CORS (no wildcard, only ALLOWED_ORIGIN)
# We hand-roll this instead of using FastAPI's CORSMiddleware so we have full
# control over preflight (OPTIONS) handling and guarantee no ACAO header is
# ever sent to a disallowed origin.
# ----------------------------------------------------------------------------
class StrictCORSMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        origin = request.headers.get("origin")

        # Handle preflight requests directly
        if request.method == "OPTIONS":
            if origin == ALLOWED_ORIGIN:
                headers = {
                    "Access-Control-Allow-Origin": ALLOWED_ORIGIN,
                    "Access-Control-Allow-Methods": "GET, OPTIONS",
                    "Access-Control-Allow-Headers": "*",
                    "Access-Control-Max-Age": "600",
                    "Vary": "Origin",
                }
                return Response(status_code=200, headers=headers)
            else:
                # No ACAO header for disallowed / missing origins
                return Response(status_code=400)

        # Normal requests
        response = await call_next(request)
        if origin == ALLOWED_ORIGIN:
            response.headers["Access-Control-Allow-Origin"] = ALLOWED_ORIGIN
            response.headers["Vary"] = "Origin"
        return response


app.add_middleware(StrictCORSMiddleware)


# ----------------------------------------------------------------------------
# Route
# ----------------------------------------------------------------------------
@app.get("/stats")
async def stats(values: str = Query(..., description="Comma-separated integers")):
    try:
        nums = [int(v.strip()) for v in values.split(",") if v.strip() != ""]
    except ValueError:
        return JSONResponse(
            status_code=400, content={"error": "values must be comma-separated integers"}
        )

    if not nums:
        return JSONResponse(
            status_code=400, content={"error": "values must contain at least one integer"}
        )

    result = {
        "email": EMAIL,
        "count": len(nums),
        "sum": sum(nums),
        "min": min(nums),
        "max": max(nums),
        "mean": sum(nums) / len(nums),
    }
    return JSONResponse(content=result)


@app.get("/")
async def root():
    return {"status": "ok", "service": "cors-aware-metrics-api"}
