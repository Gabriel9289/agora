from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from database import get_db
from models import User, Group, GroupMember, Post, NotifKind
from auth import get_current_user, serialize_user
from notifications import create_notif
from posts import serialize_post

router = APIRouter(prefix="/groups", tags=["Groups"])


# --- Schemas ||||||||||||||-------------

class GroupCreate(BaseModel):
    name:        str
    description: Optional[str] = None
    privacy:     Optional[str] = "public"

class GroupUpdate(BaseModel):
    name:        Optional[str] = None
    description: Optional[str] = None
    privacy:     Optional[str] = None


# --- Serializer ||||||||||||||----------

def serialize_group(group: Group, current_user_id: int) -> dict:
    is_member = any(m.user_id == current_user_id for m in group.members)
    is_admin  = any(
        m.user_id == current_user_id and m.is_admin
        for m in group.members
    )
    return {
        "id":           group.id,
        "name":         group.name,
        "description":  group.description,
        "cover_url":    group.cover_url,
        "privacy":      group.privacy,
        "member_count": len(group.members),
        "is_member":    is_member,
        "is_admin":     is_admin,
        "created_at":   group.created_at.isoformat(),
    }


# --- Create group ||||||||||||||--------

@router.post("/", status_code=201)
def create_group(
    data:         GroupCreate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    if not data.name.strip():
        raise HTTPException(status_code=400, detail="Group name required")

    group = Group(
        name        = data.name.strip(),
        description = data.description,
        privacy     = data.privacy or "public",
        created_by  = current_user.id,
    )
    db.add(group)
    db.commit()
    db.refresh(group)

    # Creator is admin automatically
    db.add(GroupMember(
        group_id = group.id,
        user_id  = current_user.id,
        is_admin = True
    ))
    db.commit()
    db.refresh(group)

    return serialize_group(group, current_user.id)


# --- Get all groups (explore) --------------------

@router.get("/explore")
def explore_groups(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    groups = (
        db.query(Group)
        .filter(Group.privacy == "public")
        .order_by(Group.created_at.desc())
        .limit(20)
        .all()
    )
    return [serialize_group(g, current_user.id) for g in groups]


# --- My groups ||||||||||||||-----------

@router.get("/mine")
def my_groups(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    memberships = db.query(GroupMember).filter(
        GroupMember.user_id == current_user.id
    ).all()
    return [serialize_group(m.group, current_user.id) for m in memberships]


# --- Get single group ||||||||||||||----

@router.get("/{group_id}")
def get_group(
    group_id:     int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    return {
        **serialize_group(group, current_user.id),
        "members": [
            {
                **serialize_user(m.user, db, current_user.id),
                "is_admin": m.is_admin,
                "joined_at": m.joined_at.isoformat(),
            }
            for m in group.members
        ]
    }


# --- Update group ||||||||||||||--------

@router.patch("/{group_id}")
def update_group(
    group_id:     int,
    data:         GroupUpdate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    is_admin = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id  == current_user.id,
        GroupMember.is_admin == True
    ).first()
    if not is_admin:
        raise HTTPException(status_code=403, detail="Admins only")

    if data.name        is not None: group.name        = data.name.strip()
    if data.description is not None: group.description = data.description
    if data.privacy     is not None: group.privacy     = data.privacy

    db.commit()
    db.refresh(group)
    return serialize_group(group, current_user.id)


# --- Join group ||||||||||||||----------

@router.post("/{group_id}/join")
def join_group(
    group_id:     int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    if group.privacy == "private":
        raise HTTPException(status_code=403, detail="This group is private")

    existing = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id  == current_user.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Already a member")

    db.add(GroupMember(group_id=group_id, user_id=current_user.id))
    db.commit()
    return {"message": f"Joined {group.name}"}


# --- Leave group ||||||||||||||---------

@router.delete("/{group_id}/leave", status_code=204)
def leave_group(
    group_id:     int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    membership = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id  == current_user.id
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Not a member")

    # Creator cannot leave — must delete
    group = db.query(Group).filter(Group.id == group_id).first()
    if group and group.created_by == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="Creator cannot leave. Delete the group instead."
        )

    db.delete(membership)
    db.commit()


# --- Add member (admin only) ---------------------

@router.post("/{group_id}/members/{username}")
def add_member(
    group_id:         int,
    username:         str,
    background_tasks: BackgroundTasks,
    current_user:     User    = Depends(get_current_user),
    db:               Session = Depends(get_db)
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    is_admin = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id  == current_user.id,
        GroupMember.is_admin == True
    ).first()
    if not is_admin:
        raise HTTPException(status_code=403, detail="Admins only")

    target = db.query(User).filter(User.username == username).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    existing = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id  == target.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Already a member")

    db.add(GroupMember(group_id=group_id, user_id=target.id))
    db.commit()

    background_tasks.add_task(
        create_notif, db, target.id, current_user.id,
        NotifKind.group_invite, group_id
    )
    return {"message": f"{username} added to {group.name}"}


# --- Remove member (admin only) ------------------

@router.delete("/{group_id}/members/{username}", status_code=204)
def remove_member(
    group_id:     int,
    username:     str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    is_admin = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id  == current_user.id,
        GroupMember.is_admin == True
    ).first()
    if not is_admin:
        raise HTTPException(status_code=403, detail="Admins only")

    target = db.query(User).filter(User.username == username).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    membership = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id  == target.id
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Not a member")

    db.delete(membership)
    db.commit()


# --- Group posts ||||||||||||||---------

@router.get("/{group_id}/posts")
def get_group_posts(
    group_id:     int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    is_member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id  == current_user.id
    ).first()

    if group.privacy == "private" and not is_member:
        raise HTTPException(status_code=403, detail="Members only")

    posts = (
        db.query(Post)
        .filter(Post.group_id == group_id)
        .order_by(Post.created_at.desc())
        .all()
    )
    return [serialize_post(p, db, current_user.id) for p in posts]


# --- Delete group ||||||||||||||--------

@router.delete("/{group_id}", status_code=204)
def delete_group(
    group_id:     int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    if group.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Only the creator can delete")
    db.delete(group)
    db.commit()