import io, json, os, re, secrets, sys, threading, uuid
from datetime import datetime
from functools import wraps
from pathlib import Path
from flask import Flask, abort, flash, g, redirect, render_template, request, send_file, session, url_for
from jinja2 import DictLoader
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table
from werkzeug.security import check_password_hash, generate_password_hash
from pages import PAGES

ROOT = Path(__file__).parent / "storage"
ROOT.mkdir(exist_ok=True)
COLLEGE = os.getenv("COLLEGE_NAME", "Your College Name")
# (minimum %, grade, grade point). Edit to match your institution.
SCALE = [(90, "O", 10), (80, "E", 9), (70, "A", 8), (60, "B", 7), (50, "C", 6), (40, "D", 5), (0, "F", 2)]
CGPA_EXAM = "Semester Examination"
LOCK = threading.RLock()

def secret_key():
    f = ROOT / "secret.key"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text()

app = Flask(__name__)
app.jinja_loader = DictLoader(PAGES)
app.config.update(SECRET_KEY=secret_key(), MAX_CONTENT_LENGTH=5 * 1024 * 1024,
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.getenv("HTTPS") == "1")

def load(name):
    f = ROOT / f"{name}.json"
    return json.loads(f.read_text()) if f.exists() else {}

def save(name, data):
    tmp = ROOT / f"{name}.tmp"
    tmp.write_text(json.dumps(data, indent=2))
    os.replace(tmp, ROOT / f"{name}.json")

def audit(action):
    with LOCK, open(ROOT / "audit.log", "a") as f:
        f.write(f"{datetime.now().isoformat()} {session.get('uid', '-')} {action}\n")

def locked(fn):
    @wraps(fn)
    def inner(*a, **k):
        with LOCK:
            return fn(*a, **k)
    return inner

def need(*roles):
    def deco(fn):
        @wraps(fn)
        def inner(*a, **k):
            if not g.user:
                return redirect(url_for("login"))
            if g.role not in roles:
                abort(403)
            return fn(*a, **k)
        return inner
    return deco

@app.before_request
def guard():
    g.role, g.user = session.get("role"), None
    if g.role == "admin":
        g.user = {"name": "Admin"}
    elif g.role in ("student", "teacher"):
        u = load(g.role + "s").get(session.get("uid"))
        g.user = u if u and u["active"] else None
    if request.method == "POST":
        token = session.get("csrf")
        if not token or not secrets.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
            abort(400, "Form expired. Reload the page and try again.")

@app.context_processor
def inject():
    session.setdefault("csrf", secrets.token_hex(16))
    return {"csrf": session["csrf"], "college": COLLEGE}

FIELDS = {
    "student": ["name", "roll", "department", "year", "semester", "contact", "email", "father_name",
                "father_contact", "mother_name", "mother_contact", "gender"],
    "teacher": ["name", "teacher_id", "department", "contact", "email", "gender"],
}

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/register/<role>", methods=["GET", "POST"])
@locked
def register(role):
    if role not in FIELDS:
        abort(404)
    if request.method == "POST":
        d = {k: request.form.get(k, "").strip() for k in FIELDS[role]}
        pw = request.form.get("password", "")
        key = d.get("roll") or d.get("teacher_id", "")
        users = load(role + "s")
        d["email"] = d["email"].lower()
        d["department"] = d["department"].upper()
        error = None
        if not all(d.values()):
            error = "Fill in every field."
        elif not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", key):
            error = "ID may use only letters, numbers, - and _."
        elif key in users:
            error = "That ID is already registered."
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", d["email"]):
            error = "Enter a valid email address."
        elif any(u["email"] == d["email"] for r in FIELDS for u in load(r + "s").values()):
            error = "That email is already registered."
        elif any(not re.fullmatch(r"\+?\d{10,13}", d[k]) for k in d if "contact" in k):
            error = "Contact numbers need 10 to 13 digits."
        elif len(pw) < 8 or pw != request.form.get("confirm"):
            error = "Passwords must match and be at least 8 characters."
        if error:
            flash(error)
        else:
            # Teachers stay inactive until the admin approves them.
            users[key] = {**d, "password": generate_password_hash(pw), "active": role == "student"}
            save(role + "s", users)
            flash("Registered. Sign in now." if role == "student" else "Registered. Wait for admin approval.")
            return redirect(url_for("login"))
    return render_template("register.html", role=role, fields=FIELDS[role])

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        f = request.form
        for role in FIELDS:
            for uid, u in load(role + "s").items():
                if (u["email"] == f.get("email", "").strip().lower()
                        and u["name"].lower() == f.get("name", "").strip().lower()
                        and u["active"] and check_password_hash(u["password"], f.get("password", ""))):
                    session.clear()
                    session.update(role=role, uid=uid)
                    audit("login")
                    return redirect(url_for(role))
        flash("Details did not match an active account.")
    return render_template("login.html", admin=False)

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        name, pw = os.getenv("ADMIN_NAME"), os.getenv("ADMIN_PASSWORD")
        if name and pw and request.form.get("name") == name and secrets.compare_digest(
                request.form.get("password", "").encode(), pw.encode()):
            session.clear()
            session.update(role="admin", uid="admin")
            return redirect(url_for("admin"))
        flash("Wrong admin name or password.")
    return render_template("login.html", admin=True)

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("home"))

def grade(pct):
    return next((letter, point) for low, letter, point in SCALE if pct >= low)

def cohort(m):
    return (m["academic_year"], m["department"], m["year"], m["semester"], m["exam"])

def standings(marks):
    """Per cohort, rank only students who have every paper published for that cohort."""
    groups = {}
    for m in marks:
        groups.setdefault(cohort(m), {}).setdefault(m["roll"], {})[m["code"]] = m
    students, out = load("students"), {}
    for key, by_roll in groups.items():
        papers = set().union(*by_roll.values())
        rows = []
        for roll, got in by_roll.items():
            if set(got) != papers or roll not in students:
                continue
            total = sum(m["total"] for m in got.values())
            obtained = sum(m["obtained"] for m in got.values())
            credits = sum(m["credits"] for m in got.values())
            gpa = sum(grade(100 * m["obtained"] / m["total"])[1] * m["credits"] for m in got.values()) / credits
            rows.append({"roll": roll, "name": students[roll]["name"], "total": total, "obtained": obtained,
                         "percentage": round(100 * obtained / total, 2), "sgpa": round(gpa, 2)})
        rows.sort(key=lambda r: -r["percentage"])
        for r in rows:
            below = sum(x["percentage"] < r["percentage"] for x in rows)
            same = sum(x["percentage"] == r["percentage"] for x in rows)
            r["percentile"] = round(100 * (below + same / 2) / len(rows), 2)
            r["rank"] = 1 + sum(x["percentage"] > r["percentage"] for x in rows)
        out[key] = rows
    return out

@app.route("/student")
@need("student")
def student():
    marks = load("marks").values()
    mine = [m for m in marks if m["roll"] == session["uid"]]
    results = {k: r for k, rows in standings(marks).items() for r in rows if r["roll"] == session["uid"]}
    final = [m for m in mine if m["exam"] == CGPA_EXAM]
    credits = sum(m["credits"] for m in final)
    cgpa = round(sum(grade(100 * m["obtained"] / m["total"])[1] * m["credits"] for m in final) / credits, 2) if credits else None
    return render_template("student.html", marks=mine, results=results, cgpa=cgpa)

def allowed(mid):
    m = load("marks").get(mid)
    if not m or (g.role == "student" and m["roll"] != session["uid"]) or (
            g.role == "teacher" and m["teacher_id"] != session["uid"]):
        abort(404)
    return m

@app.route("/marksheet/<mid>")
@need("student", "teacher", "admin")
def marksheet(mid):
    m = allowed(mid)
    return render_template("marksheet.html", m=m, s=load("students").get(m["roll"], {}))

@app.route("/marksheet/<mid>/original")
@need("student", "teacher", "admin")
def original(mid):
    m = allowed(mid)
    return send_file(ROOT / m["file"], as_attachment=True, download_name=f"{m['roll']}_{m['code']}.pdf")

@app.route("/marksheet/<mid>/generated")
@need("student", "teacher", "admin")
def generated(mid):
    m, buf, st = allowed(mid), io.BytesIO(), getSampleStyleSheet()
    s = load("students").get(m["roll"], {})
    rows = [["Student", s.get("name", "")], ["Roll number", m["roll"]], ["Department", m["department"]],
            ["Year / semester", f"{m['year']} / {m['semester']}"], ["Examination", m["exam"]],
            ["Paper", f"{m['paper']} ({m['code']})"], ["Teacher", f"{m['teacher']} ({m['teacher_id']})"],
            ["Date", m["date"]], ["Marks", f"{m['obtained']} / {m['total']}"], ["Grade", m["grade"]]]
    table = Table(rows, colWidths=[140, 300], style=[("GRID", (0, 0), (-1, -1), .5, "#183a5a"),
                                                      ("PADDING", (0, 0), (-1, -1), 8)])
    title = COLLEGE.replace("&", "&amp;").replace("<", "&lt;")
    SimpleDocTemplate(buf).build([Paragraph(title, st["Title"]), Spacer(1, 16), table])
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf", as_attachment=True, download_name=f"result_{m['roll']}_{m['code']}.pdf")

@app.route("/teacher", methods=["GET", "POST"])
@need("teacher")
@locked
def teacher():
    tid, t, marks = session["uid"], g.user, load("marks")
    students = {r: s for r, s in load("students").items() if s["department"] == t["department"] and s["active"]}
    if request.method == "POST":
        f, up = request.form, request.files.get("pdf")
        try:
            d = {k: f[k].strip() for k in ("roll", "academic_year", "year", "semester", "exam", "paper", "code", "date")}
            d["code"] = d["code"].upper()
            total, got, credits = float(f["total"]), float(f["obtained"]), float(f["credits"])
            data = up.read()
            assert all(d.values()) and d["roll"] in students
            assert re.fullmatch(r"\d{4}", d["academic_year"]) and d["semester"] in "12345678"
            assert 0 < total <= 1000 and 0 <= got <= total and 0 < credits <= 30
            assert data.startswith(b"%PDF-")
        except (KeyError, ValueError, AssertionError, AttributeError):
            flash("Check the fields: a student in your department, valid marks and a PDF file.")
            return redirect(url_for("teacher"))
        same = [i for i, m in marks.items() if m["roll"] == d["roll"] and m["code"] == d["code"]
                and cohort(m) == (d["academic_year"], t["department"], d["year"], d["semester"], d["exam"])]
        if same and (marks[same[0]]["teacher_id"] != tid or not f.get("replace")):
            flash("A marksheet already exists. Tick Replace to update your own upload.")
            return redirect(url_for("teacher"))
        mid = same[0] if same else uuid.uuid4().hex
        rel = f"marksheets/{d['academic_year']}/{d['roll']}/Semester_{d['semester']}/{uuid.uuid4().hex}.pdf"
        (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / rel).write_bytes(data)  # a replaced PDF stays on disk as a backup
        marks[mid] = {**d, "id": mid, "department": t["department"], "total": total, "obtained": got,
                      "credits": credits, "grade": grade(100 * got / total)[0], "file": rel,
                      "teacher": t["name"], "teacher_id": tid, "uploaded": datetime.now().strftime("%d %b %Y %H:%M")}
        save("marks", marks)
        audit(f"upload {mid} roll={d['roll']}")
        flash(f"Published for roll {d['roll']}.")
        return redirect(url_for("teacher"))
    q = request.args.get("q", "").lower()
    mine = [m for m in marks.values() if m["teacher_id"] == tid and q in m["roll"].lower()]
    return render_template("teacher.html", students=students, marks=mine, q=q)

@app.route("/delete/<mid>", methods=["POST"])
@need("teacher", "admin")
@locked
def delete(mid):
    allowed(mid)
    marks = load("marks")
    marks.pop(mid)  # the PDF is kept for recovery
    save("marks", marks)
    audit(f"delete {mid}")
    return redirect(url_for(g.role))

@app.route("/rankers")
@need("student", "teacher", "admin")
def rankers():
    tables = standings(load("marks").values())
    keys = sorted(tables)
    i = request.args.get("c", 0, type=int)
    rows = [r for r in tables[keys[i]] if r["rank"] <= 3] if 0 <= i < len(keys) else []
    return render_template("rankers.html", keys=keys, i=i, rows=rows)

@app.route("/admin")
@need("admin")
def admin():
    q = request.args.get("q", "").lower()
    people = {r: {k: u for k, u in load(r + "s").items() if q in (k + " " + u["name"]).lower()} for r in FIELDS}
    return render_template("admin.html", people=people, fields=FIELDS, marks=load("marks").values(), q=q)

@app.route("/admin/toggle/<role>/<uid>", methods=["POST"])
@need("admin")
@locked
def toggle(role, uid):
    if role not in FIELDS or uid not in (users := load(role + "s")):
        abort(404)
    users[uid]["active"] = not users[uid]["active"]
    save(role + "s", users)
    audit(f"toggle {role} {uid}")
    return redirect(url_for("admin"))

def seed():
    pw = os.getenv("SEED_PASSWORD", "")
    if len(pw) < 8:
        sys.exit("Set SEED_PASSWORD (8+ characters) first.")
    base = {"department": "IT", "contact": "9000000000", "gender": "Other",
            "password": generate_password_hash(pw), "active": True}
    students, teachers = load("students"), load("teachers")
    for n in range(1, 11):
        students.setdefault(f"{n:03}", {**base, "name": f"Student {n}", "roll": f"{n:03}", "year": "1",
                            "semester": "1", "email": f"student{n}@example.com", "father_name": "Sample",
                            "father_contact": "9000000000", "mother_name": "Sample", "mother_contact": "9000000000"})
    teachers.setdefault("T001", {**base, "name": "Teacher One", "teacher_id": "T001", "email": "teacher@example.com"})
    save("students", students)
    save("teachers", teachers)
    print("Sample accounts created.")

if __name__ == "__main__":
    seed() if "seed" in sys.argv else app.run()
