from fastapi import APIRouter

from app.interfaces.api.v1.routes.auth import router as auth_router
from app.interfaces.api.v1.routes.gamification import router as gamification_router
from app.interfaces.api.v1.routes.socratic import router as socratic_router
from app.interfaces.api.v1.routes.submissions import router as submissions_router
from app.interfaces.api.v1.routes.teacher import router as teacher_router
from app.interfaces.api.v1.routes.ws import router as ws_router
from app.interfaces.api.v1.routes.workspace import router as workspace_router
from app.interfaces.api.v1.routes.terminal import router as terminal_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(submissions_router)
api_router.include_router(socratic_router)
api_router.include_router(teacher_router)
api_router.include_router(gamification_router)
api_router.include_router(ws_router)
api_router.include_router(workspace_router)
api_router.include_router(terminal_router)
