"""Suivi des nouveaux membres (EB-042), en lecture : les étapes ne se cochent jamais à la main."""

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_now, require_right
from app.modules.integration.new_members import NEW_MEMBERS, list_new_members
from app.modules.integration.schemas import NewMembersRead

router = APIRouter(prefix="/nouveaux-membres", tags=["integration"])


@router.get("", response_model=NewMembersRead, dependencies=[Depends(require_right(*NEW_MEMBERS, "read"))])
def get_new_members(db: Session = Depends(get_db), now: datetime = Depends(get_now)) -> NewMembersRead:
    return list_new_members(db, now)
