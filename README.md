# NexAttend — Red & Black Face Attendance System

A Flask attendance-management starter with an administrator portal, student registration, face-sample enrollment, face recognition, daily attendance, and CSV export.

## Features
- Administrator-only portal
- Register students with name, roll number, and mobile number
- Capture at least 3 face samples through the browser camera
- OpenCV LBPH face recognition
- Mark attendance as Present after a match
- Prevent duplicate attendance on the same date
- Daily attendance history and CSV export
- Delete student records and associated face samples

## Run locally
1. Install Python 3.10 or 3.11.
2. Create and activate a virtual environment.
3. Install dependencies: `pip install -r requirements.txt`
4. Generate an admin password hash:

   `python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('your-strong-password'))"`

5. Set environment variables `SECRET_KEY`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD_HASH` using your own values. Never commit secrets.
6. Run `python app.py` and open `http://127.0.0.1:5000`.

Camera access requires HTTPS in production (Render provides HTTPS) or localhost during local testing.

## Deploy to Render
1. Upload this project to a GitHub repository.
2. In Render choose **New → Blueprint** and connect the repository.
3. Render reads `render.yaml`.
4. In the service Environment settings, set `ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH`.
5. Deploy. The Blueprint mounts a persistent disk at `/var/data` for the SQLite database and face samples. Persistent disks may require a paid Render plan.

## Face recognition limitations
This starter uses OpenCV Haar face detection and LBPH recognition. Recognition accuracy depends on lighting, camera quality, pose, and sample quality. The threshold in `app.py` is a starting point, not a guarantee. Test carefully with consenting volunteers and never use the result as the sole basis for disciplinary, academic, or other high-impact decisions. Provide a manual attendance fallback.

## Biometric privacy and security
Face data is sensitive biometric information. Use this only with appropriate school authorization and informed student/parent or guardian consent, especially for minors. Explain the purpose, retention period, access controls, and deletion process. Do not collect real student data in a public demo. Keep the GitHub repository free of face photos, database files, exports, passwords, and secret keys. The `data/` directory is ignored by Git.

This is a starter project, not a certified biometric identity system. Get qualified review before using it with real students.
