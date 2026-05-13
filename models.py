
from sqlalchemy import (
    Column, Integer, String, Text, Boolean,
    ForeignKey, DateTime, Enum, UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
import enum


# --- Enums ||||||||||||||---------------

class FriendStatus(str, enum.Enum):
    pending  = "pending"
    accepted = "accepted"
    rejected = "rejected"

class PostPrivacy(str, enum.Enum):
    public  = "public"
    friends = "friends"
    private = "private"

class RSVPStatus(str, enum.Enum):
    going    = "going"
    maybe    = "maybe"
    notgoing = "notgoing"

class NotifKind(str, enum.Enum):
    friend_request  = "friend_request"
    friend_accepted = "friend_accepted"
    post_like       = "post_like"
    post_comment    = "post_comment"
    event_invite    = "event_invite"
    group_invite    = "group_invite"
    marketplace_msg = "marketplace_msg"


# --- User ||||||||||||||----------------

class User(Base):
    __tablename__ = "users"

    id              = Column(Integer, primary_key=True, index=True)
    username        = Column(String(50),  unique=True, nullable=False, index=True)
    email           = Column(String(255), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    display_name    = Column(String(100), nullable=True)
    bio             = Column(Text,        nullable=True)
    avatar_url      = Column(String(500), nullable=True)
    cover_url       = Column(String(500), nullable=True)
    location        = Column(String(200), nullable=True)
    work            = Column(String(200), nullable=True)
    is_active       = Column(Boolean, default=True)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())

    posts         = relationship("Post",         back_populates="author",    cascade="all, delete-orphan")
    comments      = relationship("Comment",      back_populates="author",    cascade="all, delete-orphan")
    likes         = relationship("Like",         back_populates="user",      cascade="all, delete-orphan")
    notifications = relationship("Notification", foreign_keys="Notification.recipient_id",
                                 back_populates="recipient", cascade="all, delete-orphan")
    listings      = relationship("Listing",      back_populates="seller",    cascade="all, delete-orphan")
    rsvps         = relationship("EventRSVP",    back_populates="user",      cascade="all, delete-orphan")

    # Friend requests sent and received
    sent_requests = relationship(
        "FriendRequest", foreign_keys="FriendRequest.sender_id",
        back_populates="sender", cascade="all, delete-orphan"
    )
    recv_requests = relationship(
        "FriendRequest", foreign_keys="FriendRequest.receiver_id",
        back_populates="receiver"
    )


# --- FriendRequest ||||||||||||||-------
# Unlike follow (one-way), friendship is mutual.
# sender requests → receiver accepts → both are friends.
# We query friendship by checking for an accepted request
# where either user is sender or receiver.

class FriendRequest(Base):
    __tablename__ = "friend_requests"
    __table_args__ = (
        UniqueConstraint("sender_id", "receiver_id", name="unique_friend_request"),
    )

    id          = Column(Integer, primary_key=True, index=True)
    sender_id   = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    receiver_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status      = Column(Enum(FriendStatus), default=FriendStatus.pending, nullable=False)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    updated_at  = Column(DateTime(timezone=True), onupdate=func.now())

    sender   = relationship("User", foreign_keys=[sender_id],   back_populates="sent_requests")
    receiver = relationship("User", foreign_keys=[receiver_id], back_populates="recv_requests")


# --- Post ||||||||||||||----------------

class Post(Base):
    __tablename__ = "posts"

    id         = Column(Integer, primary_key=True, index=True)
    author_id  = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    body       = Column(Text,    nullable=False)
    image_url  = Column(String(500), nullable=True)
    privacy    = Column(Enum(PostPrivacy), default=PostPrivacy.public)
    group_id   = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    author   = relationship("User",    back_populates="posts")
    comments = relationship("Comment", back_populates="post", cascade="all, delete-orphan")
    likes    = relationship("Like",    back_populates="post", cascade="all, delete-orphan")
    group    = relationship("Group",   back_populates="posts")


# --- Comment ||||||||||||||-------------

class Comment(Base):
    __tablename__ = "comments"

    id         = Column(Integer, primary_key=True, index=True)
    post_id    = Column(Integer, ForeignKey("posts.id",  ondelete="CASCADE"), nullable=False)
    author_id  = Column(Integer, ForeignKey("users.id",  ondelete="CASCADE"), nullable=False)
    body       = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    post   = relationship("Post", back_populates="comments")
    author = relationship("User", back_populates="comments")


# --- Like ||||||||||||||----------------

class Like(Base):
    __tablename__ = "likes"
    __table_args__ = (UniqueConstraint("user_id", "post_id", name="unique_like"),)

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id",  ondelete="CASCADE"), nullable=False)
    post_id    = Column(Integer, ForeignKey("posts.id",  ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="likes")
    post = relationship("Post", back_populates="likes")


# --- Group ||||||||||||||---------------

class Group(Base):
    __tablename__ = "groups"

    id          = Column(Integer, primary_key=True, index=True)
    name        = Column(String(150), nullable=False)
    description = Column(Text,        nullable=True)
    cover_url   = Column(String(500), nullable=True)
    privacy     = Column(String(20),  default="public")
    created_by  = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    members = relationship("GroupMember", back_populates="group", cascade="all, delete-orphan")
    posts   = relationship("Post",        back_populates="group")


# --- GroupMember ||||||||||||||---------

class GroupMember(Base):
    __tablename__ = "group_members"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="unique_group_member"),)

    id        = Column(Integer, primary_key=True, index=True)
    group_id  = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False)
    user_id   = Column(Integer, ForeignKey("users.id",  ondelete="CASCADE"), nullable=False)
    is_admin  = Column(Boolean, default=False)
    joined_at = Column(DateTime(timezone=True), server_default=func.now())

    group = relationship("Group", back_populates="members")
    user  = relationship("User")


# --- Event ||||||||||||||---------------

class Event(Base):
    __tablename__ = "events"

    id          = Column(Integer, primary_key=True, index=True)
    creator_id  = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title       = Column(String(200), nullable=False)
    description = Column(Text,        nullable=True)
    location    = Column(String(300), nullable=True)
    cover_url   = Column(String(500), nullable=True)
    starts_at   = Column(DateTime(timezone=True), nullable=False)
    ends_at     = Column(DateTime(timezone=True), nullable=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    creator = relationship("User")
    rsvps   = relationship("EventRSVP", back_populates="event", cascade="all, delete-orphan")


# --- EventRSVP ||||||||||||||-----------

class EventRSVP(Base):
    __tablename__ = "event_rsvps"
    __table_args__ = (UniqueConstraint("event_id", "user_id", name="unique_rsvp"),)

    id         = Column(Integer, primary_key=True, index=True)
    event_id   = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    user_id    = Column(Integer, ForeignKey("users.id",  ondelete="CASCADE"), nullable=False)
    status     = Column(Enum(RSVPStatus), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    event = relationship("Event", back_populates="rsvps")
    user  = relationship("User",  back_populates="rsvps")


# --- Listing (Marketplace) ----====-

class Listing(Base):
    __tablename__ = "listings"

    id          = Column(Integer, primary_key=True, index=True)
    seller_id   = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title       = Column(String(200), nullable=False)
    description = Column(Text,        nullable=True)
    price       = Column(Integer,     nullable=False)   # in cents — avoids float issues
    category    = Column(String(100), nullable=True)
    image_url   = Column(String(500), nullable=True)
    location    = Column(String(200), nullable=True)
    is_sold     = Column(Boolean, default=False)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    seller = relationship("User", back_populates="listings")


# --- Notification ||||||||||||||--------

class Notification(Base):
    __tablename__ = "notifications"

    id           = Column(Integer, primary_key=True, index=True)
    recipient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    actor_id     = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    kind         = Column(Enum(NotifKind), nullable=False)
    entity_id    = Column(Integer, nullable=True)   # post_id, event_id etc.
    is_read      = Column(Boolean, default=False)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())

    recipient = relationship("User", foreign_keys=[recipient_id], back_populates="notifications")
    actor     = relationship("User", foreign_keys=[actor_id])