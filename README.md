# Event Seat Booking Backend

A backend application for managing event seat reservations with temporary seat holds, booking confirmation, cancellation, and automatic expiry.

**Live Application:** https://seat-booking-c1em.onrender.com

**GitHub Repository:** https://github.com/shaiksadaqunnisa2005/event-seat-booking

## About the Project

The Event Seat Booking Backend manages event reservations while preventing users from booking more seats than an event can accommodate.

Users can register, log in, create events, check seat availability, temporarily hold seats, and confirm their bookings.

The application uses PostgreSQL transactions and database row locking to handle simultaneous booking requests safely.

## Features

- User registration and login.
- Event creation and management.
- Event details and seat availability.
- Temporary seat holds with expiry.
- Booking confirmation using idempotency keys.
- Booking cancellation.
- Automatic expiry of temporary holds.
- My Bookings endpoint for authenticated users.
- Database constraints and indexes.
- Concurrent booking protection.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | REST API development |
| SQLAlchemy | Database operations |
| PostgreSQL | Relational database |
| Flask-Migrate | Database migrations |
| Pytest | Automated testing |
| Git and GitHub | Version control |
| Render | Application deployment |

## Project Structure

```text
event-booking/
|
|-- app/
|   |-- models/
|   |-- routes/
|   |-- services/
|   |-- static/
|   |-- templates/
|
|-- migrations/
|-- scripts/
|   |-- check_schema.py
|
|-- tests/
|-- .env.example
|-- .gitignore
|-- DEPLOY.md
|-- PROMPTS.md
|-- render.yaml
|-- requirements.txt
|-- wsgi.py
```

## Running the Project Locally

### 1. Clone the repository

```bash
git clone https://github.com/shaiksadaqunnisa2005/event-seat-booking.git
cd event-seat-booking
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Copy `.env.example` to `.env` and update the database connection string and secret key with your own local values.

Never commit your real `.env` file or expose database credentials.

### 6. Run database migrations

```bash
flask db upgrade
```

### 7. Start the application

```bash
flask run
```

The application will be available locally at:

`http://127.0.0.1:5000`

## API Functionality

The backend provides endpoints for:

- **Authentication:** Registration, login, and logout.
- **Events:** Creating and viewing events.
- **Seat Holds:** Temporarily reserving available seats.
- **Confirmation:** Confirming a hold into a booking.
- **Cancellation:** Cancelling an existing booking.
- **My Bookings:** Viewing the authenticated user's booking information.
- **Health Check:** Checking application health.

For exact request formats and response structures, refer to the application routes and tests.

## Concurrency and Data Integrity

An important part of this project is preventing overselling when multiple users request seats simultaneously.

The application uses database row locking and transactions to protect seat availability.

Concurrency tests were performed using real threads and PostgreSQL.

Some observed results:

- 100 simultaneous requests for 10 seats resulted in 10 successful requests and 90 rejected requests.
- Requests for 225 seats when capacity was 50 allocated only 50 seats.
- 20 simultaneous confirmation requests with the same idempotency key produced one new confirmation and 19 replays.
- A deliberately unsafe negative-control test demonstrated overselling when the row lock was removed.

## Testing

Run the complete test suite using:

```bash
pytest -v
```

The completed local test suite reported:

**101 tests passed.**

The database schema verification script can be run using:

```powershell
.\venv\Scripts\python.exe scripts/check_schema.py
```

**Result:** 13/13 schema checks passed.

## Live Deployment

The application is deployed on Render.

- **Live URL:** https://seat-booking-c1em.onrender.com
- **Health Endpoint:** https://seat-booking-c1em.onrender.com/health

The health endpoint was tested successfully and returned:

```json
{
  "status": "ok"
}
```

Note: The free Render service may sleep after inactivity, so the first request can take longer to respond.

## Documentation

- `DEPLOY.md` - Deployment instructions.
- `PROMPTS.md` - AI usage and development log.

## Author

**Shaik Sadaqunnisa**

B.Tech - Artificial Intelligence and Data Science

GitHub: https://github.com/shaiksadaqunnisa2005

LinkedIn: https://www.linkedin.com/in/shaik-sadaqunnisa-6944a5358/

---

Developed as part of the **Snovasys Fresher Hiring Challenge 2026**.