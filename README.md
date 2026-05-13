# Agora 👥

A full-stack Facebook-inspired social network built with FastAPI and PostgreSQL.

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql)

## Features

- JWT authentication
- Mutual friendship system — send, accept, reject, cancel requests
- Post privacy — public, friends-only, or private
- News feed respecting privacy levels
- Like and comment on posts
- Groups — create, join, leave, post inside groups
- Events — create, RSVP (going / maybe / not going)
- Marketplace — list items, browse, filter, contact seller
- Notifications — likes, comments, friend requests, group invites
- Friend suggestions — people you don't know yet
- User search by name or username
- Edit profile — name, bio, location, work
- Dark / light mode toggle

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy ORM |
| Database | PostgreSQL |
| Auth | JWT, bcrypt |
| Background Tasks | FastAPI BackgroundTasks for notifications |
| Frontend | HTML5, CSS3, Vanilla JavaScript |

## Project Structure

```
agora/
├── main.py
├── database.py
├── models.py         # 12 models
├── auth.py           # Register, login, JWT, search, profile
├── friends.py        # Friend requests, suggestions
├── posts.py          # CRUD, feed, privacy, likes, comments
├── notifications.py  # Notification engine
├── groups.py         # Groups, membership, group posts
├── events.py         # Events, RSVP system
├── marketplace.py    # Listings, browse, filters
└── frontend/
    ├── index.html
    ├── login.html
    ├── profile.html
    ├── group.html
    ├── event.html
    └── marketplace.html
```

## Privacy System

Posts have three levels:
- `public` — visible to everyone
- `friends` — visible to mutual friends only
- `private` — visible to author only

The feed query enforces privacy at the database level, not in Python.

## Marketplace Prices

All prices stored as integers in cents (R299.99 = 29999) to avoid floating-point errors. The API returns both raw cents and a formatted `price_str`.

## API Highlights

- `GET /posts/feed/home` — privacy-aware friend feed
- `POST /friends/request/{username}` — send friend request
- `POST /friends/accept/{request_id}` — accept request
- `POST /events/{id}/rsvp` — RSVP with going/maybe/notgoing
- `GET /marketplace/?category=&search=&min_price=` — filtered browse

## Getting Started

```bash
git clone https://github.com/Gabriel9289/agora.git
cd agora/backend
python -m venv venv && venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# CREATE DATABASE agora; in PostgreSQL
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/app/login.html`

## Database Models

`User` · `FriendRequest` · `Post` · `Comment` · `Like` · `Group` · `GroupMember` · `Event` · `EventRSVP` · `Listing` · `Notification`

## Author

**Gabriel** — Pretoria, South Africa
[GitHub](https://github.com/Gabriel9289)