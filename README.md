# Student Result Management System (no database)
https://student-result-manager-72c9.onrender.com/
## Run
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export ADMIN_NAME=admin ADMIN_PASSWORD='choose-a-strong-one'
    export COLLEGE_NAME='Your College'
    SEED_PASSWORD='choose-8-plus' python app.py seed
    python app.py                    # http://127.0.0.1:5000

On Windows PowerShell use `$env:ADMIN_NAME="admin"` instead of `export`.

## Test accounts (created by seed)
- Students: "Student 1" to "Student 10", student1@example.com onwards, rolls 001-010
- Teacher: "Teacher One", teacher@example.com (department IT)
All use SEED_PASSWORD. Teachers who register themselves need admin approval.

## Storage
`storage/` holds students.json, teachers.json, marks.json, audit.log, secret.key
and PDFs under marksheets/<year>/<roll>/Semester_<n>/. Back up this whole folder.

## Rules
- Grade scale and CGPA exam: `SCALE` and `CGPA_EXAM` in app.py.
- A final result counts a student only when they have every paper published for
  that class and exam. Publish all papers before treating ranks as final.
- This is for local use. Before hosting, run behind HTTPS with a production
  server, set HTTPS=1, and add login rate limiting.

## Not built yet
Forgot password (email/OTP), bulk upload, teacher subject assignments (only
department is enforced), CSV export, automatic backups, deleting accounts,
charts and AI features.
