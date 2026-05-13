from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models import User, Notification, NotifKind
from auth import get_current_user

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def create_notif(
    db:           Session,
    recipient_id: int,
    actor_id:     int,
    kind:         NotifKind,
    entity_id:    int = None
):
    if recipient_id == actor_id:
        return
    notif = Notification(
        recipient_id = recipient_id,
        actor_id     = actor_id,
        kind         = kind,
        entity_id    = entity_id,
    )
    db.add(notif)
    db.commit()


def serialize_notif(n: Notification) -> dict:
    kind_labels = {
        "friend_request":  "sent you a friend request",
        "friend_accepted": "accepted your friend request",
        "post_like":       "liked your post",
        "post_comment":    "commented on your post",
        "event_invite":    "invited you to an event",
        "group_invite":    "added you to a group",
        "marketplace_msg": "messaged about your listing",
    }
    return {
        "id":        n.id,
        "kind":      n.kind,
        "label":     kind_labels.get(n.kind, ""),
        "entity_id": n.entity_id,
        "is_read":   n.is_read,
        "created_at":n.created_at.isoformat(),
        "actor": {
            "id":           n.actor.id,
            "username":     n.actor.username,
            "display_name": n.actor.display_name,
            "avatar_url":   n.actor.avatar_url,
        } if n.actor else None,
    }


@router.get("/")
def get_notifications(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    notifs = (
        db.query(Notification)
        .filter(Notification.recipient_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return [serialize_notif(n) for n in notifs]


@router.get("/unread")
def unread_count(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    count = db.query(Notification).filter(
        Notification.recipient_id == current_user.id,
        Notification.is_read      == False
    ).count()
    return {"unread": count}


@router.post("/read")
def mark_all_read(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    db.query(Notification).filter(
        Notification.recipient_id == current_user.id,
        Notification.is_read      == False
    ).update({"is_read": True})
    db.commit()
    return {"message": "All marked as read"}


@router.post("/{notif_id}/read")
def mark_one_read(
    notif_id:     int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    notif = db.query(Notification).filter(
        Notification.id           == notif_id,
        Notification.recipient_id == current_user.id
    ).first()
    if notif:
        notif.is_read = True
        db.commit()
    return {"message": "Marked as read"}