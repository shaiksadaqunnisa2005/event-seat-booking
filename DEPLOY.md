# Deploying to Render (Free Tier)

## Before You Start

1. All tests pass locally (`pytest -v`).
2. All required project files are pushed to your **public GitHub repository**.
3. The `migrations/` folder, including a file inside `migrations/versions/`, is committed.
4. `.env` is NOT committed (it is included in `.gitignore`).
5. `.env.example` contains only placeholder values, never real credentials.

## Deployment Steps

1. Go to https://render.com and sign up using GitHub.
2. Click **New +** and select **Blueprint**.
3. Connect your GitHub account if prompted and grant access to the repository.
4. Select the `event-seat-booking` repository. Render reads `render.yaml` and displays one web service and one database.
5. Click **Apply**. The first build takes a few minutes. Monitor the **Logs** tab.
6. When the service status becomes **Live**, open its URL. Example: `https://seat-booking-xxxx.onrender.com`.
7. Check the health endpoint: `https://<your-url>/health`. It should return:

```json
{"status":"ok"}
```

## Manual Deployment (If Blueprint Setup Is Unavailable)

If Render asks for a payment card or Blueprint setup does not work, you can create the resources manually:

- **PostgreSQL:** Select **New + > PostgreSQL**, choose the Free plan, and copy the Internal Database URL.
- **Web Service:** Select **New + > Web Service**, connect the same GitHub repository, choose Python and the Free plan.

Use these commands:

**Build command:**
```bash
pip install -r requirements.txt
```

**Start command:**
```bash
flask db upgrade && gunicorn wsgi:app --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT
```

Configure these environment variables:

```text
FLASK_APP=wsgi.py
FLASK_ENV=production
SECRET_KEY=<long-random-secret>
DATABASE_URL=<the-Internal-Database-URL>
PYTHON_VERSION=3.13.5
```

Never publish your actual secret key or database credentials.

## Free-Tier Facts

- The free web service sleeps after 15 minutes without traffic. The first request after sleeping may take about a minute.
- Open the live URL a few minutes before a demo or submission to allow the service to wake up.
- The free PostgreSQL database expires 30 days after creation, with a 14-day grace period before deletion. Free databases do not include backups.
- If the database expires, create a new database, update the connection details, redeploy, and restore or recreate the required data. Do not assume old database records will be recovered.
- Free background workers and cron jobs are unavailable. The expiry sweeper runs inside the web process.
- Expired holds are ignored during reads, so seat availability remains correct even if the service was sleeping.

## GitHub Repository Visibility

The GitHub repository is public for the Snovasys challenge submission.

**Repository:** https://github.com/shaiksadaqunnisa2005/event-seat-booking

Before submission, verify that:
- The repository is accessible without logging in.
- `.env` is not committed.
- No real database credentials, passwords, or secret keys are present in tracked files.

## Live Deployment

**Application URL:** https://seat-booking-c1em.onrender.com

**Health endpoint:** https://seat-booking-c1em.onrender.com/health

Expected health response:

```json
{"status":"ok"}
```