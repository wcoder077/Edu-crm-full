# Edu CRM (backend)

A REST API for managing a learning center: students, groups, lessons, attendance and payments.

**Live demo:** TODO: add a link

**Screenshot:** TODO: add a screenshot of the Swagger page or the admin panel

## The problem it solves

A learning center must know who studies in each group, who came to the lesson and who has not paid. This API keeps all of it in one place, and each person sees only their own part: admin, teacher or student.

This repository has only the backend. There is no frontend yet.

## Features

- **Accounts:** login with a phone number, JWT tokens with rotation, password change and password reset with a 6-digit code.
- **Three roles:** admin, teacher and student. Teachers see their own groups. Students see their own data.
- **Courses and groups:** course catalog, group schedule and student enrollment.
- **Lessons and attendance:** lessons can be created from the group schedule with one command.
- **Payments:** monthly invoices, payments and a list of debtors.
- **Applications:** a public form endpoint for new students.
- **Dashboard:** a different one for each role.
- **Telegram bot:** sends password reset codes. It links an account by the phone number that Telegram shares.
- **API docs:** Swagger page made from the code.
- **Request limits:** for login, password reset and the public form.

## Tech stack

- Python 3.12+
- Django 5.2, Django REST Framework
- PostgreSQL
- JWT (`djangorestframework-simplejwt`)
- drf-spectacular (Swagger)
- aiogram 3 (Telegram bot)
- pytest

## How to run

### 1. Create the database

In `psql`:

```sql
CREATE USER edu_crm WITH PASSWORD 'your_password' CREATEDB;
CREATE DATABASE edu_crm OWNER edu_crm;
```

`CREATEDB` is needed for the tests, because they create a separate test database.

### 2. Install and start

```bash
git clone https://github.com/wcoder077/Edu-crm-full.git
cd Edu-crm-full
python -m venv .venv
source .venv/bin/activate      # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements/dev.txt
cp .env.example .env           # Windows: Copy-Item .env.example .env
```

Write `SECRET_KEY` and `DATABASE_URL` in `.env`, then:

```bash
python manage.py migrate
python manage.py seed          # demo data, works only in development
python manage.py runserver
```

| Address | What it is |
| --- | --- |
| `/api/v1/docs/` | Swagger page, try the API here |
| `/api/v1/schema/` | OpenAPI file |
| `/admin/` | Admin panel |
| `/api/v1/health/` | Health check |

### 3. Run the tests

```bash
pytest
pytest --cov=apps
```

## Environment variables

| Name | Required | What it is |
| --- | --- | --- |
| `SECRET_KEY` | Yes | Django secret key |
| `DATABASE_URL` | Yes | PostgreSQL address |
| `NOTIFICATION_BACKEND` | No | Where password reset codes go. Default: the terminal (do not use this in production) |
| `TELEGRAM_BOT_TOKEN` | For the bot | Token from BotFather |
| `ALLOWED_HOSTS` | Production | Allowed host names |
| `CORS_ALLOWED_ORIGINS` | Production | Frontend addresses |
| `CSRF_TRUSTED_ORIGINS` | Production | Trusted addresses for forms |

**Production:** set `DJANGO_SETTINGS_MODULE=config.settings.prod`. Without it, the project uses the development settings with `DEBUG=True`.

## Commands

```bash
python manage.py seed --flush                       # delete old data and add new demo data
python manage.py generate_lessons --to 2026-12-31   # create lessons from the schedule
python manage.py generate_invoices --period 2026-10 # create monthly invoices
python manage.py runbot                             # start the Telegram bot
```

You can run `generate_lessons` and `generate_invoices` again. They do not create duplicates.

For the Telegram bot, set `TELEGRAM_BOT_TOKEN` and `NOTIFICATION_BACKEND=apps.users.notifications.TelegramBackend` in `.env`.

## API

All paths start with `/api/v1/`.

### Login and account

| Method | Path | Who | What it does |
| --- | --- | --- | --- |
| POST | `auth/login/` | Everybody | Returns `access`, `refresh` and `user` |
| POST | `auth/refresh/` | Everybody | Gives new tokens |
| POST | `auth/logout/` | Logged in | Blocks the refresh token |
| GET, PATCH | `auth/me/` | Logged in | Own profile |
| POST | `auth/change-password/` | Logged in | Needs the old password |
| POST | `auth/password-reset/` | Everybody | Sends a code, always returns `202` |
| POST | `auth/password-reset/confirm/` | Everybody | Code and new password |

### Data

| Path | Admin | Teacher | Student |
| --- | --- | --- | --- |
| `users/` | Full | No | No |
| `courses/` | Full | Read | Read |
| `groups/` | Full | Read own | Read own |
| `enrollments/` | Full | Read own groups | Read own |
| `lessons/` | Full | Full for own groups | Read |
| `lessons/{id}/attendance/` | Full | Own lessons | Read own |
| `attendance/` | Full | Full for own groups | Read own |
| `invoices/` | Full | No | Read own |
| `invoices/debtors/` | Full | No | Own |
| `payments/` | Full, but no delete | No | Read own |
| `applications/` | Full | No | No |
| `dashboard/` | Admin view | Teacher view | Student view |

Everybody can send a `POST` to `applications/` without login.

Lists support `?search=`, `?ordering=`, filters (for example `groups/?course=1&status=active`) and pages (`?page=2&page_size=50`, maximum 100).

## Main rules in the code

1. **Prices are copied, not linked.** If a course price changes, old invoices stay the same.
2. **A debt is a saved invoice.** It is not calculated again each time.
3. **Data is filtered by role in the database query.** Another person's object returns `404`, not `403`.
4. **Payments cannot be deleted** through the API.
5. **No public registration.** A new person can only send an application.

## Project structure

```text
config/            Settings (base, dev, prod, test) and URLs
apps/
  common/          Shared models, permissions, dashboard, seed command
  users/           User model, login, password reset, Telegram bot
  courses/         Course catalog
  groups/          Groups, schedule, enrollment
  attendance/      Lessons and attendance
  payments/        Invoices and payments
  applications/    Applications from new students
tests/             pytest tests
requirements/      Packages for base, dev and prod
```

## Status and roadmap

The backend is complete: models, login, API, admin panel and demo data.

- [ ] Frontend with React and Vite
- [ ] Payment and lesson reminders in Telegram
- [ ] Add a screenshot and a live demo
