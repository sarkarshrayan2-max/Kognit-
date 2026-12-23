from fastapi import APIRouter

from app.api.management.activity import router as activity_router
from app.api.management.analytics import router as analytics_router
from app.api.management.attendance import router as attendance_router
from app.api.management.quotas import router as quotas_router
from app.api.management.roles import router as roles_router
from app.api.management.suspensions import router as suspensions_router
from app.api.management.users import router as users_router

router = APIRouter(prefix="/management", tags=["Management"])

router.include_router(users_router)
router.include_router(roles_router)
router.include_router(suspensions_router)
router.include_router(activity_router)
router.include_router(analytics_router)
router.include_router(attendance_router)
router.include_router(quotas_router)
