# SeatWise — Event Seat Booking System

A full-stack event seat booking application built with Flask, PostgreSQL, and JavaScript. SeatWise supports temporary seat reservations, concurrency-safe booking confirmation, automatic hold expiry, and personalized booking management.

- **Live Website:** https://seat-booking-c1em.onrender.com
- **GitHub Repository:** https://github.com/shaiksadaqunnisa2005/event-seat-booking
- **Health Check:** https://seat-booking-c1em.onrender.com/health

---

## Overview

SeatWise allows users to browse events, register and log in, temporarily hold seats, confirm bookings, and manage their reservations.

The application uses PostgreSQL transactions and database row locking to prevent overselling when multiple users attempt to reserve the same event capacity.

Temporary holds expire after two minutes. Booking confirmation supports idempotency, so retrying a request does not create duplicate bookings.

Seats are allocated by quantity; individual numbered seats are not assigned.

## Features

### Frontend
- Responsive landing page and event listing.
- User registration and login.
- Create and browse events.
- View event details and live seat availability.
- Hold between 1 and 6 seats.
- Visible countdown for temporary holds.
- Confirm or release active holds.
- View personal bookings and booking status.
- View booking details and cancel confirmed bookings.
- Login protection for user-specific pages.

### Backend
- Flask application with REST API endpoints.
- User authentication and authorization.
- Event creation and capacity management.
- Temporary seat holds with expiry.
- Transaction-safe seat allocation.
- Database row locking to prevent overselling.
- Idempotent booking confirmation.
- Booking cancellation and seat release.
- Automatic expiry handling.
- User-specific booking access.

### Data Integrity
- Database constraints for valid quantities and statuses.
- Unique user email enforcement.
- Unique booking references.
- Unique booking per hold.
- Indexed queries for event availability and booking lookups.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript, Jinja2 |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Flask-Migrate |
| Testing | Pytest |
| Version Control | Git, GitHub |
| Deployment | Render |

## Project Structure

```text
event-booking/
│
├── app/
│   ├── __init__.py
│   ├── errors.py
│   ├── models/
│   ├── routes/
│   │   └── pages.py
│   ├── services/
│   ├── static/
│   │   ├── css/
│   │   └── js/
│   └── templates/
│
├── migrations/
├── scripts/
│   └── check_schema.py
├── tests/
├── config.py
├── requirements.txt
├── .env.example
├── PROMPTS.md
├── DEPLOY.md
└── README.md
```

## How the Booking System Works

1. **Browse:** Users view available events and their seat availability.
2. **Hold:** A signed-in user temporarily reserves a requested quantity of seats.
3. **Countdown:** The hold remains active for two minutes.
4. **Confirm:** The user confirms the hold before expiry.
5. **Idempotency:** Repeated confirmation requests with the same idempotency key return the same booking.
6. **Release:** Users can release holds or cancel confirmed bookings.
7. **Expiry:** Expired holds stop counting against available capacity.

The database manages concurrent reservations to ensure that event capacity is never exceeded.

## Concurrency and Reliability Testing

The project includes concurrency tests to verify safe seat allocation and booking confirmation.

Verified scenarios include:

- 100 simultaneous hold attempts for 10 available seats: 10 successful holds and 90 rejected attempts.
- Repeated last-seat concurrency tests: only one request successfully reserves the final seat.
- Requesting 225 seats for an event with capacity 50: allocation is limited to 50.
- 20 simultaneous confirmations using the same idempotency key: one booking is created and subsequent requests return the existing booking.
- Confirmation and cancellation race testing.
- A lock-free negative control demonstrated why database locking is necessary to prevent overselling.

## Database Schema Verification

The database verification script checks important constraints and indexes.

**Result: 13/13 schema checks passed locally.**

Run the verification script using:

```powershell
.\venv\Scripts\python.exe scripts/check_schema.py
```

## Testing

The project has **113 passing automated tests** after frontend integration.

Run the test suite using:

```powershell
.\venv\Scripts\python.exe -m pytest -q
```

The frontend was also manually tested locally for:

- Registration and login.
- Event creation.
- Temporary seat holds and countdown.
- Booking confirmation.
- My Bookings.
- Booking cancellation.
- Hold expiry and seat release.
- Login protection.

The deployed Render application was also manually tested for event browsing, registration, temporary holds, booking confirmation, and My Bookings.

## Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/shaiksadaqunnisa2005/event-seat-booking.git
cd event-seat-booking
```

### 2. Create a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` and configure the required database connection and application settings for your local environment.

Do not commit your `.env` file or expose database credentials.

### 5. Apply database migrations

```bash
flask --app app db upgrade
```

### 6. Start the application

```bash
flask --app app run --debug
```

Open the application at:

http://127.0.0.1:5000

A PostgreSQL database configured for the application is required.

## Deployment

The application is deployed on Render.

- **Live Application:** https://seat-booking-c1em.onrender.com
- **Health Endpoint:** https://seat-booking-c1em.onrender.com/health
- **Deployment Branch:** `main`

The Render free instance may spin down after inactivity, so the first request can take longer to respond.

## Documentation

- `PROMPTS.md` — AI development prompts and development notes.
- `DEPLOY.md` — Deployment instructions.
- `scripts/check_schema.py` — Database constraint and index verification.

## Author

**Shaik Sadaqunnisa**

B.Tech — Artificial Intelligence and Data Science

- **GitHub:** https://github.com/shaiksadaqunnisa2005
- **LinkedIn:** https://www.linkedin.com/in/shaik-sadaqunnisa-6944a5358/

---

**SeatWise — Every seat sold exactly once.**