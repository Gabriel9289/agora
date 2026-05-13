from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from pydantic import BaseModel
from typing import Optional

from database import get_db
from models import (
    User, Post, Comment, Like,
    FriendRequest, FriendStatus, PostPrivacy, NotifKind
)
from auth import get_current_user, serialize_user
from notifications import create_notif

router = APIRouter(prefix="/posts", tags=["Posts"])


# --- Schemas ||||||||||||||-------------

class PostCreate(BaseModel):
    body:      str
    image_url: Optional[str]    = None
    privacy:   Optional[str]    = "public"
    group_id:  Optional[int]    = None

class PostUpdate(BaseModel):
    body:    Optional[str] = None
    privacy: Optional[str] = None

class CommentCreate(BaseModel):
    body: str


# --- Helpers ||||||||||||||-------------

def are_friends(user_a_id: int, user_b_id: int, db: Session) -> bool:
    return db.query(FriendRequest).filter(
        FriendRequest.status == FriendStatus.accepted,
        or_(
            and_(FriendRequest.sender_id   == user_a_id,
                 FriendRequest.receiver_id == user_b_id),
            and_(FriendRequest.sender_id   == user_b_id,
                 FriendRequest.receiver_id == user_a_id)
        )
    ).first() is not None


def can_view_post(post: Post, viewer_id: int, db: Session) -> bool:
    if post.author_id == viewer_id:
        return True
    if post.privacy == PostPrivacy.private:
        return False
    if post.privacy == PostPrivacy.friends:
        return are_friends(post.author_id, viewer_id, db)
    return True   # public


def serialize_post(post: Post, db: Session, current_user_id: int) -> dict:
    like_count    = len(post.likes)
    comment_count = len(post.comments)

    liked = db.query(Like).filter(
        Like.post_id == post.id,
        Like.user_id == current_user_id
    ).first() is not None

    return {
        "id":            post.id,
        "body":          post.body,
        "image_url":     post.image_url,
        "privacy":       post.privacy,
        "group_id":      post.group_id,
        "created_at":    post.created_at.isoformat(),
        "updated_at":    post.updated_at.isoformat() if post.updated_at else None,
        "like_count":    like_count,
        "comment_count": comment_count,
        "liked":         liked,
        "author":        serialize_user(post.author, db, current_user_id),
    }


def serialize_comment(c: Comment) -> dict:
    return {
        "id":         c.id,
        "body":       c.body,
        "created_at": c.created_at.isoformat(),
        "author": {
            "id":           c.author.id,
            "username":     c.author.username,
            "display_name": c.author.display_name,
            "avatar_url":   c.author.avatar_url,
        }
    }


# --- Create post ||||||||||||||---------

@router.post("/", status_code=201)
def create_post(
    data:         PostCreate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    if not data.body.strip():
        raise HTTPException(status_code=400, detail="Post body cannot be empty")
    if data.group_id == 0:
        data.group_id=None
    if data.image_url == "string" or data.image_url == "":
        data.image_url = None

    post = Post(
        author_id = current_user.id,
        body      = data.body.strip(),
        image_url = data.image_url,
        privacy   = data.privacy or PostPrivacy.public,
        group_id  = data.group_id,
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    return serialize_post(post, db, current_user.id)


# --- Get single post ||||||||||||||-----

@router.get("/{post_id}")
def get_post(
    post_id:      int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if not can_view_post(post, current_user.id, db):
        raise HTTPException(status_code=403, detail="This post is private")
    return serialize_post(post, db, current_user.id)


# --- Update post ||||||||||||||---------

@router.patch("/{post_id}")
def update_post(
    post_id:      int,
    data:         PostUpdate,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your post")

    if data.body    is not None: post.body    = data.body.strip()
    if data.privacy is not None: post.privacy = data.privacy

    db.commit()
    db.refresh(post)
    return serialize_post(post, db, current_user.id)


# --- Delete post ||||||||||||||---------

@router.delete("/{post_id}", status_code=204)
def delete_post(
    post_id:      int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your post")
    db.delete(post)
    db.commit()


# --- Home feed ||||||||||||||-----------
# Shows public posts + friends-only posts from friends
# Ordered newest first

@router.get("/feed/home")
def home_feed(
    skip:         int     = 0,
    limit:        int     = 20,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    # Get friend IDs
    friend_reqs = db.query(FriendRequest).filter(
        FriendRequest.status == FriendStatus.accepted,
        or_(
            FriendRequest.sender_id   == current_user.id,
            FriendRequest.receiver_id == current_user.id
        )
    ).all()

    friend_ids = set()
    for r in friend_reqs:
        friend_ids.add(
            r.receiver_id if r.sender_id == current_user.id else r.sender_id
        )
    friend_ids.add(current_user.id)  # include own posts

    posts = (
        db.query(Post)
        .filter(
            Post.group_id == None,   # exclude group posts from main feed
            or_(
                # Own posts — always visible
                Post.author_id == current_user.id,
                # Friends' posts — public or friends-only
                and_(
                    Post.author_id.in_(friend_ids),
                    Post.privacy.in_([PostPrivacy.public, PostPrivacy.friends])
                ),
                # Strangers' public posts
                and_(
                    Post.author_id.not_in(friend_ids),
                    Post.privacy == PostPrivacy.public
                )
            )
        )
        .order_by(Post.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return [serialize_post(p, db, current_user.id) for p in posts]


# --- User posts (profile feed) -------------------

@router.get("/user/{username}")
def user_posts(
    username:     str,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    friends = are_friends(current_user.id, user.id, db)

    # Filter based on friendship
    if current_user.id == user.id:
        # Own profile — see everything
        privacy_filter = Post.privacy.in_([
            PostPrivacy.public, PostPrivacy.friends, PostPrivacy.private
        ])
    elif friends:
        # Friend — see public and friends-only
        privacy_filter = Post.privacy.in_([
            PostPrivacy.public, PostPrivacy.friends
        ])
    else:
        # Stranger — see public only
        privacy_filter = Post.privacy == PostPrivacy.public

    posts = (
        db.query(Post)
        .filter(
            Post.author_id == user.id,
            Post.group_id  == None,
            privacy_filter
        )
        .order_by(Post.created_at.desc())
        .all()
    )

    return [serialize_post(p, db, current_user.id) for p in posts]


# --- Like / Unlike ||||||||||||||-------

@router.post("/{post_id}/like")
def toggle_like(
    post_id:          int,
    background_tasks: BackgroundTasks,
    current_user:     User    = Depends(get_current_user),
    db:               Session = Depends(get_db)
):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if not can_view_post(post, current_user.id, db):
        raise HTTPException(status_code=403, detail="Cannot access this post")

    existing = db.query(Like).filter(
        Like.post_id == post_id,
        Like.user_id == current_user.id
    ).first()

    if existing:
        db.delete(existing)
        liked = False
    else:
        db.add(Like(user_id=current_user.id, post_id=post_id))
        liked = True
        if post.author_id != current_user.id:
            background_tasks.add_task(
                create_notif, db, post.author_id,
                current_user.id, NotifKind.post_like, post_id
            )

    db.commit()
    count = db.query(Like).filter(Like.post_id == post_id).count()
    return {"liked": liked, "like_count": count}


# --- Comments ||||||||||||||------------

@router.post("/{post_id}/comments", status_code=201)
def add_comment(
    post_id:          int,
    data:             CommentCreate,
    background_tasks: BackgroundTasks,
    current_user:     User    = Depends(get_current_user),
    db:               Session = Depends(get_db)
):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if not can_view_post(post, current_user.id, db):
        raise HTTPException(status_code=403, detail="Cannot access this post")
    if not data.body.strip():
        raise HTTPException(status_code=400, detail="Comment cannot be empty")

    comment = Comment(
        post_id   = post_id,
        author_id = current_user.id,
        body      = data.body.strip()
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    if post.author_id != current_user.id:
        background_tasks.add_task(
            create_notif, db, post.author_id,
            current_user.id, NotifKind.post_comment, post_id
        )

    return serialize_comment(comment)


@router.get("/{post_id}/comments")
def get_comments(
    post_id:      int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if not can_view_post(post, current_user.id, db):
        raise HTTPException(status_code=403, detail="Cannot access this post")

    comments = (
        db.query(Comment)
        .filter(Comment.post_id == post_id)
        .order_by(Comment.created_at.asc())
        .all()
    )
    return [serialize_comment(c) for c in comments]


@router.delete("/comments/{comment_id}", status_code=204)
def delete_comment(
    comment_id:   int,
    current_user: User    = Depends(get_current_user),
    db:           Session = Depends(get_db)
):
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    if comment.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your comment")
    db.delete(comment)
    db.commit()