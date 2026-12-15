"""
Social features API routes - following, followers, feeds
"""
from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List, Optional
from pydantic import BaseModel, ConfigDict
from datetime import datetime

from api.database import get_db
# require_auth answers 401 when signed out; get_current_user returns None there, which made every route a 500 (#3569).
from api.auth import require_auth
from api.models import (
    User, SocialFollow
)

router = APIRouter(prefix="/social", tags=["social"])


def _follower_count(db: Session, target_type: str, target_id: int) -> int:
    """Count followers of an integer-keyed entity (user)."""
    return db.query(SocialFollow.id).filter(
        SocialFollow.target_type == target_type,
        SocialFollow.target_id == target_id,
    ).count()


def _get_follow(db: Session, follower_id: int, target_type: str, target_id: int):
    """Return the existing follow row for an integer-keyed (follower, target)."""
    return db.query(SocialFollow).filter(
        SocialFollow.follower_id == follower_id,
        SocialFollow.target_type == target_type,
        SocialFollow.target_id == target_id,
    ).first()


def _follower_count_uid(db: Session, target_type: str, target_uid: str) -> int:
    """Count followers of a text-keyed entity (organization -> master_org_id,
    tag -> tag_id)."""
    return db.query(SocialFollow.id).filter(
        SocialFollow.target_type == target_type,
        SocialFollow.target_uid == target_uid,
    ).count()


def _get_follow_uid(db: Session, follower_id: int, target_type: str, target_uid: str):
    """Return the existing follow row for a text-keyed (follower, target)."""
    return db.query(SocialFollow).filter(
        SocialFollow.follower_id == follower_id,
        SocialFollow.target_type == target_type,
        SocialFollow.target_uid == target_uid,
    ).first()


def _mdm_org(db: Session, master_org_id: str):
    """Look up a golden org in the mdm_organization mart (not an ORM table)."""
    return db.execute(
        text("""
            SELECT master_org_id, org_name, org_type, city_norm, state_code
            FROM mdm_organization
            WHERE master_org_id = :mid
        """),
        {"mid": master_org_id},
    ).mappings().first()


def _tag(db: Session, tag_id: str):
    """Look up a node in the tag taxonomy mart (not an ORM table)."""
    return db.execute(
        text("""
            SELECT tag_id, label, description, category, breadcrumb, icon
            FROM tag
            WHERE tag_id = :tid
        """),
        {"tid": tag_id},
    ).mappings().first()


# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class FollowResponse(BaseModel):
    """Response after follow/unfollow action"""
    success: bool
    following: bool
    follower_count: int
    message: str


class FollowerStats(BaseModel):
    """Follower/following statistics"""
    followers: int
    following: int
    following_users: int
    following_organizations: int
    following_tags: int


class UserSummary(BaseModel):
    """Brief user info for lists"""
    user_id: int
    username: Optional[str]
    full_name: Optional[str]
    avatar_url: Optional[str]
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class OrganizationSummary(BaseModel):
    """Brief organization info for lists (served from mdm_organization).

    Identity is the text master_org_id. Fields not carried by the golden record
    (logo_url, description, is_verified) degrade to None/False; follower_count is
    derived from social_follows.
    """
    master_org_id: str
    name: Optional[str]
    org_type: Optional[str]
    city: Optional[str]
    state: Optional[str]
    follower_count: int
    logo_url: Optional[str] = None
    description: Optional[str] = None
    is_verified: bool = False


class TagSummary(BaseModel):
    """Brief tag info for follow lists. Backed by the tag taxonomy mart."""
    tag_id: str
    label: Optional[str]
    description: Optional[str]
    category: Optional[str]
    breadcrumb: Optional[str]
    icon: Optional[str]
    follower_count: int


# ============================================================================
# FOLLOW/UNFOLLOW HELPERS & ACTIONS
# ============================================================================

def _clean_uid(value: str, label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail=f"{label} must not be blank")
    return cleaned


_UNIQUE_VIOLATION = "23505"


def _is_unique_violation(exc: IntegrityError) -> bool:
    """True only for a duplicate-key error, i.e. a concurrent insert won the race.

    A CHECK (23514) or foreign-key (23503) violation also raises IntegrityError, but
    means the row was rejected, so it must not be reported as "already following".
    """
    orig = getattr(exc, "orig", None)
    code = getattr(orig, "pgcode", None) or getattr(orig, "sqlstate", None)
    if code:
        return code == _UNIQUE_VIOLATION
    msg = str(orig or exc)
    return (
        "duplicate key value violates unique constraint" in msg
        or "UNIQUE constraint failed" in msg  # SQLite (legacy user DB)
    )


def _commit_follow_idempotent(db: Session, follow: SocialFollow) -> bool:
    """Persist ``follow``; return False only if a concurrent insert won the race."""
    try:
        db.add(follow)
        db.commit()
        return True
    except IntegrityError as exc:
        db.rollback()
        if _is_unique_violation(exc):
            return False
        # The class name only: the error text quotes the bound parameters (the user id and target).
        logger.error("Follow rejected by a database constraint: {}", type(exc).__name__)
        raise HTTPException(status_code=500, detail="Failed to follow target") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Database error while creating follow: {}", type(exc).__name__)
        raise HTTPException(status_code=500, detail="Failed to follow target") from exc


def _commit_unfollow(db: Session, follow: SocialFollow) -> None:
    """Delete ``follow`` with rollback on database error."""
    try:
        db.delete(follow)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Database error while removing follow: {}", type(exc).__name__)
        raise HTTPException(status_code=500, detail="Failed to unfollow target") from exc


@router.post("/follow/user/{user_id}")
async def follow_user(
    user_id: int,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> FollowResponse:
    """Follow another user"""
    if current_user.user_id == user_id:
        raise HTTPException(status_code=400, detail="Cannot follow yourself")

    target_user = db.query(User).filter(User.user_id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    existing = _get_follow(db, current_user.user_id, "user", user_id)
    if existing:
        return FollowResponse(
            success=True,
            following=True,
            follower_count=_follower_count(db, "user", user_id),
            message="Already following this user",
        )

    created = _commit_follow_idempotent(
        db,
        SocialFollow(follower_id=current_user.user_id, target_type="user", target_id=user_id),
    )
    return FollowResponse(
        success=True,
        following=True,
        follower_count=_follower_count(db, "user", user_id),
        message="Successfully followed user" if created else "Already following this user",
    )


@router.delete("/follow/user/{user_id}")
async def unfollow_user(
    user_id: int,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> FollowResponse:
    """Unfollow a user"""
    follow = _get_follow(db, current_user.user_id, "user", user_id)
    if not follow:
        return FollowResponse(
            success=True,
            following=False,
            follower_count=_follower_count(db, "user", user_id),
            message="Not following this user",
        )

    _commit_unfollow(db, follow)
    return FollowResponse(
        success=True,
        following=False,
        follower_count=_follower_count(db, "user", user_id),
        message="Successfully unfollowed user",
    )


@router.post("/follow/organization/{org_id}")
async def follow_organization(
    org_id: str,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> FollowResponse:
    """Follow an organization (keyed by mdm_organization.master_org_id)."""
    clean_org_id = _clean_uid(org_id, "org_id")
    org = _mdm_org(db, clean_org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    existing = _get_follow_uid(db, current_user.user_id, "organization", clean_org_id)
    if existing:
        return FollowResponse(
            success=True,
            following=True,
            follower_count=_follower_count_uid(db, "organization", clean_org_id),
            message="Already following this organization",
        )

    created = _commit_follow_idempotent(
        db,
        SocialFollow(
            follower_id=current_user.user_id,
            target_type="organization",
            target_uid=clean_org_id,
        ),
    )
    return FollowResponse(
        success=True,
        following=True,
        follower_count=_follower_count_uid(db, "organization", clean_org_id),
        message=(
            "Successfully followed organization"
            if created
            else "Already following this organization"
        ),
    )


@router.delete("/follow/organization/{org_id}")
async def unfollow_organization(
    org_id: str,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> FollowResponse:
    """Unfollow an organization (keyed by mdm_organization.master_org_id)."""
    clean_org_id = _clean_uid(org_id, "org_id")
    org = _mdm_org(db, clean_org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    follow = _get_follow_uid(db, current_user.user_id, "organization", clean_org_id)
    if not follow:
        return FollowResponse(
            success=True,
            following=False,
            follower_count=_follower_count_uid(db, "organization", clean_org_id),
            message="Not following this organization",
        )

    _commit_unfollow(db, follow)
    return FollowResponse(
        success=True,
        following=False,
        follower_count=_follower_count_uid(db, "organization", clean_org_id),
        message="Successfully unfollowed organization",
    )


@router.post("/follow/tag/{tag_id:path}")
async def follow_tag(
    tag_id: str,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> FollowResponse:
    """Follow a tag/cause/topic (keyed by tag.tag_id, e.g. 'ntee|E20')."""
    clean_tag_id = _clean_uid(tag_id, "tag_id")
    tag = _tag(db, clean_tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")

    existing = _get_follow_uid(db, current_user.user_id, "tag", clean_tag_id)
    if existing:
        return FollowResponse(
            success=True,
            following=True,
            follower_count=_follower_count_uid(db, "tag", clean_tag_id),
            message="Already following this tag",
        )

    created = _commit_follow_idempotent(
        db,
        SocialFollow(
            follower_id=current_user.user_id,
            target_type="tag",
            target_uid=clean_tag_id,
        ),
    )
    return FollowResponse(
        success=True,
        following=True,
        follower_count=_follower_count_uid(db, "tag", clean_tag_id),
        message="Successfully followed tag" if created else "Already following this tag",
    )


@router.delete("/follow/tag/{tag_id:path}")
async def unfollow_tag(
    tag_id: str,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> FollowResponse:
    """Unfollow a tag/cause/topic (keyed by tag.tag_id)."""
    clean_tag_id = _clean_uid(tag_id, "tag_id")
    tag = _tag(db, clean_tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")

    follow = _get_follow_uid(db, current_user.user_id, "tag", clean_tag_id)
    if not follow:
        return FollowResponse(
            success=True,
            following=False,
            follower_count=_follower_count_uid(db, "tag", clean_tag_id),
            message="Not following this tag",
        )

    _commit_unfollow(db, follow)
    return FollowResponse(
        success=True,
        following=False,
        follower_count=_follower_count_uid(db, "tag", clean_tag_id),
        message="Successfully unfollowed tag",
    )


# ============================================================================
# CHECK FOLLOW STATUS
# ============================================================================

@router.get("/following/status")
async def check_following_status(
    user_id: Optional[int] = None,
    org_id: Optional[str] = None,
    tag_id: Optional[str] = None,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> dict:
    """Check if current user is following various entities"""

    result = {}

    if user_id:
        result['user'] = _get_follow(db, current_user.user_id, "user", user_id) is not None

    if org_id:
        # Organizations are keyed by mdm_organization.master_org_id (text).
        result['organization'] = _get_follow_uid(db, current_user.user_id, "organization", org_id) is not None

    if tag_id:
        # Tags are keyed by tag.tag_id (text).
        result['tag'] = _get_follow_uid(db, current_user.user_id, "tag", tag_id) is not None

    return result


# ============================================================================
# FOLLOWER/FOLLOWING LISTS
# ============================================================================

@router.get("/stats")
async def get_follower_stats(
    user_id: Optional[int] = None,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> FollowerStats:
    """Get follower/following statistics for a user"""
    
    target_id = user_id if user_id else current_user.user_id
    
    # Count followers (people following this user)
    followers = _follower_count(db, "user", target_id)

    # Count following (entities this person follows), grouped by target_type
    def _following(target_type: str) -> int:
        return db.query(SocialFollow.id).filter(
            SocialFollow.follower_id == target_id,
            SocialFollow.target_type == target_type,
        ).count()

    following_users = _following("user")
    following_orgs = _following("organization")
    following_tags = _following("tag")

    total_following = following_users + following_orgs + following_tags

    return FollowerStats(
        followers=followers,
        following=total_following,
        following_users=following_users,
        following_organizations=following_orgs,
        following_tags=following_tags
    )


@router.get("/following/organizations")
async def get_following_organizations(
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> List[OrganizationSummary]:
    """Get list of organizations the current user is following.

    Orgs live in the mdm_organization mart (not the ORM); join via the follow's
    text target_uid. follower_count is derived per org from social_follows.
    """
    rows = db.execute(
        text("""
            SELECT
                m.master_org_id,
                m.org_name,
                m.org_type,
                m.city_norm,
                m.state_code,
                (
                    SELECT count(*) FROM social_follows f2
                    WHERE f2.target_type = 'organization'
                      AND f2.target_uid = m.master_org_id
                ) AS follower_count
            FROM social_follows f
            JOIN mdm_organization m ON m.master_org_id = f.target_uid
            WHERE f.follower_id = :uid AND f.target_type = 'organization'
            ORDER BY m.org_name
        """),
        {"uid": current_user.user_id},
    ).mappings().all()

    return [
        OrganizationSummary(
            master_org_id=r["master_org_id"],
            name=r["org_name"],
            org_type=r["org_type"],
            city=r["city_norm"],
            state=r["state_code"],
            follower_count=r["follower_count"],
        )
        for r in rows
    ]


@router.get("/following/tags")
async def get_following_tags(
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db)
) -> List[TagSummary]:
    """Get list of tags/causes the current user is following.

    Tags live in the tag taxonomy mart (not the ORM); join via the follow's text
    target_uid. follower_count is derived per tag from social_follows.
    """
    rows = db.execute(
        text("""
            SELECT
                t.tag_id,
                t.label,
                t.description,
                t.category,
                t.breadcrumb,
                t.icon,
                (
                    SELECT count(*) FROM social_follows f2
                    WHERE f2.target_type = 'tag'
                      AND f2.target_uid = t.tag_id
                ) AS follower_count
            FROM social_follows f
            JOIN tag t ON t.tag_id = f.target_uid
            WHERE f.follower_id = :uid AND f.target_type = 'tag'
            ORDER BY t.label
        """),
        {"uid": current_user.user_id},
    ).mappings().all()

    return [
        TagSummary(
            tag_id=r["tag_id"],
            label=r["label"],
            description=r["description"],
            category=r["category"],
            breadcrumb=r["breadcrumb"],
            icon=r["icon"],
            follower_count=r["follower_count"],
        )
        for r in rows
    ]
