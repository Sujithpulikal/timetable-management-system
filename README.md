# Academic Timetable Management System

A Django and PostgreSQL application for managing weekly teaching timetables at a college of education. It rebuilds the idea from my original college project. The architecture and features described here belong to this rebuilt version.

## Features

| Role | Access |
| --- | --- |
| Administrator | Manage accounts, profiles, academic records, teaching assignments and timetables. Search and filter by semester, class, teacher, classroom and weekday. Publish completed timetables and unpublish them for editing. |
| Teacher | View personal published lessons, filter by semester or weekday, download CSV, print, and update their own contact details. Staff scheduling lets teachers start drafts for assigned classes, create reusable time slots, and manage their own draft lessons. Administrators publish schedules. |
| Student | View only the published timetable for the assigned class and semester. Filter by semester or weekday, download CSV or print. |

The weekly grid runs Monday through Saturday. Scheduling is manual. Server-side validation checks subject eligibility, teaching assignments and overlapping reservations for the class, teacher and room. It uses actual start and end times, includes draft entries and allows adjacent slots. Application writes are atomic. A PostgreSQL transaction lock coordinates changes that can span semesters, and scheduling operations lock the relevant semester rows.

## Architecture

- `config/` contains settings, root routing and the WSGI and ASGI entry points.
- `accounts/` defines the custom user model, account forms, role checks and teacher and student profiles.
- `academics/` stores academic reference data and teaching assignments and exposes administrator CRUD.
- `scheduling/` contains timetable models, validation, scoped queries, publication, CSV export and the demo command.
- `dashboard/` provides role-specific summaries. `templates/` and `static/` contain the Django templates, vendored Bootstrap 5 CSS, application styles and small vanilla JavaScript enhancements.

```mermaid
erDiagram
    USER ||--o| TEACHER_PROFILE : has
    USER ||--o| STUDENT_PROFILE : has
    DEPARTMENT ||--o{ TEACHER_PROFILE : employs
    DEPARTMENT ||--o{ CLASS_SECTION : owns
    DEPARTMENT ||--o{ SUBJECT : offers
    ACADEMIC_YEAR ||--o{ SEMESTER : contains
    SEMESTER ||--o{ CLASS_SECTION : includes
    SEMESTER ||--o{ SUBJECT : includes
    SEMESTER ||--o{ TIMETABLE : includes
    CLASS_SECTION ||--o{ STUDENT_PROFILE : enrolls
    CLASS_SECTION ||--o{ TEACHING_ASSIGNMENT : receives
    CLASS_SECTION ||--o| TIMETABLE : uses
    TEACHER_PROFILE ||--o{ TEACHING_ASSIGNMENT : holds
    SUBJECT ||--o{ TEACHING_ASSIGNMENT : requires
    TIMETABLE ||--o{ TIMETABLE_ENTRY : contains
    SUBJECT ||--o{ TIMETABLE_ENTRY : covers
    TEACHER_PROFILE ||--o{ TIMETABLE_ENTRY : teaches
    CLASSROOM ||--o{ TIMETABLE_ENTRY : hosts
    TIME_SLOT ||--o{ TIMETABLE_ENTRY : defines
```

## Local setup

Use Python 3.12 or later and a running local PostgreSQL installation. Run the commands in the repository directory.

On Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
cp -n .env.example .env
```

On Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Install the Python dependencies and generate an application secret:

```bash
python -m pip install -r requirements.txt
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Create a dedicated database if it does not already exist. At a `psql` prompt connected as a PostgreSQL administrator, the minimal command is `CREATE DATABASE academic_timetable;`. Prefer a dedicated non-superuser role by running the following instead:

```sql
CREATE ROLE timetable_app LOGIN;
\password timetable_app
CREATE DATABASE academic_timetable OWNER timetable_app;
```

The `\password` command prompts securely within `psql`. For an existing dedicated database, use its authorized role with permission to create tables and indexes in the target schema.

Edit `.env` with your generated secret and your local database credentials. Quote values containing whitespace or dotenv syntax as needed. The ignored `.env` file stays local. Environment variables already set in your shell take precedence.

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Generated signing key. Required outside local development. |
| `DJANGO_DEBUG` | `True` for local development. Set to `False` for deployment. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames, typically `localhost,127.0.0.1` locally. |
| `DB_NAME` | Dedicated database, typically `academic_timetable`. |
| `DB_USER` | PostgreSQL login role. |
| `DB_PASSWORD` | Password for the role. |
| `DB_HOST` | Server hostname, default `localhost`. |
| `DB_PORT` | Server port, default `5432`. |

Initialize and start the project:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py check
python manage.py runserver
```

Open `http://127.0.0.1:8000/` and choose **Administrator sign-in**, and sign in using the superuser account. You can confirm local connectivity by running `pg_isready -h localhost -p 5432` and connecting with `psql -h localhost -p 5432 -U timetable_app -d academic_timetable`. A refusal usually means PostgreSQL is stopped or the host or port is wrong. Authentication failures require checking the login role, password and PostgreSQL authentication configuration. A missing database requires creating it, and migration permission errors require checking the role's ownership or schema privileges.

## Demo workflow

For local development, run `python manage.py seed_demo` and choose a strong password at the prompt. For local scripting, the command accepts the password through the optional `TIMETABLE_DEMO_PASSWORD` environment variable. The command creates fictional records and the accounts `demo_admin`, `demo_student`, `demo_student_two` and 20 teacher accounts. Teacher usernames are `demo_teacher`, `demo_teacher_two` and `demo_teacher_03` through `demo_teacher_20`. Re-running it preserves existing demo passwords and timetable edits. Use a dedicated development database to keep demo records away from real academic data.

1. Sign in as `demo_admin`. Open **Timetables** and select **Demo B.Ed. A**.
2. Unpublish it, then edit an entry. Try assigning a second lesson to an occupied day and time to see the validation errors.
3. Publish the timetable again. Sign in as `demo_teacher` or `demo_student` and open **My timetable**.
4. Apply a weekday filter and use **Download CSV** or **Print**.

To set up a new class, create its department, academic year and semester first. Add the class, subjects, classroom and time slots. Create teacher and student accounts, add their profiles and assign the teacher to the subject and class. Then create a draft timetable, add entries and publish it.

## Tests

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Django creates and removes a separate PostgreSQL database named `test_<DB_NAME>` by default. Run tests against a local test server or an authorized development role with `CREATEDB`. Use a distinctive `DB_NAME` so the derived test database name cannot collide with existing data. A PostgreSQL administrator can grant a dedicated test role permission with `ALTER ROLE timetable_test CREATEDB;`. Application deployments can keep their regular role without that permission.

The suite covers authentication, CSRF, catalog CRUD, access control, draft visibility, publication, scheduling conflicts, adjacent times, assignment checks, edit validation, concurrent writes and CSV scope.

## Screenshots

[Desktop home page](docs/screenshots/home.webp) · [Mobile staff sign-in](docs/screenshots/staff-mobile.webp)

The campus photograph is a generated illustration of a fictional college. It is bundled as a static asset.

## Limitations and future improvements

- A class section belongs to one semester, and a student profile represents one current class membership. Historical enrollment and simultaneous enrollment would require additional records.
- The timetable represents a recurring weekly schedule. Calendar exceptions, holidays, substitute teaching and calendar feeds are possible extensions.
- Administrator writes are serialized within each database for consistency. Large institutions may benefit from finer-grained locking, audit history and dedicated infrastructure.
- The local setup uses Django's development server. Production hosting requires an HTTPS-capable application server and static-file deployment.
