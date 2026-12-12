import csv
import os
from datetime import date
from io import StringIO
from pathlib import Path

from flask import Flask, Response, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Length
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "local-development-only-change-this")
db_path = os.environ.get("DB_PATH", str(Path(app.instance_path) / "nexattend.db"))
Path(db_path).parent.mkdir(parents=True, exist_ok=True)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + db_path
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to continue."


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    roll_no = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id"), nullable=False)
    attendance_date = db.Column(db.Date, nullable=False, default=date.today)
    student = db.relationship("Student", backref="attendance_records")
    __table_args__ = (db.UniqueConstraint("student_id", "attendance_date", name="unique_student_day"),)


class Admin(UserMixin):
    id = "admin"


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(max=80)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign in")


class StudentForm(FlaskForm):
    roll_no = StringField("Roll number", validators=[DataRequired(), Length(max=40)])
    name = StringField("Student name", validators=[DataRequired(), Length(max=100)])
    submit = SubmitField("Add student")


class AttendanceForm(FlaskForm):
    submit = SubmitField("Mark present")


@login_manager.user_loader
def load_user(user_id):
    return Admin() if user_id == "admin" else None


@app.context_processor
def inject_today():
    return {"today": date.today()}


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        expected_user = os.environ.get("ADMIN_USERNAME")
        expected_hash = os.environ.get("ADMIN_PASSWORD_HASH")
        password = form.password.data
        if expected_user and expected_hash and form.username.data == expected_user and check_password_hash(expected_hash, password):
            login_user(Admin())
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Sign-in details are incorrect or admin settings are missing.", "error")
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    total_students = Student.query.count()
    present_today = Attendance.query.filter_by(attendance_date=date.today()).count()
    recent = Attendance.query.filter_by(attendance_date=date.today()).order_by(Attendance.id.desc()).limit(8).all()
    return render_template("dashboard.html", total_students=total_students, present_today=present_today, recent=recent)


@app.route("/students", methods=["GET", "POST"])
@login_required
def students():
    form = StudentForm()
    if form.validate_on_submit():
        roll_no = form.roll_no.data.strip()
        name = form.name.data.strip()
        if Student.query.filter_by(roll_no=roll_no).first():
            flash("That roll number already exists.", "error")
        else:
            db.session.add(Student(roll_no=roll_no, name=name))
            db.session.commit()
            flash("Student added.", "success")
            return redirect(url_for("students"))
    all_students = Student.query.order_by(Student.roll_no.asc()).all()
    return render_template("students.html", form=form, students=all_students)


@app.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    form = AttendanceForm()
    selected_date = request.args.get("date", date.today().isoformat())
    try:
        chosen_date = date.fromisoformat(selected_date)
    except ValueError:
        chosen_date = date.today()
    all_students = Student.query.order_by(Student.roll_no.asc()).all()
    present_ids = {
        record.student_id for record in Attendance.query.filter_by(attendance_date=chosen_date).all()
    }
    if form.validate_on_submit():
        student_id = request.form.get("student_id", type=int)
        student = db.session.get(Student, student_id) if student_id else None
        if not student:
            flash("Please select a valid student.", "error")
        elif Attendance.query.filter_by(student_id=student.id, attendance_date=date.today()).first():
            flash("Attendance is already marked for this student today.", "error")
        else:
            db.session.add(Attendance(student_id=student.id, attendance_date=date.today()))
            db.session.commit()
            flash(f"Attendance marked for {student.name}.", "success")
        return redirect(url_for("attendance"))
    return render_template("attendance.html", students=all_students, present_ids=present_ids, form=form, chosen_date=chosen_date)


@app.route("/export")
@login_required
def export_csv():
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Roll number", "Student name", "Attendance date"])
    records = Attendance.query.join(Student).order_by(Attendance.attendance_date.desc(), Student.roll_no.asc()).all()
    for record in records:
        writer.writerow([record.student.roll_no, record.student.name, record.attendance_date.isoformat()])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=nexattend-attendance.csv"},
    )


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
