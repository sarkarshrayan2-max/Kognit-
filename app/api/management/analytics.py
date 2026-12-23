from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.auth import require_teacher_or_above
from app.core.database import get_db
from app.models.user import User
from app.services.management.analytics import get_system_analytics

router = APIRouter(prefix="/analytics")


@router.get("")
def get_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher_or_above),
):
    return get_system_analytics(db, actor=current_user)
