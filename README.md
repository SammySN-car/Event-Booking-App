# Event Ticket Booking System

[![CI](https://github.com/SammySN-car/Event-Booking-App/actions/workflows/ci.yml/badge.svg)](https://github.com/SammySN-car/Event-Booking-App/actions/workflows/ci.yml)

A premium full-stack web application designed for browsing, booking, and managing ticket sales for events. Organizers publish events with a seating plan; members pick a seat in a drawn auditorium and keep their tickets as stubs.

---

## Features

### 1. User Roles & Authentication
*   **Organizer**: Register via signup with the role "organizer". Enables creating, editing, and deleting events with automated seat maps.
*   **User**: Register via signup with the role "user". Allows browsing open events, picking seats interactively from a visual grid, and downloading booking receipts.
*   **JWT Security**: Secure endpoints using Flask-JWT-Extended token headers.

### 2. Event & Seating Grid Management (Organizer)
*   **CRUD Operations**: Full create, edit, and delete support for events (name, venue, date, start_time, end_time, price, capacity).
*   **Automated Seat Generation**: Automatically creates seat maps (Rows A-Z, 10 seats per row) when publishing events.
*   **Seat Alteration Restrictions**: An event can only shrink by seats that have never been booked (removed from the back of the hall), so booking history is never lost; an event with confirmed bookings cannot be deleted.

### 3. Interactive Seat Booking (User)
*   **Seating plan**: the hall is drawn from the back, rows arcing around the stage with an aisle after seat 5; free, picked (gold) and taken (dark) seats are distinct.
*   **Booking Validation**: Restricts booking once an event's date and start time are reached. Displays "Ended" dynamically if the end time is passed.

### 4. Analytics & Exports
*   **Organizers Dashboard**: Track real-time sales and bookings count.
*   **CSV Exports**: Users export their booking history to CSV and download it (written inline; exports are small).

---

## Tech Stack
*   **Backend**: Flask, Flask-SQLAlchemy, Flask-RESTful, Flask-JWT-Extended
*   **Frontend**: Vue 3 (Composition API), Vue Router, Axios, Chart.js; no CSS framework
*   **Database**: SQLite

---

## Installation & Setup

### 1. Backend Setup
From the repository root (the code imports itself as the `backend` package):
1.  Install Python dependencies:
    ```bash
    pip install -r backend/requirements.txt
    ```
2.  Start the Flask server:
    ```bash
    python -m backend.run
    ```
    *The server runs at `http://localhost:5000` and automatically initializes the SQLite database.*

### 2. Frontend Setup
1.  Navigate to the frontend directory:
    ```bash
    cd frontend
    ```
2.  Install Node dependencies:
    ```bash
    npm install
    ```
3.  Start the Vite dev server:
    ```bash
    npm run dev
    ```
    *The frontend will run at `http://localhost:5173`.*

---

## API Documentation

### Authentication
*   `GET /health` - Liveness check (no token); also confirms the database responds.
*   `POST /register` - Registers a new user (role: 'organizer' or 'user'; email must be valid and is matched case-insensitively).
*   `POST /login` - Log in and receive a JWT access token, user role, and ID. After `LOGIN_MAX_FAILURES` failed attempts for one email from one address within `LOGIN_WINDOW_SECONDS`, further attempts get `429`.

### Organizer Event & Seat Controls
*   `GET /admin/home` - Retrieve events with real-time seat states (organizers see only their own). Optional query params: `q` (name/venue search), `venue`, `date_from`, `date_to` (YYYY-MM-DD), `upcoming=1`, `available=1` (hide sold-out), `sort=date|price|name`, `order=asc|desc`.
*   `POST /admin/add_lot` - Create a new event (`date` YYYY-MM-DD, times HH:MM; stored zero-padded).
*   `PUT /admin/edit_lot/<id>` - Modify event details.
*   `DELETE /admin/delete_lot/<id>` - Remove event (only if it has no confirmed bookings).

### User Bookings & Actions
*   `POST /user/book/<id>` - Confirm a booking for a specific event and seat.
*   `PUT /user/release/<id>` - Cancel an existing booking. Ticket holders can cancel only before the event starts; the event's organizer can cancel any time.
*   `GET /user/home` - Booking history (organizers: all bookings on their events). Optional `status=confirmed|cancelled` and `event_id`.
*   `GET /user/export_csv` - Write the caller's booking history to CSV (cells that a spreadsheet would run as formulas are prefixed with `'`).
*   `GET /user/export_csv/<file_name>` - Download completed CSV export.

---

## Tests

Run from the repository root:

```bash
pip install -r backend/requirements-dev.txt
python -m pytest
ruff check backend
```

CI (`.github/workflows/ci.yml`) runs the backend lint and tests on Python 3.13 and builds the frontend on every push and pull request; it needs no secrets.

The tests use a throwaway SQLite file (`EVENT_DB_PATH`). They cover event ownership, seat validation, double booking, who may cancel and when, seat-count limits, date/time normalisation, shrinking events without losing booking history, event search/filters, booking filters, case-insensitive emails, malformed request bodies, login rate limiting, `/health` and the CSV export.

## Configuration

Environment variables (see `backend/.env.example`; the app reads them from the environment, it does not load `.env` itself; blank or invalid values fall back to the default):

| Variable | Default | Purpose |
|---|---|---|
| `JWT_SECRET_KEY` | a fixed development key | Token signing key; set a long random value outside local use |
| `JWT_EXPIRES_HOURS` | `24` | Access token lifetime |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed frontend origins |
| `EVENT_DB_PATH` | `backend/data/event.db` | SQLite file |
| `SEED_ORGANIZER_EMAIL` / `SEED_ORGANIZER_PASSWORD` | `ORGANIZER@gmail.com` / `organizer` | Organizer account created when none exists |
| `LOGIN_MAX_FAILURES` / `LOGIN_WINDOW_SECONDS` | `5` / `900` | Failed-login limit |

## Interface

A box office with the house lights up: crimson (the curtain) for actions, gold (the usher's torch) for the seat you picked, and tickets shown as stubs with a tear-off seat code. Type is Bricolage Grotesque for headings, Instrument Sans for text and Space Mono for codes. Set `VITE_API_URL` if the API is not on `http://localhost:5000`, and `JWT_SECRET_KEY` for anything beyond local use.
