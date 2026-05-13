from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from database import get_db
from models import User, Listing, NotifKind
from auth import get_current_user, serialize_user
from notifications import create_notif

router = APIRouter(prefix="/marketplace", tags=["Marketplace"])

CATEGORIES = [
    "Electronics", "Vehicles", "Clothing", "Furniture",
    "Books", "Sports", "Garden", "Toys", "Other"
]


# --- Schemas ||||||||||||||-------------

class ListingCreate(BaseModel):
    title:       str
    description: Optional[str] = None
    price:       int            # in cents
    category:    Optional[str] = "Other"
    image_url:   Optional[str] = None
    location:    Optional[str] = None

class ListingUpdate(BaseModel):
    title:       Optional[str] = None
    description: Optional[str] = None
    price:       Optional[int] = None
    category:    Optional[str] = None
    image_url:   Optional[str] = None
    location:    Optional[str] = None
    is_sold:     Optional[bool] = None


# --- Serializer ||||||||||||||----------

def serialize_listing(listing: Listing, current_user_id: int) -> dict:
    return {
        "id":          listing.id,
        "title":       listing.title,
        "description": listing.description,
        "price":       listing.price,
        "price_str":   f"R{listing.price / 100:.2f}",
        "category":    listing.category,
        "image_url":   listing.image_url,
        "location":    listing.location,
        "is_sold":     listing.is_sold,
        "created_at":  listing.created_at.isoformat(),
        "is_mine":     listing.seller_id == current_user_id,
        "seller": {
            "id":           listing.seller.id,
            "username":     listing.seller.username,
            "display_name": listing.seller.display_name,
            "avatar_url":   listing.seller.avatar_url,
        }
    }


# --- Create listing ||||||||||||||------

@router.post("/", status_code=201)
def create_listing(
    data:         ListingCreate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    if not data.title.strip():
        raise HTTPException(status_code=400, detail="Title required")
    if data.price < 0:
        raise HTTPException(status_code=400, detail="Price cannot be negative")

    image_url = data.image_url
    if image_url in ["string", "", None]:
        image_url = None

    listing = Listing(
        seller_id   = current_user.id,
        title       = data.title.strip(),
        description = data.description,
        price       = data.price,
        category    = data.category or "Other",
        image_url   = image_url,
        location    = data.location,
    )
    db.add(listing)
    db.commit()
    db.refresh(listing)
    return serialize_listing(listing, current_user.id)


# --- Browse listings ||||||||||||||-----

@router.get("/")
def browse(
    category:     Optional[str] = None,
    search:       Optional[str] = None,
    min_price:    Optional[int] = None,
    max_price:    Optional[int] = None,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    query = db.query(Listing).filter(Listing.is_sold == False)

    if category:
        query = query.filter(Listing.category == category)
    if search:
        query = query.filter(Listing.title.ilike(f"%{search}%"))
    if min_price is not None:
        query = query.filter(Listing.price >= min_price)
    if max_price is not None:
        query = query.filter(Listing.price <= max_price)

    listings = query.order_by(Listing.created_at.desc()).limit(30).all()
    return [serialize_listing(l, current_user.id) for l in listings]


# --- My listings ||||||||||||||---------

@router.get("/mine")
def my_listings(
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    listings = (
        db.query(Listing)
        .filter(Listing.seller_id == current_user.id)
        .order_by(Listing.created_at.desc())
        .all()
    )
    return [serialize_listing(l, current_user.id) for l in listings]


# --- Get single listing ||||||||||||||--

@router.get("/{listing_id}")
def get_listing(
    listing_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    listing = db.query(Listing).filter(Listing.id == listing_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    return serialize_listing(listing, current_user.id)


# --- Update listing ||||||||||||||------

@router.patch("/{listing_id}")
def update_listing(
    listing_id:   int,
    data:         ListingUpdate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    listing = db.query(Listing).filter(Listing.id == listing_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.seller_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your listing")

    if data.title       is not None: listing.title       = data.title.strip()
    if data.description is not None: listing.description = data.description
    if data.price       is not None: listing.price       = data.price
    if data.category    is not None: listing.category    = data.category
    if data.image_url   is not None: listing.image_url   = data.image_url
    if data.location    is not None: listing.location    = data.location
    if data.is_sold     is not None: listing.is_sold     = data.is_sold

    db.commit()
    db.refresh(listing)
    return serialize_listing(listing, current_user.id)


# --- Delete listing ||||||||||||||------

@router.delete("/{listing_id}", status_code=204)
def delete_listing(
    listing_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    listing = db.query(Listing).filter(Listing.id == listing_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.seller_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your listing")
    db.delete(listing)
    db.commit()


# --- Message seller ||||||||||||||------

@router.post("/{listing_id}/contact")
def contact_seller(
    listing_id:       int,
    background_tasks: BackgroundTasks,
    current_user:     User    = Depends(get_current_user),
    db:               Session = Depends(get_db)
):
    listing = db.query(Listing).filter(Listing.id == listing_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.seller_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot contact yourself")

    background_tasks.add_task(
        create_notif, db, listing.seller_id,
        current_user.id, NotifKind.marketplace_msg, listing_id
    )
    return {
        "message":          "Seller notified",
        "seller_username":  listing.seller.username,
    }


# --- Categories list ||||||||||||||-----

@router.get("/meta/categories")
def get_categories():
    return {"categories": CATEGORIES}