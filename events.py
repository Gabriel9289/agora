from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from database import get_db
from models import User, Event, EventRSVP, RSVPStatus, NotifKind
from auth import get_current_user, serialize_user
from notifications import create_notif

router = APIRouter(prefix="/events", tags=["Events"])


# --- Schemas ||||||||||||||-------------

class EventCreate(BaseModel):
    title:       str
    description: Optional[str]      = None
    location:    Optional[str]      = None
    starts_at:   str                 # ISO string — "2025-06-15T18:00:00"
    ends_at:     Optional[str]      = None

class EventUpdate(BaseModel):
    title:       Optional[str] = None
    description: Optional[str] = None
    location:    Optional[str] = None
    starts_at:   Optional[str] = None
    ends_at:     Optional[str] = None

class RSVPCreate(BaseModel):
    status: str   # "going" | "maybe" | "notgoing"


# --- Serializer ||||||||||||||----------

def serialize_event(event: Event, db: Session, current_user_id: int) -> dict:
    going    = sum(1 for r in event.rsvps if r.status == RSVPStatus.going)
    maybe    = sum(1 for r in event.rsvps if r.status == RSVPStatus.maybe)
    notgoing = sum(1 for r in event.rsvps if r.status == RSVPStatus.notgoing)

    my_rsvp = next(
        (r.status for r in event.rsvps if r.user_id == current_user_id),
        None
    )

    return {
        "id":          event.id,
        "title":       event.title,
        "description": event.description,
        "location":    event.location,
        "cover_url":   event.cover_url,
        "starts_at":   event.starts_at.isoformat(),
        "ends_at":     event.ends_at.isoformat() if event.ends_at else None,
        "created_at":  event.created_at.isoformat(),
        "going":       going,
        "maybe":       maybe,
        "notgoing":    notgoing,
        "my_rsvp":     my_rsvp,
        "creator":     serialize_user(event.creator, db, current_user_id),
    }


# --- Create event ||||||||||||||--------

@router.post("/", status_code=201)
def create_event(
    data:         EventCreate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    if not data.title.strip():
        raise HTTPException(status_code=400, detail="Title required")

    try:
        starts_at = datetime.fromisoformat(data.starts_at)
        ends_at   = datetime.fromisoformat(data.ends_at) if data.ends_at else None
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use ISO: 2025-06-15T18:00:00")

    event = Event(
        creator_id  = current_user.id,
        title       = data.title.strip(),
        description = data.description,
        location    = data.location,
        starts_at   = starts_at,
        ends_at     = ends_at,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return serialize_event(event, db, current_user.id)


# --- Get all events ||||||||||||||------

@router.get("/")
def get_events(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    events = (
        db.query(Event)
        .order_by(Event.starts_at.asc())
        .limit(30)
        .all()
    )
    return [serialize_event(e, db, current_user.id) for e in events]


# --- My events (RSVP'd or created) --------------

@router.get("/mine")
def my_events(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    # Events I created
    created = db.query(Event).filter(
        Event.creator_id == current_user.id
    ).all()

    # Events I RSVP'd to
    rsvps = db.query(EventRSVP).filter(
        EventRSVP.user_id == current_user.id
    ).all()
    rsvpd = [r.event for r in rsvps]

    # Combine, deduplicate
    all_events = list({e.id: e for e in created + rsvpd}.values())
    all_events.sort(key=lambda e: e.starts_at)

    return [serialize_event(e, db, current_user.id) for e in all_events]


# --- Get single event ||||||||||||||----

@router.get("/{event_id}")
def get_event(
    event_id:     int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return {
        **serialize_event(event, db, current_user.id),
        "attendees": [
            {
                **serialize_user(r.user, db, current_user.id),
                "rsvp_status": r.status,
            }
            for r in event.rsvps
            if r.status == RSVPStatus.going
        ]
    }


# --- Update event ||||||||||||||--------

@router.patch("/{event_id}")
def update_event(
    event_id:     int,
    data:         EventUpdate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    if event.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only creator can edit")

    if data.title       is not None: event.title       = data.title.strip()
    if data.description is not None: event.description = data.description
    if data.location    is not None: event.location    = data.location
    if data.starts_at   is not None:
        event.starts_at = datetime.fromisoformat(data.starts_at)
    if data.ends_at     is not None:
        event.ends_at   = datetime.fromisoformat(data.ends_at)

    db.commit()
    db.refresh(event)
    return serialize_event(event, db, current_user.id)


# --- Delete event ||||||||||||||--------

@router.delete("/{event_id}", status_code=204)
def delete_event(
    event_id:     int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    if event.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only creator can delete")
    db.delete(event)
    db.commit()


# --- RSVP ||||||||||||||----------------

@router.post("/{event_id}/rsvp")
def rsvp(
    event_id:     int,
    data:         RSVPCreate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    if data.status not in ["going", "maybe", "notgoing"]:
        raise HTTPException(status_code=400, detail="Status must be going, maybe or notgoing")

    existing = db.query(EventRSVP).filter(
        EventRSVP.event_id == event_id,
        EventRSVP.user_id  == current_user.id
    ).first()

    if existing:
        existing.status = data.status
    else:
        db.add(EventRSVP(
            event_id  = event_id,
            user_id   = current_user.id,
            status    = data.status
        ))

    db.commit()

    going = db.query(EventRSVP).filter(
        EventRSVP.event_id == event_id,
        EventRSVP.status   == RSVPStatus.going
    ).count()

    return {"my_rsvp": data.status, "going": going}


# --- Cancel RSVP ||||||||||||||--------

@router.delete("/{event_id}/rsvp", status_code=204)
def cancel_rsvp(
    event_id:     int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    rsvp = db.query(EventRSVP).filter(
        EventRSVP.event_id == event_id,
        EventRSVP.user_id  == current_user.id
    ).first()
    if not rsvp:
        raise HTTPException(status_code=404, detail="No RSVP found")
    db.delete(rsvp)
    db.commit()