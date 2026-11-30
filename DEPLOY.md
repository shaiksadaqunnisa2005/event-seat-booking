# Deploying to Render (free tier, no credit card)

## Before you start
1. All tests pass locally (`pytest -v`).
2. `git status` is clean and everything is pushed to your **private** GitHub repo.
3. The `migrations/` folder (with a file inside `migrations/versions/`) is committed.
4. `.env` is NOT committed (it is in `.gitignore`).

## Steps
1. Go to https://render.com and sign up with **GitHub**.
2. Click **New +** then **Blueprint**.
3. Connect your GitHub account when asked. Allow access to the repository (private repos need this).
4. Pick the repository. Render reads `render.yaml` and shows one **web service** and one **database**.
5. Click **Apply**. The first build takes a few minutes. Watch the **Logs** tab.
6. When it says "Live", open the service URL, for example `https://seat-booking-xxxx.onrender.com`.
7. Check `https://<your-url>/health`. You must see `{"status":"ok"}`.

If Render asks for a card for the Blueprint, create the two pieces by hand instead:
- **New + > PostgreSQL**, plan **Free**, then copy its **Internal Database URL**.
- **New + > Web Service**, same repo, runtime **Python**, plan **Free**,
  Build command `pip install -r requirements.txt`,
  Start command `flask db upgrade && gunicorn wsgi:app --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT`,
  and these environment variables: `FLASK_APP=wsgi.py`, `FLASK_ENV=production`, `SECRET_KEY=<long random text>`,
  `DATABASE_URL=<the Internal Database URL>`, `PYTHON_VERSION=3.13.5`.

## Free-tier facts you must know
- The web service **sleeps after 15 minutes without traffic**; the first request afterwards takes about a minute.
  Open the link yourself a few minutes before any demo or submission.
- The free PostgreSQL database **expires 30 days after it is created** (14 days grace, then deleted) and has no backups.
  Plan: create it close to submission. To renew, delete the old database, create a new free one, redeploy
  (migrations rebuild every table automatically), and re-run the demo-data script.
- No free background workers or cron jobs exist, so expiry cleanup runs as a thread inside the web process.
  Seat expiry stays correct even while the service sleeps, because expired holds are ignored on every read.

## After the deadline
Make the GitHub repository **public** (Settings > Danger Zone > Change visibility) only AFTER 5 December 2026, 12:00 AM IST.
