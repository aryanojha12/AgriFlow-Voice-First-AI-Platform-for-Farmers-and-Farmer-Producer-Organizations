from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .routers import ai, auth, farmer, farmer_services, fpo, fpo_requests
from .security import Actor, require_manager
from .seed import reset_and_seed, seed_if_empty
from .services.common import ServiceError


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_if_empty()  # creates tables; seeds demo data only when the database is empty
    yield


app = FastAPI(title="AgriFlow API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_list, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(ServiceError)
async def service_error(_: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


app.include_router(auth.router)
app.include_router(farmer.router)
app.include_router(farmer_services.router)
app.include_router(fpo.router)
app.include_router(fpo_requests.router)
app.include_router(ai.router)


@app.post("/api/demo/reset", tags=["demo"])
def demo_reset(actor: Actor = Depends(require_manager)):
    if not get_settings().demo_mode or actor.role != "manager":
        raise HTTPException(403, "Demo reset is only available to managers in demo mode")
    reset_and_seed()
    return {"ok": True}
