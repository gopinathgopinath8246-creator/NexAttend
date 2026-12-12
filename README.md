# NexAttend

A simple Python Flask attendance dashboard. It supports administrator sign-in, student registration, daily attendance marking, duplicate prevention for the same day, and CSV export.

## Features

- Admin-only dashboard
- Add students using a unique roll number
- Mark a student present for today
- Prevent duplicate attendance for the same student on the same date
- Export attendance records as CSV
- SQLite database

## Run locally

1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Create and activate a virtual environment.
4. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

5. Set environment variables. Generate a password hash with:

   ```bash
   python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('choose-a-strong-password'))"
   ```

   Set `SECRET_KEY`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD_HASH` in your terminal environment. Do not commit real secrets or `.env` files.

6. Start the app:

   ```bash
   python app.py
   ```

7. Visit http://127.0.0.1:5000 and sign in.

## Deploy on Render

1. Push this folder to a GitHub repository.
2. In Render, choose **New + → Blueprint** and connect the repository.
3. Render reads `render.yaml` and creates the web service and persistent disk.
4. In the Render service environment settings, set:
   - `ADMIN_USERNAME`: your chosen admin username
   - `ADMIN_PASSWORD_HASH`: output from the password-hash command above
5. Deploy and open the generated URL.

The included Render Blueprint requests a 1 GB persistent disk at `/var/data`. Persistent disks may require a paid Render plan. Without persistent storage, SQLite data on a typical web service can be lost when the service is replaced or redeployed.

## Important privacy and security notes

- Use fictional sample records while testing.
- Only enter student information when you have permission and a valid reason.
- Keep the service private to authorized staff; do not publish attendance exports.
- Never commit passwords, secret keys, database files, or real student records.
- This starter uses a single administrator account configured through environment variables. It is not a full school information system.
- The attendance page marks attendance for the current date. The date selector is for viewing existing records.

## Project structure

```text
NexAttend/
├── app.py
├── requirements.txt
├── Procfile
├── render.yaml
├── .gitignore
├── .env.example
├── README.md
├── templates/
└── static/
```
