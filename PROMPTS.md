# AI Usage and Development Log

**Project:** SeatWise — Event Seat Booking System
**Challenge:** Snovasys Fresher Hiring Challenge 2026
**Developer:** Shaik Sadaqunnisa
**Development period covered:** 26 November – 1 December 2026
**AI tools used:** ChatGPT and Claude

---

---

## 1. Project Understanding and Initial Architecture

**Date:** 26 November 2026

**Prompt summary:**

I asked the AI to help me understand the event seat booking backend problem and plan a beginner-friendly implementation using Python, Flask, SQLAlchemy and PostgreSQL.

I wanted the system to support user authentication, event creation, seat availability, temporary seat holds, booking confirmation, cancellation and automatic expiry.

**AI assistance:**

The AI helped break the project into smaller development steps, suggested a database structure and explained the basic backend architecture.

**My contribution and verification:**

I followed the implementation step by step, ran the application locally and checked the database tables using PostgreSQL tools.

**Result:**

The initial project structure and database setup were completed.

**Commit:** `caa68c9`

---

## 2. User Authentication

**Date:** 26 November 2026

**Prompt summary:**

I asked the AI to implement user registration, login, logout and authentication validation. I also wanted appropriate error handling and protection against unauthorised requests.

**AI assistance:**

The AI helped implement authentication routes, password handling, login sessions, validation and CSRF protection.

**Issue encountered:**

The AI initially miscounted the expected number of tests. The actual test result was different from the count it predicted.

**My contribution and verification:**

I ran the tests locally and used the actual test output instead of relying on the predicted count.

**Result:**

Authentication functionality was implemented and verified.

**Tests:** 26 passed.

**Commit:** `d513f02`

---

## 3. Fixing a Login-State Leakage Bug

**Date:** 27 November 2026

**Prompt summary:**

I asked the AI to investigate why an unauthenticated user could receive an unexpected successful response from a protected event-management endpoint.

**AI assistance:**

The AI suggested checking the Flask login state and test-client behaviour.

**Problem with the initial suggestion:**

An initial attempt using a separate anonymous test client with `use_cookies=False` did not fix the issue.

**What I investigated:**

The actual problem involved Flask's cached current-user state on `g` being shared in the test setup.

I investigated the test behaviour and identified that the cached user needed to be cleared appropriately between requests.

**Correction:**

The test setup was corrected to clear the cached login user for each request. A regression test was also added to prevent the same issue from returning.

**Result:**

The authentication leakage issue was fixed and the regression test passed.

**Tests:** 41 passed after the relevant fixes.

**Commits:** `f5addcb`, `27a96fc`

---

## 4. Implementing Seat Holds and Expiry

**Date:** 28 November 2026

**Prompt summary:**

I asked the AI to implement a temporary seat-holding system where users can hold between one and multiple seats for a limited period.

The system should prevent two users from successfully holding the same remaining seats.

**AI assistance:**

The AI helped implement:
- Seat hold creation.
- Hold expiry using a time limit.
- Database row locking.
- Database-clock-based expiry checks.
- Validation of requested seat quantities.
- Releasing expired holds.

**My contribution and verification:**

I ran the test suite and checked the behaviour of holds, expiry and seat availability.

**Result:**

Seat holds and expiry functionality were implemented and tested.

**Tests:** 60 passed.

**Commit:** `142b0d0`

---

## 5. Booking Confirmation and Cancellation

**Date:** 28 November 2026

**Prompt summary:**

I asked the AI to implement booking confirmation and cancellation.

I specifically wanted confirmation to support an idempotency key so that repeating the same confirmation request would not create duplicate bookings.

I also wanted users to be restricted to their own bookings.

**AI assistance:**

The AI helped implement:
- Booking confirmation.
- Idempotency-key validation.
- Booking cancellation.
- Ownership checks.
- Appropriate API responses.
- Database-level uniqueness protections.

**My contribution and verification:**

I ran the tests and checked confirmation, cancellation, duplicate requests and ownership-related cases.

**Result:**

Confirmation and cancellation functionality was implemented.

**Tests:** 83 passed.

**Commit:** `9cf9088`

---

## 6. Handling Invalid Large IDs and HTTP Method Behaviour

**Date:** 28 November 2026

**Prompt summary:**

I asked the AI to investigate unexpected HTTP responses when invalid or excessively large IDs were supplied to API routes using different HTTP methods.

**AI assistance:**

The AI initially suggested a custom URL converter to validate large numeric IDs.

**Problem encountered:**

The custom converter did not behave as expected for every HTTP method. Some DELETE and PATCH requests returned `405 Method Not Allowed` instead of the expected `404 Not Found`.

A simplified test had not reproduced the complete routing behaviour.

**My contribution and correction:**

I tested the different HTTP methods and investigated the routing behaviour.

The validation approach was changed to perform the required ID validation before the relevant route handling.

I also discovered that one test terminal was using files that had not received the latest fix. I checked the actual file contents, corrected the project files and reran the tests.

**Result:**

The invalid-ID handling issue was corrected and the tests passed.

---

## 7. Expiry Sweeper and My Bookings Endpoint

**Date:** 28 November 2026

**Prompt summary:**

I asked the AI to implement an expiry sweeper and an authenticated My Bookings endpoint.

The expiry process should release expired holds, and users should be able to view only their own bookings and holds.

**AI assistance:**

The AI helped implement:
- Expired-hold processing.
- A sweeper script.
- My Bookings API functionality.
- User-specific booking retrieval.
- Tests for expiry and booking ownership.

**My contribution and verification:**

I ran the test suite and checked the endpoint and expiry behaviour.

**Result:**

The expiry sweeper and My Bookings functionality were completed.

**Tests:** 92 passed.

**Commit:** `fa263a2`

---

## 8. Real-Thread Concurrency Testing

**Date:** 28 November 2026 – 1 December 2026

**Prompt summary:**

I asked the AI to help test whether the application could handle simultaneous booking requests without exceeding an event's capacity.

I wanted real PostgreSQL and multiple threads to test the database-level concurrency behaviour.

**AI assistance:**

The AI helped develop concurrency tests using real threads and database transactions.

The tests covered:
- Multiple users requesting seats simultaneously.
- Last-seat booking races.
- Requests exceeding event capacity.
- Simultaneous confirmation requests.
- Confirmation and cancellation races.

**Issue encountered:**

The first negative-control test was not strong enough because it showed only 11 seats held for an event with a capacity of 10.

**What I changed:**

I improved the test by using `Barrier(20)` so that all 20 threads could reach the same point after reading the available seat count. I also added a small database delay in the test to make the race condition easier to reproduce.

**My contribution and verification:**

I ran the test again with and without the database row lock and checked the results.

- With the lock, only 10 seats were held for a capacity of 10.
- Without the lock, 20 seats were held for a capacity of 10.

This helped me understand how database row locking prevents multiple users from booking the same available seats at the same time.

**Observed results:**

1. 100 simultaneous hold requests for an event with 10 seats:
   - 10 successful requests (`201`).
   - 90 rejected requests (`409`).

2. Last-seat tests:
   - Each round had 9 rejected requests and 1 successful request.

3. Requests for 225 seats when event capacity was 50:
   - Only 50 seats were allocated.

4. 20 simultaneous confirmations using the same idempotency key:
   - 1 new confirmation (`201`).
   - 19 successful replays (`200`).

5. Confirmation-versus-cancellation races:
   - Only one operation won for each tested hold.

6. Negative-control experiment:
   - With the lock, 10 requests succeeded for capacity 10.
   - Without the lock, 20 requests succeeded for capacity 10 in the deliberately unsafe test.

**Result:**

The concurrency tests demonstrated why database locking is necessary to prevent overselling.

**Tests:** 7 focused concurrency tests passed in 33.40 seconds.

**Commits:** `ef63b89`, `5b3189f`

---

## 9. Duplicate Confirmation and Booking Race Verification

**Date:** 1 December 2026

**Prompt summary:**

I asked the AI to help verify that repeated confirmation requests using the same idempotency key would not create duplicate bookings, even when multiple requests arrived simultaneously.

I also wanted to test confirmation and cancellation happening at nearly the same time.

**AI assistance:**

The AI helped strengthen the concurrent confirmation tests and verify the expected HTTP response behaviour.

**My contribution and verification:**

I executed the focused concurrency test suite against PostgreSQL.

**Observed results:**

- 20 simultaneous confirmation requests using the same key produced one new confirmation and 19 replays.
- Confirmation and cancellation races were tested.
- Only one operation succeeded for each competing hold.

**Result:**

The latest focused concurrency run passed all 7 tests.

**Commit:** `5b3189f`

---

## 10. Database Schema Verification

**Date:** 1 December 2026

**Prompt summary:**

I asked for help verifying that the actual PostgreSQL database contained the required constraints, unique indexes and performance-related indexes.

**AI assistance:**

The AI helped prepare a schema verification script.

**My contribution and verification:**

I extracted the script into the project and executed it using the project's Python virtual environment.

Command used:

```powershell
.\venv\Scripts\python.exe scripts\check_schema.py
```

**Observed result:**

All 13 schema checks passed, including:

- Positive event capacity.
- Positive hold quantity.
- Valid hold expiry.
- Valid hold status.
- Positive booking quantity.
- Valid booking status.
- Unique idempotency key per user.
- Unique booking per hold.
- Unique booking reference.
- Case-insensitive unique user email index.
- Hold lookup index.
- Booking lookup index.

**Result:**

13/13 database schema checks passed.

---

## 11. Deployment Preparation and Live Deployment

**Date:** 30 November – 1 December 2026

**Prompt summary:**

I asked the AI to help prepare the backend for deployment so that it could be accessed through a public URL.

**AI assistance:**

The AI helped prepare:
- A Render blueprint file.
- A deployment guide.
- A basic landing page.
- A health-check endpoint.
- Deployment-related tests.

**My contribution and verification:**

I checked the local application, ran the complete test suite and deployed the application using Render.

I also opened the deployed URL and tested the API using PowerShell.

**Observed result:**

- Deployment preparation was committed.
- The project was pushed to GitHub.
- The full test suite passed with 101 tests.
- The application was successfully deployed on Render.
- The live health-check endpoint returned a successful response.
- The live booking, confirmation and cancellation flows were tested.

**Commit:** `5b3189f`

**Deployment status:** Completed. Live verification was successful.

---

## 12. Overall AI Usage and My Learning

During this project, I used both ChatGPT and Claude as development assistants.

I did not blindly accept every AI-generated suggestion. I ran commands, checked error messages, investigated unexpected behaviour and verified the implementation using tests.

Some AI suggestions were incomplete or did not work in the actual environment. Examples included the initial login-state fix, the URL-converter approach and the first weaker concurrency test.

I used the actual test results to identify problems and make corrections.

Through this project, I learned about:

- Flask application structure.
- REST API development.
- User authentication.
- PostgreSQL and SQLAlchemy.
- Database transactions and row locking.
- Temporary seat holds and expiry.
- Idempotency and duplicate-request prevention.
- Booking cancellation.
- Real-thread concurrency testing.
- Database constraints and indexes.
- Git and GitHub.
- Deployment using Render.

**Important:** AI was used as an assistant for explanations, coding suggestions and debugging. I performed the local commands and checked the results myself.

---

## Final Development Status (1 December 2026)

| Area | Status |
|---|---|
| Project setup | Completed |
| Authentication | Completed |
| Event management | Completed |
| Seat holds | Completed |
| Booking confirmation | Completed |
| Cancellation | Completed |
| Expiry sweeper | Completed |
| My Bookings | Completed |
| Concurrency testing | Completed |
| Database schema checks | Passed |
| Full test suite | 113 passed |
| GitHub push | Completed |
| Render deployment | Completed |
| Live URL verification | Completed |
| Final documentation review | Pending |
| Challenge submission | Pending |

**Note:** The application has been deployed and its main functionality has been tested on the live URL. Final documentation review and challenge submission are still pending.

---

## Live Deployment Verification (1 December 2026)

**Hosting:** Render  
**Live API URL:** https://seat-booking-c1em.onrender.com

### Verified live functionality

- `/health` returned `{"status":"ok"}`, confirming application and database connectivity.
- `/` displayed the API landing page.
- `/api/events` listed events.
- Created a test organiser account and a test event with capacity 10.
- Created temporary seat holds successfully.
- Confirmed a 2-seat booking successfully.
- Repeated confirmation with the same idempotency key returned the original booking (`replayed: true`).
- Cancelled the booking successfully.
- Verified that cancellation restored all 10 seats.
- `/api/me/bookings` correctly displayed the cancelled booking and 3 expired holds.

### Final live inventory

- Capacity: 10
- Booked seats: 0
- Held seats: 0
- Available seats: 10

These checks verified the main booking, confirmation, idempotency, cancellation, expiry and My Bookings flows on the deployed application.

The test event and account were created only for verification.
---

## 13. Full-Stack Frontend Integration and Final Application Verification

**Date:** 1 December 2026

**Project:** SeatWise — Event Seat Booking System

### Prompt summary

I asked the AI to help integrate a responsive frontend with the existing Flask and PostgreSQL booking backend.

I wanted users to interact with the booking system through a website instead of having to send API requests manually.

### AI assistance

The AI helped with frontend integration and the following functionality:

- Responsive SeatWise landing page.
- Events listing and event details.
- User registration, login and logout.
- Event creation.
- Live seat availability.
- Temporary seat holds with a two-minute countdown.
- Booking confirmation and hold release.
- My Bookings page.
- Booking details and cancellation.
- Frontend and backend API integration.

### My contribution and verification

I followed the integration steps, checked the frontend locally, ran the test suite and verified the deployed website.

I also tested the website using a mobile browser.

### Final test results

- Full automated test suite: **113 passed**.
- Database schema verification: **13/13 checks passed**.
- Previous concurrency tests continued to demonstrate that database locking prevents overselling.
- Frontend and backend integration was verified.

### Live website verification

**Hosting:** Render

**Live website:** https://seat-booking-c1em.onrender.com

I tested the following user journey on the deployed website:

1. Opened the SeatWise homepage.
2. Viewed the available events.
3. Opened the event details page.
4. Registered a test account and logged in.
5. Checked the available seat count.
6. Successfully placed a temporary hold on one seat.
7. Confirmed the booking.
8. Received booking reference `BK-3F4ABA3B9E`.
9. Opened My Bookings and verified the confirmed booking.

The live booking showed one confirmed seat, zero active holds and a successful booking status.

The homepage, event details, registration, login, seat holding, confirmation and My Bookings pages were checked without errors.

### GitHub updates

- Frontend integration: `dca4f80`
- README update: `8829806`
- Final README formatting: `fbe3e4b`

All these commits were pushed to the public GitHub repository.

### Result

The project was extended from a backend-only booking API into a complete full-stack event seat booking application.

The deployed website supports the main user booking journey, and the automated tests and database verification checks passed.

The final challenge submission and its documentation review remain separate completion tasks.