<div align="center">
 
# 📸 Social Network
 
**A Persian (RTL) social network built with Django: share photos, follow people, and chat in real time.**
 
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6.x-092E20?logo=django&logoColor=white)
![Channels](https://img.shields.io/badge/Django_Channels-WebSocket-44B78B)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3_RTL-7952B3?logo=bootstrap&logoColor=white)
 
</div>
 
---
 
## 📖 Table of Contents
 
- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Architecture](#-architecture)
- [Project Structure](#-project-structure)
- [Getting Started with Docker](#-getting-started-with-docker)
- [Running Without Docker](#-running-without-docker)
- [Running Tests](#-running-tests)
- [Configuration](#-configuration)
- [Main Routes](#-main-routes)
- [How the Chat Works](#-how-the-chat-works)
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
 
| Feature | Details |
|---|---|
| Custom user model | Phone number, bio, job, birth date, and profile photo |
| Flexible login | Log in with **username or phone number** (custom authentication backend) |
| Account management | Registration, profile editing, password change, and password reset by email |
 
### 🖼️ Social
 
| Feature | Details |
|---|---|
| Photo posts | Up to 2 images per post (automatically resized and cropped), plus tags |
| Likes and saves | Like and save posts without a page reload (`fetch` + CSRF) |
| Comments | Comments on posts, and similar posts based on shared tags |
| Follow system | Follow / unfollow users |
| Search | **PostgreSQL trigram similarity** across post descriptions and tags |
| Feed | Infinite scroll |
| Profile pages | *Posts* and *Saved* tabs |
| Support tickets | Tickets are saved in the database (and also emailed to the admin) |
 
### 💬 Real-time chat
 
| Feature | Details |
|---|---|
| One-to-one chat | Over **WebSocket** (Django Channels) |
| History | Messages are saved in the database, and the last 50 are loaded when a chat opens |
| Access rule | Only users you follow can be chatted with |
| Inbox | A page with the last message of every conversation |
| Unread badge | Shown next to the message icon in the header and the mobile navigation bar |
| Chat UI | Message bubbles, connection status indicator, and automatic reconnect |
| Safe rendering | XSS-safe rendering (`textContent`) and data passed to JS with `json_script` |
 
### 🛠️ Admin panel
 
| Feature | Details |
|---|---|
| Localization | Fully localized to **Persian** (RTL) |
| Management | Users, posts, comments, messages, and support tickets (status, filters, search, bulk actions) |
 
### 🎨 Frontend
 
| Feature | Details |
|---|---|
| Design system | **Bootstrap 5.3 RTL**, **Bootstrap Icons**, and the **Vazirmatn** font, all served locally (no CDN) |
| Responsive layout | Bottom navigation bar on mobile |
| JavaScript | Vanilla JavaScript only, no jQuery |
 
### 🐳 DevOps and quality
 
| Feature | Details |
|---|---|
| Docker | One-command setup with Docker Compose (Django app + PostgreSQL) |
| Configuration | Environment variables |
| Automated tests | 233 tests for both apps (models, URLs, forms, views, admin, WebSocket consumer) |
 
## 🧰 Tech Stack
 
| Layer | Technology |
|---|---|
| Backend | Python, Django 6 |
| Real-time | Django Channels, Daphne (ASGI) |
| Database | PostgreSQL (with the `pg_trgm` extension) |
| Frontend | Django templates, Bootstrap 5.3 RTL, Bootstrap Icons, vanilla JS |
| Images | Pillow, django-resized, easy-thumbnails |
| Tags | django-taggit |
| Static files | WhiteNoise |
| Containers | Docker, Docker Compose |
| Testing | Django `TestCase`, Channels `WebsocketCommunicator` |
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
 
### Docker setup
 
```mermaid
flowchart LR
    B["Browser"] -->|"localhost:8001"| W["web<br/>Daphne + Django"]
    W -->|"db:5432"| D[("db<br/>PostgreSQL 16")]
    D --- V1[("pgdata volume")]
    W --- V2[("media volume<br/>/app/images")]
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
    USER ||--o{ TICKET : "submits (optional)"
```
 
## 📁 Project Structure
 
```text
social-network/
├── chat/                      # Real-time chat app
│   ├── consumers.py           # ChatConsumer (WebSocket)
│   ├── routing.py             # WebSocket URL patterns
│   ├── models.py              # Message model (with is_read)
│   ├── views.py               # inbox, chat page, mark-read, unread count
│   ├── context_processors.py  # unread count for the header badge
│   ├── urls.py
│   ├── tests.py               # model, view, inbox, admin, WebSocket tests
│   ├── templates/chat/        # chat.html, inbox.html, access_denied.html
│   └── static/chat/           # chat.css, chat.js
├── social/                    # Main app
│   ├── models.py              # User, Post, Image, Comment, Contact, Ticket
│   ├── views.py, forms.py, urls.py
│   ├── admin.py               # Persian admin, tickets
│   ├── tests.py               # model, form, view, template tag, admin tests
│   ├── authentication.py      # Login with username or phone
│   ├── templatetags/          # bs_field, fa_num, ...
│   ├── templates/             # parent, partials, social, user, forms, registration
│   └── static/                # css/base.css, js/social.js
├── social_network/            # Project settings, urls, asgi, wsgi
├── static/                    # vendor/bootstrap, vendor/bootstrap-icons, fonts
├── docker/
│   ├── entrypoint.sh          # migrate + collectstatic, then start the server
│   └── db/init.sql            # enables the pg_trgm extension
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── manage.py
└── requirements.txt
```
 
## 🐳 Getting Started with Docker
 
The easiest way to run the project. You only need [Docker](https://docs.docker.com/get-docker/) with Compose.
 
### 1. Clone
 
```bash
git clone https://github.com/ShahabCode/social-network.git
cd social-network
```
 
### 2. Create the `.env` file
 
Create a file named `.env` in the project root (it is git-ignored, never commit it):
 
```env
SECRET_KEY=put-a-long-random-string-here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
 
DB_NAME=social
DB_USER=social_admin
DB_PASSWORD=choose-a-password
 
# Optional: only needed for password reset and support-ticket emails
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
```
 
Generate a secret key with:
 
```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```
 
`DB_HOST` and `DB_PORT` are set automatically by Compose, so you do not need them here.
 
### 3. Build and start
 
```bash
docker compose up --build
```
 
On startup, the `web` container waits for PostgreSQL to be healthy, applies migrations, collects static files, and starts Daphne.
 
### 4. Create an admin user
 
```bash
docker compose exec web python manage.py createsuperuser
```
 
Open **http://localhost:8001/** for the site and **http://localhost:8001/admin/** for the admin panel. The host port is set in `docker-compose.yml` (`"8001:8000"`).
 
### Useful commands
 
```bash
docker compose up -d            # run in the background
docker compose logs -f web      # follow the app logs
docker compose down             # stop (data is kept in volumes)
docker compose down -v          # stop and delete the database and uploads
```
 
### What the containers do
 
| Service | Image | Purpose |
|---|---|---|
| `web` | built from `Dockerfile` (Python 3.12 slim) | Django + Daphne on port 8000, runs as a non-root user |
| `db` | `postgres:16-alpine` | PostgreSQL; `docker/db/init.sql` enables `pg_trgm` on first start |
 
Two named volumes keep your data: `pgdata` (database) and `media` (uploaded images).
 
> **Notes**
> - Uploaded images are served by Django only when `DEBUG=True`. For a real deployment, put a web server such as Nginx in front.
> - The chat uses `InMemoryChannelLayer`, which works in a single process. To run several workers, switch to `channels-redis`.
 
## 💻 Running Without Docker
 
### Prerequisites
- Python 3.12+
- PostgreSQL
 
### 1. Install
 
```bash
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
 
### 3. Configure and run
 
Create a `.env` file as shown in the Docker section, but add the database host and use the password you chose above:
 
```env
DB_HOST=localhost
DB_PORT=5432
```
 
Then:
 
```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
 
Open http://127.0.0.1:8000/. Because `daphne` is the first entry in `INSTALLED_APPS`, `runserver` starts an ASGI server and WebSocket works out of the box.
 
To try the chat, create two users, make them follow each other, and open a chat from one profile in a normal window and from the other in a private window.
 
## 🧪 Running Tests
 
The project has **233 tests**: 166 in `social/tests.py` and 67 in `chat/tests.py`.
 
```bash
python manage.py test                 # all tests
python manage.py test chat            # one app
python manage.py test social.tests.PostSearchViewTests   # one class
python manage.py test --keepdb        # reuse the test database (faster reruns)
```
 
With Docker:
 
```bash
docker compose exec web python manage.py test
```
 
| App | What is covered |
|---|---|
| `social` | Models, URL names, forms and validation, phone-or-username login, registration, profile editing, posts (create, edit, delete, pagination, tags, similar posts), search, comments, like / save / follow AJAX endpoints, support tickets, template tags, Persian admin and admin actions |
| `chat` | `Message` model, unread-count context processor, chat page access rules, history (order and limit of 50), inbox, mark-as-read, unread-count endpoint, admin, `ChatConsumer` over WebSocket, and the full `asgi.py` routing (session auth and origin check) |
 
> **Notes**
> - PostgreSQL is required. The database user must be allowed to create databases (`ALTER USER social_admin CREATEDB;`), because Django creates a temporary `test_*` database.
> - The search tests enable the `pg_trgm` extension in the test database automatically.
> - WebSocket tests use `TransactionTestCase` because the consumer talks to the database from another thread.
 
## ⚙️ Configuration
 
All settings are read from environment variables (or the `.env` file).
 
| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | Django secret key | insecure dev key |
| `DEBUG` | `True` or `False` | `True` |
| `ALLOWED_HOSTS` | Comma-separated host names | empty |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | PostgreSQL credentials | `social`, `social_admin`, empty |
| `DB_HOST`, `DB_PORT` | PostgreSQL address | `localhost`, `5432` |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Gmail SMTP login (use an app password) | none |
 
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
| `/chat/` | Chat inbox with unread counts |
| `/chat/<username>/` | Chat page |
| `ws/chat/<username>/` | Chat WebSocket endpoint |
| `/login/`, `/register/` | Authentication |
| `/ticket/` | Support form |
| `/admin/` | Admin panel |
 
## 💬 How the Chat Works
 
```mermaid
sequenceDiagram
    participant B as Browser
    participant V as chat_view (HTTP)
    participant C as ChatConsumer (WebSocket)
    participant DB as PostgreSQL
 
    B->>V: GET /chat/{username}/
    V->>DB: Follow check, mark messages as read, last 50 messages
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
- **Unread badge.** Every message has an `is_read` flag. Opening a chat marks the other person's messages as read. A context processor adds the unread count to every page, and a small script refreshes the badge every few seconds.
- **Safety.** Anonymous users are rejected, the origin is validated, input length is limited, and messages are rendered with `textContent` to prevent XSS.
- **Resilience.** The client shows a connection status dot and reconnects automatically with a growing delay.
 
## 👨‍💻 Author
 
**Shahab**: [@ShahabCode](https://github.com/ShahabCode)
 