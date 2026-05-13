
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from database import get_db
from models import User, FriendRequest, FriendStatus, Notification, NotifKind
from auth import get_current_user, serialize_user, get_friend_status

router = APIRouter(prefix="/friends", tags=["Friends"])


# --- Notification helper ||||||||||||||-

def create_notif(db: Session, recipient_id: int, actor_id: int,
                 kind: NotifKind, entity_id: int = None):
    if recipient_id == actor_id:
        return
    db.add(Notification(
        recipient_id = recipient_id,
        actor_id     = actor_id,
        kind         = kind,
        entity_id    = entity_id,
    ))
    db.commit()


# --- Send friend request ||||||||||||||-

@router.post("/request/{username}", status_code=201)
def send_request(
    username:         str,
    background_tasks: BackgroundTasks,
    current_user:     User    = Depends(get_current_user),
    db:               Session = Depends(get_db)
):
    target = db.query(User).filter(User.username == username).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if target.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot friend yourself")

    # Check if any request already exists in either direction
    existing = db.query(FriendRequest).filter(
        or_(
            and_(FriendRequest.sender_id   == current_user.id,
                 FriendRequest.receiver_id == target.id),
            and_(FriendRequest.sender_id   == target.id,
                 FriendRequest.receiver_id == current_user.id)
        )
    ).first()

    if existing:
        if existing.status == FriendStatus.accepted:
            raise HTTPException(status_code=400, detail="Already friends")
        if existing.status == FriendStatus.pending:
            raise HTTPException(status_code=400, detail="Request already pending")
        # Was rejected — allow re-request by updating
        if existing.status == FriendStatus.rejected:
            existing.status    = FriendStatus.pending
            existing.sender_id = current_user.id
            existing.receiver_id = target.id
            db.commit()
            background_tasks.add_task(
                create_notif, db, target.id, current_user.id,
                NotifKind.friend_request, existing.id
            )
            return {"message": f"Friend request sent to @{username}"}

    req = FriendRequest(
        sender_id   = current_user.id,
        receiver_id = target.id,
        status      = FriendStatus.pending
    )
    db.add(req)
    db.commit()
    db.refresh(req)

    background_tasks.add_task(
        create_notif, db, target.id, current_user.id,
        NotifKind.friend_request, req.id
    )

    return {"message": f"Friend request sent to @{username}"}


# --- Accept friend request ----====-

@router.post("/accept/{request_id}")
def accept_request(
    request_id:       int,
    background_tasks: BackgroundTasks,
    current_user:     User    = Depends(get_current_user),
    db:               Session = Depends(get_db)
):
    req = db.query(FriendRequest).filter(
        FriendRequest.id          == request_id,
        FriendRequest.receiver_id == current_user.id,
        FriendRequest.status      == FriendStatus.pending
    ).first()

    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    req.status = FriendStatus.accepted
    db.commit()

    background_tasks.add_task(
        create_notif, db, req.sender_id, current_user.id,
        NotifKind.friend_accepted, req.id
    )

    return {"message": "Friend request accepted"}


# --- Reject friend request ----====-

@router.post("/reject/{request_id}")
def reject_request(
    request_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    req = db.query(FriendRequest).filter(
        FriendRequest.id          == request_id,
        FriendRequest.receiver_id == current_user.id,
        FriendRequest.status      == FriendStatus.pending
    ).first()

    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    req.status = FriendStatus.rejected
    db.commit()
    return {"message": "Friend request rejected"}


# --- Cancel friend request ----====-

@router.delete("/request/{username}", status_code=204)
def cancel_request(
    username:     str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    target = db.query(User).filter(User.username == username).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    req = db.query(FriendRequest).filter(
        FriendRequest.sender_id   == current_user.id,
        FriendRequest.receiver_id == target.id,
        FriendRequest.status      == FriendStatus.pending
    ).first()

    if not req:
        raise HTTPException(status_code=404, detail="No pending request found")

    db.delete(req)
    db.commit()


# --- Unfriend ||||||||||||||------------

@router.delete("/unfriend/{username}", status_code=204)
def unfriend(
    username:     str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    target = db.query(User).filter(User.username == username).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    req = db.query(FriendRequest).filter(
        FriendRequest.status == FriendStatus.accepted,
        or_(
            and_(FriendRequest.sender_id   == current_user.id,
                 FriendRequest.receiver_id == target.id),
            and_(FriendRequest.sender_id   == target.id,
                 FriendRequest.receiver_id == current_user.id)
        )
    ).first()

    if not req:
        raise HTTPException(status_code=404, detail="Not friends")

    db.delete(req)
    db.commit()


# --- My friends list ||||||||||||||-----

@router.get("/")
def get_friends(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    accepted = db.query(FriendRequest).filter(
        FriendRequest.status == FriendStatus.accepted,
        or_(
            FriendRequest.sender_id   == current_user.id,
            FriendRequest.receiver_id == current_user.id
        )
    ).all()

    friends = []
    for req in accepted:
        friend = req.receiver if req.sender_id == current_user.id else req.sender
        friends.append(serialize_user(friend, db, current_user.id))

    return friends


# --- Pending requests received -------------------

@router.get("/requests/received")
def received_requests(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    reqs = db.query(FriendRequest).filter(
        FriendRequest.receiver_id == current_user.id,
        FriendRequest.status      == FriendStatus.pending
    ).order_by(FriendRequest.created_at.desc()).all()

    return [
        {
            "request_id": r.id,
            "sender":     serialize_user(r.sender, db, current_user.id),
            "created_at": r.created_at.isoformat(),
        }
        for r in reqs
    ]


# --- Pending requests sent ----====-

@router.get("/requests/sent")
def sent_requests(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    reqs = db.query(FriendRequest).filter(
        FriendRequest.sender_id == current_user.id,
        FriendRequest.status    == FriendStatus.pending
    ).order_by(FriendRequest.created_at.desc()).all()

    return [
        {
            "request_id": r.id,
            "receiver":   serialize_user(r.receiver, db, current_user.id),
            "created_at": r.created_at.isoformat(),
        }
        for r in reqs
    ]


# --- People you may know ||||||||||||||-
# Returns users who are NOT already friends, NOT pending, NOT yourself.

@router.get("/suggestions")
def friend_suggestions(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    # Get all user IDs already in a request with current user
    existing_ids = set()
    reqs = db.query(FriendRequest).filter(
        or_(
            FriendRequest.sender_id   == current_user.id,
            FriendRequest.receiver_id == current_user.id
        )
    ).all()
    for r in reqs:
        existing_ids.add(r.sender_id)
        existing_ids.add(r.receiver_id)
    existing_ids.add(current_user.id)

    suggestions = (
        db.query(User)
        .filter(User.id.not_in(existing_ids))
        .order_by(User.created_at.desc())
        .limit(6)
        .all()
    )
    return [serialize_user(u, db, current_user.id) for u in suggestions]