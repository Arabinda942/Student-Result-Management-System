"""Student Result Management System: Flask with file storage (no database)."""
import json, os, re, io, uuid, secrets, shutil, threading
from datetime import datetime
from functools import wraps
from pathlib import Path
from flask import Flask, request, session, redirect, url_for, render_template, flash, abort, send_file
from jinja2 import DictLoader
from werkzeug.security import generate_password_hash as hashpw, check_password_hash
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from views import TEMPLATES

# ---------- configuration ----------
INSTITUTE = os.getenv("INSTITUTE", "Your College Name")
DEPTS = ["CSE", "IT", "ECE", "EE", "ME", "CE"]
GRADES = [(90, "O", 10), (80, "E", 9), (70, "A", 8), (60, "B", 7), (50, "C", 6), (40, "D", 5), (0, "F", 0)]  # min %, grade, point
# Vercel only allows writes under /tmp, and data there is temporary (demo use only).
ROOT = Path(os.getenv("STORAGE_DIR") or ("/tmp/storage" if os.getenv("VERCEL") else Path(__file__).parent / "storage"))
ROOT.mkdir(parents=True, exist_ok=True)
LOCK = threading.RLock()

def load(name):
    p = ROOT / f"{name}.json"
    return json.loads(p.read_text("utf-8")) if p.exists() else []

def save(name, data):
    p = ROOT / f"{name}.json"
    if p.exists():
        shutil.copy(p, p.with_suffix(".bak"))
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1), "utf-8")
    tmp.replace(p)

def audit(action):
    save("audit", (load("audit") + [{"at": datetime.now().isoformat(" ", "seconds"), "by": session.get("uid", "-"), "action": action}])[-1000:])

key = ROOT / "secret.key"
if not key.exists():
    key.write_text(secrets.token_hex(32))
app = Flask(__name__)
app.jinja_loader = DictLoader(TEMPLATES)
app.config.update(SECRET_KEY=os.getenv("SECRET_KEY") or key.read_text(), MAX_CONTENT_LENGTH=50 * 1024 * 1024,
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.getenv("HTTPS") == "1")

def csrf():
    return session.setdefault("csrf", secrets.token_hex(16))
app.jinja_env.globals.update(csrf=csrf, INSTITUTE=INSTITUTE, DEPTS=DEPTS)

@app.before_request
def check_csrf():
    if request.method == "POST" and not secrets.compare_digest(request.form.get("csrf", ""), session.get("csrf", "-")):
        abort(400, "Form expired. Reload the page and try again.")

def me():
    role, uid = session.get("role"), session.get("uid")
    if role == "admin":
        return {"name": uid, "id": uid}
    return next((u for u in load(role + "s") if u["id"] == uid and u["active"]), None) if role else None

def need(*roles):
    def wrap(f):
        @wraps(f)
        def inner(*a, **k):
            if session.get("role") not in roles or not me():
                return redirect(url_for("login"))
            return f(*a, **k)
        return inner
    return wrap

# ---------- accounts ----------
COMMON = ["name", "id", "department", "contact", "email", "gender"]
EXTRA = ["year", "semester", "father_name", "father_contact", "mother_name", "mother_contact"]


def normalize_text(value):
    """Normalize user-entered values for safe, case-insensitive comparisons."""
    return re.sub(r"\\s+", " ", str(value or "").strip()).casefold()


def normalize_department(value):
    value = normalize_text(value)
    aliases = {
        "information technology": "it",
        "computer science": "cse",
        "computer science and engineering": "cse",
        "electronics and communication": "ece",
        "electronics and communication engineering": "ece",
        "electrical engineering": "ee",
        "mechanical engineering": "me",
        "civil engineering": "ce",
    }
    return aliases.get(value, value)


def normalize_academic_number(value):
    """Treat 'Year 1', '1st Year', and '1' as the same academic year/semester."""
    value = normalize_text(value)
    match = re.search(r"\\d+", value)
    return str(int(match.group())) if match else value


def same_department(student_department, teacher_department):
    return normalize_department(student_department) == normalize_department(teacher_department)


def same_academic_value(student_value, selected_value):
    return normalize_academic_number(student_value) == normalize_academic_number(selected_value)

@app.route("/")
def home():
    return redirect(url_for("dashboard" if me() else "login"))

@app.route("/register/<role>", methods=["GET", "POST"])
def register(role):
    if role not in ("student", "teacher"):
        abort(404)
    fields = COMMON + (EXTRA if role == "student" else [])
    if request.method == "POST":
        u = {f: request.form.get(f, "").strip() for f in fields}
        u["email"] = u["email"].lower()
        pw = request.form.get("password", "")
        with LOCK:
            users = load(role + "s")
            err = None
            if not all(u.values()): err = "Fill in every field."
            elif not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", u["id"]): err = "ID may use letters, numbers, - and _ only."
            elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", u["email"]): err = "Enter a valid email."
            elif any(not re.fullmatch(r"\+?\d{10,13}", v) for k, v in u.items() if k.endswith("contact")): err = "Contact numbers need 10 to 13 digits."
            elif u["department"] not in DEPTS: err = "Choose a department."
            elif len(pw) < 8 or pw != request.form.get("confirm"): err = "Passwords must match and have 8+ characters."
            elif any(x["id"].lower() == u["id"].lower() for x in users): err = "That ID is already registered."
            elif any(x["email"] == u["email"] for x in load("students") + load("teachers")): err = "That email is already registered."
            if err:
                flash(err)
            else:
                u.update(password=hashpw(pw), active=True)
                save(role + "s", users + [u])
                audit(f"registered {role} {u['id']}")
                flash("Registered. You can log in." if u["active"] else "Registered. An admin must activate your account.")
                return redirect(url_for("login"))
    return render_template("register.html", role=role, fields=fields)

FAILS = {}

@app.route("/login", methods=["GET", "POST"])
def login():
    admin = request.args.get("admin") == "1"
    if request.method == "POST":
        ip = request.remote_addr
        now = datetime.now().timestamp()
        FAILS[ip] = [t for t in FAILS.get(ip, []) if now - t < 600]
        if len(FAILS[ip]) >= 8:
            abort(429, "Too many attempts. Wait 10 minutes.")
        name, pw = request.form.get("name", "").strip(), request.form.get("password", "")
        found = None
        if admin:
            apw = os.getenv("ADMIN_PASSWORD")
            if apw and name == os.getenv("ADMIN_NAME", "admin") and secrets.compare_digest(pw.encode(), apw.encode()):
                found = ("admin", name)
        else:
            email = request.form.get("email", "").strip().lower()
            for role in ("student", "teacher"):
                for u in load(role + "s"):
                    if u["active"] and u["email"] == email and u["name"].lower() == name.lower() and check_password_hash(u["password"], pw):
                        found = (role, u["id"])
        if found:
            session.clear()
            session["role"], session["uid"] = found
            return redirect(url_for("dashboard"))
        FAILS[ip].append(now)
        flash("Login failed. Check your details, or ask the admin if the account is inactive.")
    return render_template("login.html", admin=admin)

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------- results and ranking ----------
def grade(obtained, total):
    pct = obtained / total * 100
    return next((g, p) for m, g, p in GRADES if pct >= m)

def cohort_key(m):
    return (m["department"], m["year"], m["semester"], m["exam"])

def results(marks):
    """Final results per cohort. A student is complete only with every paper published for that cohort."""
    cohorts = {}
    for m in marks:
        cohorts.setdefault(cohort_key(m), {}).setdefault(m["roll"], {})[m["code"]] = m
    out = {}
    for ck, students in cohorts.items():
        papers = {c for s in students.values() for c in s}
        rows = []
        for roll, s in students.items():
            if set(s) != papers: continue
            v = s.values()
            tot, got = sum(x["total"] for x in v), sum(x["obtained"] for x in v)
            cr = sum(x["credits"] for x in v)
            rows.append({"roll": roll, "total": tot, "obtained": got, "pct": round(got / tot * 100, 2),
                         "cgpa": round(sum(x["credits"] * grade(x["obtained"], x["total"])[1] for x in v) / cr, 2)})
        for r in rows:
            below = sum(o["pct"] < r["pct"] for o in rows)
            equal = sum(o["pct"] == r["pct"] for o in rows)
            r["percentile"] = round((below + 0.5 * equal) / len(rows) * 100, 2)
            r["rank"] = 1 + sum(o["pct"] > r["pct"] for o in rows)
        out[ck] = sorted(rows, key=lambda r: r["rank"])
    return out

# ---------- dashboards ----------
@app.route("/dashboard")
@need("student", "teacher", "admin")
def dashboard():
    role, user, marks = session["role"], me(), load("marks")
    q = request.args.get("q", "").lower()
    ctx = dict(role=role, user=user, q=q)
    if role == "student":
        ctx["marks"] = [m for m in marks if m["roll"] == user["id"]]
        ctx["finals"] = [(ck, r) for ck, rows in results(marks).items() for r in rows if r["roll"] == user["id"]]
    elif role == "teacher":
        a = {k: request.args.get(k, "").strip() for k in ("year", "semester")}
        all_students = load("students")

        # Match harmless formatting differences: IT / Information Technology,
        # Year 1 / 1st Year / 1, and Semester 1 / 1st Semester / 1.
        teacher_students = [
            s for s in all_students
            if same_department(s.get("department"), user.get("department"))
            and same_academic_value(s.get("year"), a["year"])
            and same_academic_value(s.get("semester"), a["semester"])
        ]

        ctx.update(
            sel=a,
            students=sorted(teacher_students, key=lambda s: str(s.get("id", "")).lower()),
            marks=[
                m for m in marks
                if m.get("teacher_id") == user["id"]
                and q in str(m.get("roll", "")).lower()
            ],
            matching_student_count=len(teacher_students)
        )
    else:
        hit = lambda u: q in u["id"].lower() or q in u["name"].lower()
        ctx.update(students=[u for u in load("students") if hit(u)], teachers=[u for u in load("teachers") if hit(u)],
                   marks=[m for m in marks if q in m["roll"].lower()], logs=load("audit")[-30:][::-1])
    return render_template("dashboard.html", **ctx)

@app.route("/rankers")
@need("student", "teacher", "admin")
def rankers():
    names = {s["id"]: s["name"] for s in load("students")}
    f = {k: request.args.get(k, "") for k in ("department", "year", "semester", "exam")}
    boards = [(ck, [r for r in rows if r["rank"] <= 3]) for ck, rows in results(load("marks")).items()
              if all(not v or v.lower() == ck[i].lower() for i, v in enumerate(f.values()))]
    return render_template("rankers.html", boards=boards, names=names, f=f, role=session["role"], user=me())

# ---------- uploads ----------
@app.route("/upload", methods=["POST"])
@need("teacher")
def upload():
    t, f = me(), request.form
    try:
        total, credits = float(f["total"]), float(f["credits"])
        assert total > 0 and credits > 0
        common = {k: f[k].strip() for k in ("year", "semester", "exam", "paper", "code", "date")}
        assert all(common.values())
        datetime.strptime(common["date"], "%Y-%m-%d")
    except (KeyError, ValueError, AssertionError):
        flash("Complete the examination details with valid marks and credits.")
        return redirect(url_for("dashboard"))
    common["code"] = common["code"].upper()
    done, errors = 0, []
    with LOCK:
        marks = load("marks")
        for s in load("students"):
            roll = s["id"]
            file, raw = request.files.get(f"file_{roll}"), f.get(f"marks_{roll}", "").strip()
            if not (file and file.filename) and not raw: continue
            if not (
                same_department(s.get("department"), t.get("department"))
                and same_academic_value(s.get("year"), common["year"])
                and same_academic_value(s.get("semester"), common["semester"])
            ):
                abort(403)
            try:
                got = float(raw)
                assert 0 <= got <= total
                data = file.read(5 * 1024 * 1024 + 1)
                assert data.startswith(b"%PDF-") and len(data) <= 5 * 1024 * 1024
            except (ValueError, AssertionError, AttributeError):
                errors.append(roll)
                continue
            mid = uuid.uuid4().hex
            rel = Path("marksheets", common["date"][:4], roll, f"Semester_{int(common['semester'])}", mid + ".pdf")
            (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / rel).write_bytes(data)
            rec = dict(common, id=mid, roll=roll, student=s["name"], department=t["department"], total=total,
                       obtained=got, credits=credits, grade=grade(got, total)[0], teacher=t["name"],
                       teacher_id=t["id"], path=rel.as_posix())
            same = lambda m: m["roll"] == roll and m["code"] == rec["code"] and cohort_key(m) == cohort_key(rec)
            if any(same(m) and m["teacher_id"] != t["id"] for m in marks):
                errors.append(roll)
                (ROOT / rel).unlink()
                continue
            marks = [m for m in marks if not same(m)] + [rec]  # replaced PDFs stay on disk as backup
            done += 1
        save("marks", marks)
        audit(f"uploaded {done} marksheets for {common['code']}")
    flash(f"Published {done} marksheet(s)." + (f" Not saved for roll {', '.join(errors)}: check marks, PDF (max 5 MB), or another teacher's existing upload." if errors else ""))
    return redirect(url_for("dashboard", year=common["year"], semester=common["semester"]))

def own_mark(mid):
    m = next((m for m in load("marks") if m["id"] == mid), None)
    role, uid = session["role"], session["uid"]
    if not m or not (role == "admin" or (role == "student" and m["roll"] == uid) or (role == "teacher" and m["teacher_id"] == uid)):
        abort(404)
    return m

@app.route("/sheet/<mid>")
@need("student", "teacher", "admin")
def sheet(mid):
    return render_template("sheet.html", m=own_mark(mid), role=session["role"], user=me())

@app.route("/pdf/<mid>/<kind>")
@need("student", "teacher", "admin")
def pdf(mid, kind):
    m = own_mark(mid)
    if kind == "original":
        return send_file(ROOT / m["path"], as_attachment=True, download_name=f"{m['roll']}_{m['code']}.pdf")
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    c.rect(36, 36, w - 72, h - 72)
    c.setFont("Times-Bold", 20); c.drawCentredString(w / 2, h - 90, INSTITUTE)
    c.setFont("Times-Roman", 13); c.drawCentredString(w / 2, h - 112, f"Marksheet: {m['exam']}")
    rows = [("Student", "student"), ("Roll number", "roll"), ("Department", "department"), ("Year", "year"),
            ("Semester", "semester"), ("Paper", "paper"), ("Paper code", "code"), ("Teacher", "teacher"),
            ("Teacher ID", "teacher_id"), ("Exam date", "date"), ("Total marks", "total"),
            ("Marks obtained", "obtained"), ("Grade", "grade")]
    for i, (label, k) in enumerate(rows):
        y = h - 160 - i * 30
        c.setFont("Helvetica-Bold", 11); c.drawString(70, y, label)
        c.setFont("Helvetica", 11); c.drawString(230, y, str(m[k]))
        c.line(70, y - 9, w - 70, y - 9)
    c.save(); buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=f"result_{m['roll']}_{m['code']}.pdf")

@app.route("/delete/<mid>", methods=["POST"])
@need("teacher", "admin")
def delete(mid):
    own_mark(mid)
    with LOCK:
        save("marks", [m for m in load("marks") if m["id"] != mid])
        audit(f"deleted marksheet {mid}")
    flash("Marksheet deleted.")
    return redirect(url_for("dashboard"))

@app.route("/user/<role>/<uid>/<action>", methods=["POST"])
@need("admin")
def manage(role, uid, action):
    if role not in ("student", "teacher") or action not in ("toggle", "delete"):
        abort(404)
    with LOCK:
        users = load(role + "s")
        if action == "toggle":
            for u in users:
                if u["id"] == uid: u["active"] = not u["active"]
        else:
            users = [u for u in users if u["id"] != uid]
            if role == "student":
                save("marks", [m for m in load("marks") if m["roll"] != uid])
        save(role + "s", users)
        audit(f"{action} {role} {uid}")
    return redirect(url_for("dashboard"))

if __name__ == "__main__":
    app.run(debug=False)
