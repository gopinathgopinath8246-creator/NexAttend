import base64
import csv
import os
import re
from datetime import date, datetime
from io import StringIO
from pathlib import Path

import cv2
import numpy as np
from flask import Flask, Response, flash, jsonify, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect, FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Length
from werkzeug.security import check_password_hash

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", str(ROOT / "data")))
FACE_DIR = DATA_DIR / "faces"
FACE_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "development-key-change-before-deploy")
db_path = os.environ.get("DB_PATH", str(DATA_DIR / "nexattend.db"))
Path(db_path).parent.mkdir(parents=True, exist_ok=True)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + db_path
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in as an administrator."


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    roll_no = db.Column(db.String(40), unique=True, nullable=False)
    mobile = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id", ondelete="CASCADE"), nullable=False)
    attendance_date = db.Column(db.Date, default=date.today, nullable=False)
    marked_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    student = db.relationship("Student", backref=db.backref("attendance_records", cascade="all, delete-orphan"))
    __table_args__ = (db.UniqueConstraint("student_id", "attendance_date", name="one_attendance_per_day"),)


class Admin(UserMixin):
    id = "admin"


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(max=80)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign in")


class StudentForm(FlaskForm):
    name = StringField("Student name", validators=[DataRequired(), Length(max=100)])
    roll_no = StringField("Roll number", validators=[DataRequired(), Length(max=40)])
    mobile = StringField("Mobile number", validators=[DataRequired(), Length(min=7, max=20)])
    submit = SubmitField("Register student")


@login_manager.user_loader
def load_user(user_id):
    return Admin() if user_id == "admin" else None


@app.context_processor
def common_values():
    return {"today": date.today()}


def face_detector():
    path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    return cv2.CascadeClassifier(path)


def decode_image(data_url):
    if not data_url or "," not in data_url:
        raise ValueError("No camera image was received.")
    encoded = data_url.split(",", 1)[1]
    raw = base64.b64decode(encoded, validate=True)
    arr = np.frombuffer(raw, dtype=np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("The camera image could not be read.")
    return image


def extract_face(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    detector = face_detector()
    faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(90, 90))
    if len(faces) == 0:
        raise ValueError("No face detected. Face the camera in good lighting and try again.")
    # Use the largest detected face; reject group captures to avoid ambiguous registration.
    if len(faces) > 1:
        raise ValueError("More than one face detected. Make sure only one person is in the frame.")
    x, y, w, h = faces[0]
    crop = gray[y:y+h, x:x+w]
    return cv2.resize(crop, (160, 160))


def save_face_samples(student_id, samples):
    if not isinstance(samples, list) or len(samples) < 3:
        raise ValueError("Please capture at least 3 face samples.")
    if len(samples) > 5:
        raise ValueError("Please submit no more than 5 face samples.")
    saved = []
    try:
        for index, data_url in enumerate(samples):
            image = decode_image(data_url)
            face = extract_face(image)
            filename = f"{student_id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}_{index}.png"
            path = FACE_DIR / filename
            if not cv2.imwrite(str(path), face):
                raise ValueError("Could not save the face sample.")
            saved.append(path)
    except Exception:
        for path in saved:
            path.unlink(missing_ok=True)
        raise


def build_recognizer():
    if not hasattr(cv2, "face") or not hasattr(cv2.face, "LBPHFaceRecognizer_create"):
        raise RuntimeError("OpenCV face module is unavailable. Install opencv-contrib-python-headless.")
    images, labels = [], []
    for path in FACE_DIR.glob("*.png"):
        match = re.match(r"(\d+)_", path.name)
        if not match:
            continue
        student_id = int(match.group(1))
        if db.session.get(Student, student_id) is None:
            continue
        image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if image is not None:
            images.append(cv2.resize(image, (160, 160)))
            labels.append(student_id)
    if not images:
        raise ValueError("No registered face samples are available yet.")
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(images, np.array(labels, dtype=np.int32))
    return recognizer


def remove_student_faces(student_id):
    for path in FACE_DIR.glob(f"{student_id}_*.png"):
        path.unlink(missing_ok=True)


@app.route("/")
@login_required
def dashboard():
    total_students = Student.query.count()
    present_today = Attendance.query.filter_by(attendance_date=date.today()).count()
    recent = Attendance.query.filter_by(attendance_date=date.today()).order_by(Attendance.marked_at.desc()).limit(10).all()
    return render_template("dashboard.html", total_students=total_students, present_today=present_today, recent=recent)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        username = os.environ.get("ADMIN_USERNAME", "")
        password_hash = os.environ.get("ADMIN_PASSWORD_HASH", "")
        if username and password_hash and form.username.data == username and check_password_hash(password_hash, form.password.data):
            login_user(Admin())
            return redirect(url_for("dashboard"))
        flash("Incorrect login details. Check the Render admin environment settings.", "error")
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/students", methods=["GET", "POST"])
@login_required
def students():
    form = StudentForm()
    if form.validate_on_submit():
        roll_no = form.roll_no.data.strip()
        mobile = form.mobile.data.strip()
        if not re.fullmatch(r"[0-9+() -]{7,20}", mobile):
            flash("Enter a valid mobile number.", "error")
        elif Student.query.filter_by(roll_no=roll_no).first():
            flash("That roll number is already registered.", "error")
        else:
            student = Student(name=form.name.data.strip(), roll_no=roll_no, mobile=mobile)
            db.session.add(student)
            db.session.commit()
            return redirect(url_for("register_face", student_id=student.id))
    all_students = Student.query.order_by(Student.roll_no.asc()).all()
    return render_template("students.html", form=form, students=all_students)


@app.route("/students/<int:student_id>/face", methods=["GET", "POST"])
@login_required
def register_face(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        flash("Student not found.", "error")
        return redirect(url_for("students"))
    if request.method == "POST":
        if not request.form.get("consent"):
            flash("Student/guardian consent is required before face registration.", "error")
            return redirect(url_for("register_face", student_id=student.id))
        try:
            import json
            samples = json.loads(request.form.get("samples", "[]"))
            save_face_samples(student.id, samples)
            flash("Face samples saved. The student can now use face attendance.", "success")
            return redirect(url_for("students"))
        except (ValueError, RuntimeError, TypeError) as exc:
            flash(str(exc), "error")
    return render_template("register_face.html", student=student)


@app.route("/attendance")
@login_required
def attendance():
    selected = request.args.get("date", date.today().isoformat())
    try:
        chosen_date = date.fromisoformat(selected)
    except ValueError:
        chosen_date = date.today()
    records = Attendance.query.filter_by(attendance_date=chosen_date).order_by(Attendance.marked_at.desc()).all()
    return render_template("attendance.html", records=records, chosen_date=chosen_date)


@app.route("/recognize", methods=["GET", "POST"])
@login_required
def recognize():
    if request.method == "POST":
        try:
            image = decode_image(request.form.get("frame", ""))
            face = extract_face(image)
            recognizer = build_recognizer()
            label, confidence = recognizer.predict(face)
            # LBPH confidence is a distance: lower is a closer match. Tune with real camera tests.
            if confidence > 65:
                return jsonify(ok=False, message="No confident match. Please try again or contact the administrator."), 200
            student = db.session.get(Student, int(label))
            if not student:
                return jsonify(ok=False, message="Recognized student record is unavailable."), 200
            existing = Attendance.query.filter_by(student_id=student.id, attendance_date=date.today()).first()
            if existing:
                return jsonify(ok=True, already=True, name=student.name, roll_no=student.roll_no, message="Attendance was already marked today.")
            record = Attendance(student_id=student.id, attendance_date=date.today())
            db.session.add(record)
            db.session.commit()
            return jsonify(ok=True, already=False, name=student.name, roll_no=student.roll_no, message="Face recognized. Attendance marked PRESENT.")
        except (ValueError, RuntimeError) as exc:
            return jsonify(ok=False, message=str(exc)), 400
        except Exception:
            app.logger.exception("Face recognition failed")
            return jsonify(ok=False, message="Recognition failed. Please try again."), 500
    return render_template("recognize.html")


@app.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id):
    student = db.session.get(Student, student_id)
    if student:
        remove_student_faces(student.id)
        db.session.delete(student)
        db.session.commit()
        flash("Student and associated attendance/face samples deleted.", "success")
    return redirect(url_for("students"))


@app.route("/export")
@login_required
def export_csv():
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Roll number", "Student name", "Mobile number", "Date", "Marked at", "Status"])
    records = Attendance.query.join(Student).order_by(Attendance.attendance_date.desc()).all()
    for record in records:
        writer.writerow([record.student.roll_no, record.student.name, record.student.mobile,
                         record.attendance_date.isoformat(), record.marked_at.isoformat(timespec="minutes"), "Present"])
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=nexattend-attendance.csv"})


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
