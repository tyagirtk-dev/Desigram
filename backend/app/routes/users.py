import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session

from app.config import AVATAR_UPLOAD_DIR
from app.database import get_db
from app.models.user import User, UserStatus
from app.models.chat import BlockedUser
from app.schemas.auth import TokenResponse
from app.schemas.user import PublicUserOut, MeOut, ProfileUpdate, ChangePasswordRequest
from app.services.security import get_current_user, mask_mobile, hash_value, verify_value, create_access_token

router = APIRouter(prefix="/api/users", tags=["users"])

# Profile photo upload rules
ALLOWED_AVATAR_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_AVATAR_SIZE_BYTES = 5 * 1024 * 1024  # 5MB


def _to_me_out(user: User) -> MeOut:
    return MeOut(
        user_id=user.user_id,
        name=user.name,
        bio=user.bio,
        profile_photo_url=user.profile_photo_url,
        is_online=user.is_online,
        last_seen=user.last_seen,
        mobile_number_masked=mask_mobile(user.mobile_number),
        allow_chat_requests=user.allow_chat_requests,
        show_last_seen=user.show_last_seen,
        show_online_status=user.show_online_status,
        created_at=user.created_at,
    )


def serialize_public_user(user: User) -> PublicUserOut:
    """Applies the target user's own privacy settings before exposing their
    profile to anyone else - used by search, public profile lookup, and the
    chat list/window."""
    return PublicUserOut(
        user_id=user.user_id,
        name=user.name,
        bio=user.bio,
        profile_photo_url=user.profile_photo_url,
        is_online=user.is_online if user.show_online_status else False,
        last_seen=user.last_seen if user.show_last_seen else None,
    )


def _delete_avatar_file(profile_photo_url: str | None) -> None:
    if profile_photo_url and profile_photo_url.startswith("/static/uploads/avatars/"):
        file_path = AVATAR_UPLOAD_DIR / Path(profile_photo_url).name
        if file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass


@router.get("/me", response_model=MeOut)
def get_me(current_user: User = Depends(get_current_user)):
    return _to_me_out(current_user)


@router.put("/me", response_model=MeOut)
def update_me(payload: ProfileUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return _to_me_out(current_user)


@router.post("/me/photo", response_model=MeOut)
async def upload_profile_photo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change profile picture. Replaces (and deletes) any previous photo."""
    if file.content_type not in ALLOWED_AVATAR_TYPES:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG or WEBP images are allowed")

    contents = await file.read()
    if len(contents) > MAX_AVATAR_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="Image must be smaller than 5MB")
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    _delete_avatar_file(current_user.profile_photo_url)

    ext = ALLOWED_AVATAR_TYPES[file.content_type]
    filename = f"{current_user.id}_{uuid.uuid4().hex[:8]}{ext}"
    dest_path = AVATAR_UPLOAD_DIR / filename
    with open(dest_path, "wb") as f:
        f.write(contents)

    current_user.profile_photo_url = f"/static/uploads/avatars/{filename}"
    db.commit()
    db.refresh(current_user)
    return _to_me_out(current_user)


@router.delete("/me/photo", response_model=MeOut)
def remove_profile_photo(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Remove profile picture, falling back to initials in the UI."""
    _delete_avatar_file(current_user.profile_photo_url)
    current_user.profile_photo_url = None
    db.commit()
    db.refresh(current_user)
    return _to_me_out(current_user)


@router.post("/me/change-password", response_model=TokenResponse)
def change_password(
    payload: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change password - old password required, new password stored with the
    existing hashing system. Revokes every other session; returns a fresh
    token so the current device stays logged in."""
    if not verify_value(payload.old_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if verify_value(payload.new_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="New password must be different from the current password")

    current_user.password_hash = hash_value(payload.new_password)
    current_user.token_valid_after = datetime.now(timezone.utc)
    db.commit()

    token = create_access_token(subject=current_user.id)
    return TokenResponse(access_token=token)


@router.post("/me/logout-all-devices", response_model=TokenResponse)
def logout_all_devices(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Revokes every previously issued token (including on other devices) and
    returns a fresh token so the current device remains logged in."""
    current_user.token_valid_after = datetime.now(timezone.utc)
    db.commit()
    token = create_access_token(subject=current_user.id)
    return TokenResponse(access_token=token)


@router.get("/search", response_model=list[PublicUserOut])
def search_users(
    q: str = Query(..., min_length=2, description="User ID to search for (exact or partial)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Search users ONLY by public User ID. Mobile number is never queryable
    or returned - PublicUserOut has no mobile_number field.
    """
    results = (
        db.query(User)
        .filter(User.user_id.ilike(f"%{q.lower()}%"))
        .filter(User.id != current_user.id)
        .filter(User.status == UserStatus.active)
        .limit(20)
        .all()
    )
    return [serialize_public_user(u) for u in results]


@router.get("/{user_id}", response_model=PublicUserOut)
def get_public_profile(user_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    user = db.query(User).filter(User.user_id == user_id.lower(), User.status == UserStatus.active).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return serialize_public_user(user)


@router.post("/{user_id}/block")
def block_user(user_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    target = db.query(User).filter(User.user_id == user_id.lower()).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if target.id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot block yourself")

    exists = db.query(BlockedUser).filter(
        BlockedUser.blocker_id == current_user.id, BlockedUser.blocked_id == target.id
    ).first()
    if not exists:
        db.add(BlockedUser(blocker_id=current_user.id, blocked_id=target.id))
        db.commit()
    return {"message": f"{user_id} has been blocked"}


@router.delete("/{user_id}/block")
def unblock_user(user_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    target = db.query(User).filter(User.user_id == user_id.lower()).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    db.query(BlockedUser).filter(
        BlockedUser.blocker_id == current_user.id, BlockedUser.blocked_id == target.id
    ).delete()
    db.commit()
    return {"message": f"{user_id} has been unblocked"}


@router.post("/me/deactivate")
def deactivate_account(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    current_user.status = UserStatus.deactivated
    db.commit()
    return {"message": "Account deactivated"}
