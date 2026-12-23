# Student Result Management System (no database)

## Run
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export ADMIN_NAME=admin ADMIN_PASSWORD='choose-a-strong-one'   # Windows PowerShell: $env:ADMIN_PASSWORD="..."
    export INSTITUTE="Your College Name"
    python app.py        # http://127.0.0.1:5000

## Test with 10 students
1. Register students 001 to 010 (same department, year 1, semester 1) and one teacher in that department.
2. Log in as admin and activate the teacher.
3. As teacher, pick year and semester, enter the Mathematics paper details, add marks and a PDF per student, publish.
4. Log in as two students: each sees only their own sheet. Opening the other's /sheet/<id> gives 404.

## Storage (storage/)
students.json, teachers.json, marks.json, audit.json (each with a .bak of the previous version), secret.key,
and marksheets/<year>/<roll>/Semester_<n>/<uuid>.pdf. Back up the whole folder.

## Configure
Departments and the grade/point scale are at the top of app.py. CGPA = sum(credits x point) / sum(credits).
A result is final once a student has every paper published for that department, year, semester and exam.

## Limits
Run as a single process (file locking is in-memory). Set HTTPS=1 behind HTTPS.
Bootstrap loads from a CDN. To move to a database later, replace load() and save().

## Not built yet
Forgot password/OTP, CSV export, charts, restore screen, per-subject teacher assignment, AI features.
