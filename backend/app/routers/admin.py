from fastapi import APIRouter, HTTPException, status

from app.db import DbSession
from app.models import User, list_users
from app.schemas import UserOut, UserStatusIn
from app.security import AdminUser

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/users", response_model=list[UserOut])
def users(_: AdminUser, db: DbSession) -> list[User]:
    return list_users(db)


@router.patch("/users/{user_id}", response_model=UserOut)
def set_status(user_id: int, body: UserStatusIn, admin: AdminUser, db: DbSession) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == admin.id and not body.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="You can't deactivate your own account")
    user.is_active = body.is_active
    db.commit()
    return user
