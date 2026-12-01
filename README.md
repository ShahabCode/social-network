<div align="center">

# 📸 Social Network

**A Persian (RTL) social network built with Django: share photos, follow people, and chat in real time.**

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6.x-092E20?logo=django&logoColor=white)
![Channels](https://img.shields.io/badge/Django_Channels-WebSocket-44B78B)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3_RTL-7952B3?logo=bootstrap&logoColor=white)

</div>

---

## 📖 Table of Contents

- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Architecture](#-architecture)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Main Routes](#-main-routes)
- [How the Chat Works](#-how-the-chat-works)
- [Roadmap](#-roadmap)
- [Author](#-author)

<!--
## 🖼️ Screenshots
Add your screenshots to docs/screenshots/ and uncomment this section.

| Feed | Profile | Chat |
|:---:|:---:|:---:|
| ![Feed](docs/screenshots/feed.png) | ![Profile](docs/screenshots/profile.png) | ![Chat](docs/screenshots/chat.png) |
-->

## ✨ Features

### 👤 Accounts
- Custom user model with phone number, bio, job, birth date, and profile photo
- Log in with **username or phone number** (custom authentication backend)
- Registration, profile editing, password change, and password reset by email

### 🖼️ Social
- Photo posts with up to 2 images per post (automatically resized and cropped), plus tags
- **Like** and **save** posts without a page reload (`fetch` + CSRF)
- Comments and similar posts based on shared tags
- Follow / unfollow system
- Search with **PostgreSQL trigram similarity** across post descriptions and tags
- Infinite-scroll feed
- Profile pages with *Posts* and *Saved* tabs
- Support ticket form that sends an email to the admin

### 💬 Real-time chat
- One-to-one chat over **WebSocket** (Django Channels)
- Messages are saved in the database, and the last 50 are loaded when a chat opens
- Only users you follow can be chatted with
- Message bubbles, connection status indicator, and automatic reconnect
- XSS-safe rendering (`textContent`) and data passed to JS with `json_script`

### 🎨 Frontend
- **Bootstrap 5.3 RTL**, **Bootstrap Icons**, and the **Vazirmatn** font, all served locally (no CDN)
- Responsive layout with a bottom navigation bar on mobile
- Vanilla JavaScript only, no jQuery

## 🧰 Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, Django 6 |
| Real-time | Django Channels, Daphne (ASGI) |
| Database | PostgreSQL (with the `pg_trgm` extension) |
| Frontend | Django templates, Bootstrap 5.3 RTL, Bootstrap Icons, vanilla JS |
| Images | Pillow, django-resized, easy-thumbnails |
| Tags | django-taggit |
| Dev tools | django-debug-toolbar, python-dotenv |

## 🏗️ Architecture

The project serves two kinds of connections. Normal pages use HTTP (`urls.py` → `views.py`), while the chat uses WebSocket (`routing.py` → `consumers.py`). Both enter through `asgi.py`.

```mermaid
flowchart LR
    Req["Incoming connection"] --> PTR{"ProtocolTypeRouter<br/>asgi.py"}
    PTR -->|http| DJ["Django<br/>urls.py → views.py"]
    PTR -->|websocket| OV["AllowedHostsOriginValidator"]
    OV --> AU["AuthMiddlewareStack<br/>adds scope user"]
    AU --> UR["URLRouter<br/>chat/routing.py"]
    UR --> CC["ChatConsumer"]
```

### Data model

```mermaid
erDiagram
    USER ||--o{ POST : writes
    POST ||--o{ IMAGE : has
    POST ||--o{ COMMENT : has
    USER }o--o{ POST : "likes and saves"
    USER ||--o{ CONTACT : "follows (user_from)"
    USER ||--o{ CONTACT : "is followed (user_to)"
    USER ||--o{ MESSAGE : "sends (sender)"
    USER ||--o{ MESSAGE : "receives (receiver)"
```

## 📁 Project Structure

```text
social-network/
├── chat/                      # Real-time chat app
│   ├── consumers.py           # ChatConsumer (WebSocket)
│   ├── routing.py             # WebSocket URL patterns
│   ├── models.py              # Message model
│   ├── views.py               # chat page: access check + history
│   ├── urls.py
│   ├── templates/chat/        # chat.html, access_denied.html
│   └── static/chat/           # chat.css, chat.js
├── social/                    # Main app
│   ├── models.py              # User, Post, Image, Comment, Contact
│   ├── views.py, forms.py, urls.py
│   ├── authentication.py      # Login with username or phone
│   ├── templatetags/          # bs_field, fa_num, ...
│   ├── templates/             # parent, partials, social, user, forms, registration
│   └── static/                # css/base.css, js/social.js
├── social_network/            # Project settings, urls, asgi, wsgi
├── static/                    # vendor/bootstrap, vendor/bootstrap-icons, fonts
├── images/                    # Uploaded media (git-ignored)
├── manage.py
└── requirements.txt
```

## 🚀 Getting Started

### Prerequisites
- Python 3.12+
- PostgreSQL

### 1. Clone and install

```bash
git clone https://github.com/ShahabCode/social-network.git
cd social-network

python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Create the database

Run these in `psql` as a superuser:

```sql
CREATE USER social_admin WITH PASSWORD 'your-password';
CREATE DATABASE social OWNER social_admin;
\c social
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

The `pg_trgm` extension is required for search.

### 3. Configure

Update the `DATABASES` section in `social_network/settings.py` to match your PostgreSQL user and password.

Create a `.env` file in the project root for the email features (password reset and support tickets):

```env
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
```

### 4. Run

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/. Because `daphne` is the first entry in `INSTALLED_APPS`, `runserver` starts an ASGI server and WebSocket works out of the box.

To try the chat, create two users, make them follow each other, and open a chat from one profile in a normal window and from the other in a private window.

## 🗺️ Main Routes

| URL | Description |
|---|---|
| `/posts/` | Feed with infinite scroll |
| `/posts/detail/<id>/` | Post details, comments, similar posts |
| `/search/?query=` | Search posts and tags |
| `/profile/` | Your profile, posts, and saved posts |
| `/users/` | All users |
| `/users/<username>/` | Another user's profile |
| `/profile/create_post/` | Create a post |
| `/chat/<username>/` | Chat page |
| `ws/chat/<username>/` | Chat WebSocket endpoint |
| `/login/`, `/register/` | Authentication |
| `/ticket/` | Support form |

## 💬 How the Chat Works

```mermaid
sequenceDiagram
    participant B as Browser
    participant V as chat_view (HTTP)
    participant C as ChatConsumer (WebSocket)
    participant DB as PostgreSQL

    B->>V: GET /chat/{username}/
    V->>DB: Follow check and last 50 messages
    V-->>B: chat.html with history
    B->>C: Open ws/chat/{username}/
    C->>DB: Check user and follow rule
    C-->>B: Connection accepted
    B->>C: Send message as JSON
    C->>DB: Save Message
    C-->>B: Broadcast to both users in the group
```

- **Two steps.** The page loads over HTTP. After that, `chat.js` opens the WebSocket.
- **Group name from IDs.** Both users must end up in the same group, so the name is built from the sorted user IDs, for example `chat_3_7`. The order of the two users does not matter.
- **Follow rule.** You can only chat with users you follow. The rule is enforced in both the view and the consumer, so opening a WebSocket by hand does not bypass it.
- **Persistence.** Every message is saved before it is broadcast, and the last 50 messages are shown when the page opens.
- **Safety.** Anonymous users are rejected, the origin is validated, input length is limited, and messages are rendered with `textContent` to prevent XSS.
- **Resilience.** The client shows a connection status dot and reconnects automatically with a growing delay.

> The development setup uses `InMemoryChannelLayer`, which works in a single process. For production, switch to `channels-redis`.

## 🛣️ Roadmap

- [ ] Redis channel layer for production
- [ ] Chat inbox with unread message counts
- [ ] Typing indicator and read receipts
- [ ] Notifications for likes, comments, and follows
- [ ] Automated tests
- [ ] Docker setup
- [ ] REST API with Django REST Framework

## 👨‍💻 Author

**Shahab**: [@ShahabCode](https://github.com/ShahabCode)
