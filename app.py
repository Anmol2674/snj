from flask import Flask, render_template, request, redirect, url_for, send_file, jsonify, abort, session, flash
import sqlite3, os, io, hashlib
from datetime import datetime, date
from werkzeug.utils import secure_filename
from functools import wraps

app = Flask(__name__)
app.secret_key = "snj_workforce_railway_2024_secure"

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
DB_PATH    = os.path.join(BASE_DIR, "db", "employees.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXT = {"jpg","jpeg","png","gif","pdf","doc","docx","xls","xlsx","txt"}

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "db"), exist_ok=True)

# ── AUTH ──────────────────────────────────────────────────────────────────────
USERS = {
    "Akshaya": hashlib.sha256("Akshaya@321".encode()).hexdigest(),
}

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

@app.route("/login", methods=["GET","POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","").strip()
        if username in USERS and USERS[username] == hash_pw(password):
            session["logged_in"] = True
            session["username"]  = username
            return redirect(url_for("index"))
        else:
            error = "Invalid username or password."
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ── DB ────────────────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS employees (
            id                   INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id          TEXT UNIQUE,
            photo_path           TEXT,
            full_name            TEXT,
            fathers_mothers_name TEXT,
            dob                  TEXT,
            gender               TEXT,
            marital_status       TEXT,
            nationality          TEXT,
            mobile               TEXT,
            alt_mobile           TEXT,
            email                TEXT,
            current_address      TEXT,
            permanent_address    TEXT,
            aadhar_path          TEXT,
            aadhar_number        TEXT,
            pan_path             TEXT,
            pan_number           TEXT,
            dl_path              TEXT,
            tenth_school         TEXT,
            tenth_address        TEXT,
            tenth_percent        TEXT,
            tenth_year           TEXT,
            tenth_cert_path      TEXT,
            twelfth_school       TEXT,
            twelfth_address      TEXT,
            twelfth_percent      TEXT,
            twelfth_year         TEXT,
            twelfth_cert_path    TEXT,
            has_diploma          INTEGER DEFAULT 0,
            diploma_inst         TEXT,
            diploma_address      TEXT,
            diploma_percent      TEXT,
            diploma_year         TEXT,
            diploma_cert_path    TEXT,
            degree_type          TEXT,
            degree_inst          TEXT,
            degree_address       TEXT,
            degree_percent       TEXT,
            degree_year          TEXT,
            degree_cert_path     TEXT,
            prev_company         TEXT,
            prev_experience      TEXT,
            prev_designation     TEXT,
            relieving_path       TEXT,
            experience_path      TEXT,
            uan_pf               TEXT,
            esic                 TEXT,
            account_holder       TEXT,
            bank_name            TEXT,
            account_number       TEXT,
            ifsc                 TEXT,
            cheque_path          TEXT,
            designation          TEXT,
            joining_date         TEXT,
            leaving_date         TEXT,
            status               TEXT DEFAULT 'Active',
            created_at           TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS payslips (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            filename    TEXT NOT NULL,
            orig_name   TEXT NOT NULL,
            month_label TEXT,
            uploaded_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        );
        CREATE TABLE IF NOT EXISTS employee_docs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            filename    TEXT NOT NULL,
            orig_name   TEXT NOT NULL,
            doc_type    TEXT,
            uploaded_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        );
        """)

init_db()

# ── Helpers ───────────────────────────────────────────────────────────────────
def allowed(filename):
    return "." in filename and filename.rsplit(".",1)[1].lower() in ALLOWED_EXT

def save_file(file, prefix):
    if not file or not file.filename: return None
    ext  = file.filename.rsplit(".",1)[1].lower()
    name = f"{prefix}_{int(datetime.now().timestamp()*1000)}.{ext}"
    file.save(os.path.join(UPLOAD_DIR, name))
    return name

def calc_exp(joining_str, leaving_str=None):
    try:
        fmt   = "%Y-%m-%d"
        start = datetime.strptime(joining_str, fmt).date()
        end   = datetime.strptime(leaving_str, fmt).date() if leaving_str else date.today()
        days  = (end - start).days
        return days//365, (days%365)//30
    except:
        return 0, 0

def calc_age(dob_str):
    try:
        dob   = datetime.strptime(dob_str, "%Y-%m-%d").date()
        today = date.today()
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    except:
        return "—"

def suggest_emp_id():
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) as c FROM employees").fetchone()
        return f"SNJ{str(row['c']+1).zfill(4)}"

def get_status(leaving_date):
    if not leaving_date:
        return "Active"
    try:
        ld = datetime.strptime(leaving_date, "%Y-%m-%d").date()
        return "Active" if ld >= date.today() else "Inactive"
    except:
        return "Active"

def fmt_date(d):
    if not d: return "—"
    try: return datetime.strptime(d, "%Y-%m-%d").strftime("%d %B %Y")
    except: return d

# ── Routes ────────────────────────────────────────────────────────────────────
@app.route("/")
@login_required
def index():
    return render_template("index.html", username=session.get("username"))

@app.route("/new_employee", methods=["GET","POST"])
@login_required
def new_employee():
    if request.method == "POST":
        f      = request.form
        emp_id = f.get("employee_id","").strip() or suggest_emp_id()

        def sf(field, prefix):
            file = request.files.get(field)
            if file and file.filename and allowed(file.filename):
                return save_file(file, f"{prefix}_{emp_id}")
            return None

        perm_addr = f.get("permanent_address","").strip()
        if f.get("perm_same_current") == "yes":
            perm_addr = f.get("current_address","").strip()

        with get_db() as conn:
            cur = conn.execute("""
                INSERT INTO employees (
                    employee_id, photo_path, full_name, fathers_mothers_name,
                    dob, gender, marital_status, nationality,
                    mobile, alt_mobile, email, current_address, permanent_address,
                    aadhar_path, aadhar_number, pan_path, pan_number, dl_path,
                    tenth_school, tenth_address, tenth_percent, tenth_year, tenth_cert_path,
                    twelfth_school, twelfth_address, twelfth_percent, twelfth_year, twelfth_cert_path,
                    has_diploma, diploma_inst, diploma_address, diploma_percent, diploma_year, diploma_cert_path,
                    degree_type, degree_inst, degree_address, degree_percent, degree_year, degree_cert_path,
                    prev_company, prev_experience, prev_designation,
                    relieving_path, experience_path,
                    uan_pf, esic,
                    account_holder, bank_name, account_number, ifsc, cheque_path,
                    designation, joining_date, status
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                emp_id, sf("photo","photo"),
                f.get("full_name","").strip(), f.get("fathers_mothers_name","").strip(),
                f.get("dob","").strip(), f.get("gender",""), f.get("marital_status",""),
                f.get("nationality","India").strip(),
                f.get("mobile","").strip(), f.get("alt_mobile","").strip(), f.get("email","").strip(),
                f.get("current_address","").strip(), perm_addr,
                sf("aadhar_file","aadhar"), f.get("aadhar_number","").strip(),
                sf("pan_file","pan"), f.get("pan_number","").strip(), sf("dl_file","dl"),
                f.get("tenth_school","").strip(), f.get("tenth_address","").strip(),
                f.get("tenth_percent","").strip(), f.get("tenth_year","").strip(), sf("tenth_cert","tenth_cert"),
                f.get("twelfth_school","").strip(), f.get("twelfth_address","").strip(),
                f.get("twelfth_percent","").strip(), f.get("twelfth_year","").strip(), sf("twelfth_cert","twelfth_cert"),
                1 if f.get("has_diploma")=="yes" else 0,
                f.get("diploma_inst","").strip(), f.get("diploma_address","").strip(),
                f.get("diploma_percent","").strip(), f.get("diploma_year","").strip(), sf("diploma_cert","diploma_cert"),
                f.get("degree_type","").strip(), f.get("degree_inst","").strip(),
                f.get("degree_address","").strip(), f.get("degree_percent","").strip(),
                f.get("degree_year","").strip(), sf("degree_cert","degree_cert"),
                f.get("prev_company","").strip(), f.get("prev_experience","").strip(),
                f.get("prev_designation","").strip(),
                sf("relieving_file","relieving"), sf("experience_file","exp_letter"),
                f.get("uan_pf","").strip(), f.get("esic","").strip(),
                f.get("account_holder","").strip(), f.get("bank_name","").strip(),
                f.get("account_number","").strip(), f.get("ifsc","").strip(), sf("cheque_file","cheque"),
                f.get("designation","").strip(), f.get("joining_date","").strip(), "Active",
            ))
            new_id = cur.lastrowid
            for ps in request.files.getlist("payslip_files"):
                if ps and ps.filename and allowed(ps.filename):
                    fname = save_file(ps, f"payslip_{emp_id}")
                    conn.execute("INSERT INTO payslips (employee_id,filename,orig_name,month_label) VALUES (?,?,?,?)",
                                 (new_id, fname, ps.filename, ""))
        return redirect(url_for("employee_info", emp_id=new_id))

    suggested = suggest_emp_id()
    return render_template("new_employee.html", suggested_id=suggested)

@app.route("/employee_list")
@login_required
def employee_list():
    q = request.args.get("q","").strip()
    with get_db() as conn:
        if q:
            rows = conn.execute(
                "SELECT * FROM employees WHERE full_name LIKE ? OR designation LIKE ? OR employee_id LIKE ? ORDER BY full_name",
                (f"%{q}%",f"%{q}%",f"%{q}%")
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM employees ORDER BY full_name").fetchall()
    employees = []
    for r in rows:
        d = dict(r)
        d["_status"] = get_status(d.get("leaving_date"))
        employees.append(d)
    return render_template("employee_list.html", employees=employees, q=q)

@app.route("/employee_info/<int:emp_id>")
@login_required
def employee_info(emp_id):
    with get_db() as conn:
        emp = conn.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    if not emp: abort(404)
    emp = dict(emp)
    emp["_status"] = get_status(emp.get("leaving_date"))
    years, months = calc_exp(emp["joining_date"] or "", emp["leaving_date"])
    age = calc_age(emp["dob"] or "")
    return render_template("employee_info.html", emp=emp, years=years, months=months, age=age, fmt_date=fmt_date)

@app.route("/employee_detail/<int:emp_id>")
@login_required
def employee_detail(emp_id):
    with get_db() as conn:
        emp      = conn.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
        docs     = conn.execute("SELECT * FROM employee_docs WHERE employee_id=? ORDER BY uploaded_at DESC", (emp_id,)).fetchall()
        payslips = conn.execute("SELECT * FROM payslips WHERE employee_id=? ORDER BY uploaded_at", (emp_id,)).fetchall()
    if not emp: abort(404)
    emp = dict(emp)
    emp["_status"] = get_status(emp.get("leaving_date"))
    years, months = calc_exp(emp["joining_date"] or "", emp["leaving_date"])
    age = calc_age(emp["dob"] or "")
    return render_template("employee_detail.html", emp=emp, docs=docs, payslips=payslips,
                           years=years, months=months, age=age, fmt_date=fmt_date)

@app.route("/update_employee/<int:emp_id>", methods=["GET","POST"])
@login_required
def update_employee(emp_id):
    with get_db() as conn:
        emp      = conn.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
        docs     = conn.execute("SELECT * FROM employee_docs WHERE employee_id=?", (emp_id,)).fetchall()
        payslips = conn.execute("SELECT * FROM payslips WHERE employee_id=? ORDER BY uploaded_at", (emp_id,)).fetchall()
    if not emp: abort(404)

    if request.method == "POST":
        f = request.form
        def sf(field, prefix):
            file = request.files.get(field)
            if file and file.filename and allowed(file.filename):
                return save_file(file, f"{prefix}_{emp['employee_id']}")
            return None

        perm_addr = f.get("permanent_address","").strip()
        if f.get("perm_same_current") == "yes":
            perm_addr = f.get("current_address","").strip()

        leaving = f.get("leaving_date","").strip() or None
        status  = get_status(leaving)

        with get_db() as conn:
            conn.execute("""
                UPDATE employees SET
                    full_name=?, fathers_mothers_name=?, dob=?, gender=?, marital_status=?, nationality=?,
                    mobile=?, alt_mobile=?, email=?, current_address=?, permanent_address=?,
                    aadhar_number=?, pan_number=?, uan_pf=?, esic=?,
                    account_holder=?, bank_name=?, account_number=?, ifsc=?,
                    designation=?, leaving_date=?, status=?,
                    prev_company=?, prev_experience=?, prev_designation=?
                WHERE id=?
            """, (
                f.get("full_name","").strip(), f.get("fathers_mothers_name","").strip(),
                f.get("dob",""), f.get("gender",""), f.get("marital_status",""), f.get("nationality","").strip(),
                f.get("mobile","").strip(), f.get("alt_mobile","").strip(), f.get("email","").strip(),
                f.get("current_address","").strip(), perm_addr,
                f.get("aadhar_number","").strip(), f.get("pan_number","").strip(),
                f.get("uan_pf","").strip(), f.get("esic","").strip(),
                f.get("account_holder","").strip(), f.get("bank_name","").strip(),
                f.get("account_number","").strip(), f.get("ifsc","").strip(),
                f.get("designation","").strip(), leaving, status,
                f.get("prev_company","").strip(), f.get("prev_experience","").strip(),
                f.get("prev_designation","").strip(), emp_id
            ))
            for col, field, prefix in [
                ("photo_path","photo","photo"), ("aadhar_path","aadhar_file","aadhar"),
                ("pan_path","pan_file","pan"), ("cheque_path","cheque_file","cheque"),
                ("relieving_path","relieving_file","relieving"), ("experience_path","experience_file","exp_letter"),
            ]:
                v = sf(field, prefix)
                if v: conn.execute(f"UPDATE employees SET {col}=? WHERE id=?", (v, emp_id))

            for ps in request.files.getlist("payslip_files"):
                if ps and ps.filename and allowed(ps.filename):
                    fname = save_file(ps, f"payslip_{emp['employee_id']}")
                    conn.execute("INSERT INTO payslips (employee_id,filename,orig_name,month_label) VALUES (?,?,?,?)",
                                 (emp_id, fname, ps.filename, ""))

            for pid in f.getlist("delete_payslips"):
                row = conn.execute("SELECT filename FROM payslips WHERE id=?", (pid,)).fetchone()
                if row:
                    try: os.remove(os.path.join(UPLOAD_DIR, row["filename"]))
                    except: pass
                    conn.execute("DELETE FROM payslips WHERE id=?", (pid,))

            for doc in request.files.getlist("extra_docs"):
                if doc and doc.filename and allowed(doc.filename):
                    fname = save_file(doc, f"doc_{emp_id}")
                    ext2  = doc.filename.rsplit(".",1)[1].lower() if "." in doc.filename else ""
                    conn.execute("INSERT INTO employee_docs (employee_id,filename,orig_name,doc_type) VALUES (?,?,?,?)",
                                 (emp_id, fname, doc.filename, ext2))
            for did in f.getlist("delete_docs"):
                row = conn.execute("SELECT filename FROM employee_docs WHERE id=?", (did,)).fetchone()
                if row:
                    try: os.remove(os.path.join(UPLOAD_DIR, row["filename"]))
                    except: pass
                    conn.execute("DELETE FROM employee_docs WHERE id=?", (did,))

        return redirect(url_for("employee_info", emp_id=emp_id))

    emp = dict(emp)
    return render_template("update_employee.html", emp=emp, docs=docs, payslips=payslips)

@app.route("/delete_employee/<int:emp_id>", methods=["GET","POST"])
@login_required
def delete_employee(emp_id):
    with get_db() as conn:
        emp = conn.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    if not emp: abort(404)
    if request.method == "POST":
        with get_db() as conn:
            conn.execute("DELETE FROM employee_docs WHERE employee_id=?", (emp_id,))
            conn.execute("DELETE FROM payslips WHERE employee_id=?", (emp_id,))
            conn.execute("DELETE FROM employees WHERE id=?", (emp_id,))
        return redirect(url_for("employee_list"))
    return render_template("delete_confirm.html", emp=emp)

@app.route("/delete_employee_search")
@login_required
def delete_employee_search():
    q = request.args.get("q","").strip()
    employees = []
    if q:
        with get_db() as conn:
            employees = conn.execute(
                "SELECT * FROM employees WHERE full_name LIKE ? OR employee_id LIKE ? ORDER BY full_name",
                (f"%{q}%", f"%{q}%")
            ).fetchall()
    return render_template("search_select.html", employees=employees, q=q,
                           title="Delete Employee", icon="🗑️",
                           btn_label="Delete", btn_url="delete_employee", btn_class="btn-danger")

@app.route("/print_employee/<int:emp_id>")
@login_required
def print_employee(emp_id):
    with get_db() as conn:
        emp = conn.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    if not emp: abort(404)
    emp = dict(emp)
    emp["_status"] = get_status(emp.get("leaving_date"))

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.units import cm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.platypus import Image as RLImage

        years, months = calc_exp(emp["joining_date"] or "", emp["leaving_date"])
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4,
            leftMargin=2*cm, rightMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)

        lav   = colors.HexColor("#E8E0F5")
        pdark = colors.HexColor("#4A2D6F")
        pmid  = colors.HexColor("#7B5EA7")
        pgrey = colors.HexColor("#F5F0FF")

        def S(name, **kw):
            defaults = dict(fontName="Times-Roman", fontSize=11, textColor=colors.black, leading=16)
            defaults.update(kw)
            return ParagraphStyle(name, **defaults)

        T  = S("T",  fontName="Times-Bold",   fontSize=22, textColor=pdark, alignment=1, leading=28)
        SB = S("SB", fontName="Times-Italic", fontSize=11, textColor=pmid,  alignment=1)
        SH = S("SH", fontName="Times-Bold",   fontSize=13, textColor=pdark, spaceBefore=10, spaceAfter=4)
        LB = S("LB", fontName="Times-Bold",   fontSize=10, textColor=colors.HexColor("#555"))
        VL = S("VL", fontName="Times-Roman",  fontSize=10)
        FT = S("FT", fontName="Times-Italic", fontSize=8,  textColor=colors.grey, alignment=1)

        story = []
        hdr = Table([[Paragraph("SNJ WORKFORCE", T)]], colWidths=[17*cm])
        hdr.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),lav),
            ("TOPPADDING",(0,0),(-1,-1),14),("BOTTOMPADDING",(0,0),(-1,-1),14)]))
        story += [hdr, Spacer(1,0.2*cm), Paragraph("Employee Information Report", SB),
                  Spacer(1,0.2*cm), HRFlowable(width="100%",thickness=1.5,color=pmid), Spacer(1,0.4*cm)]

        photo_cell = Paragraph("<i>No Photo</i>", VL)
        if emp["photo_path"]:
            pp = os.path.join(UPLOAD_DIR, emp["photo_path"])
            if os.path.exists(pp):
                try: photo_cell = RLImage(pp, width=3.2*cm, height=3.8*cm)
                except: pass

        exp_str = f"{years} yr{'s' if years!=1 else ''} {months} mo{'s' if months!=1 else ''}"
        st = emp["_status"]
        sc = "#27AE60" if st=="Active" else "#C0392B"

        rows = [
            [Paragraph("Employee ID",     LB), Paragraph(str(emp["employee_id"] or "—"), VL)],
            [Paragraph("Full Name",       LB), Paragraph(str(emp["full_name"] or "—"),   VL)],
            [Paragraph("Designation",     LB), Paragraph(str(emp["designation"] or "—"), VL)],
            [Paragraph("Date of Joining", LB), Paragraph(fmt_date(emp["joining_date"]),  VL)],
            [Paragraph("Experience",      LB), Paragraph(exp_str,                         VL)],
            [Paragraph("Status",          LB), Paragraph(f'<font color="{sc}"><b>{st}</b></font>', VL)],
        ]
        if emp["leaving_date"]:
            rows.append([Paragraph("Date of Leaving", LB), Paragraph(fmt_date(emp["leaving_date"]), VL)])

        info_t = Table(rows, colWidths=[4*cm, 9*cm])
        info_t.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),
            ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]))

        combo = Table([[photo_cell, info_t]], colWidths=[4*cm,13*cm])
        combo.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),
            ("BACKGROUND",(0,0),(-1,-1),pgrey),
            ("TOPPADDING",(0,0),(-1,-1),10),("BOTTOMPADDING",(0,0),(-1,-1),10),
            ("LEFTPADDING",(0,0),(-1,-1),10),("RIGHTPADDING",(0,0),(-1,-1),10)]))
        story += [combo, Spacer(1,0.5*cm)]

        story.append(HRFlowable(width="100%",thickness=0.8,color=pmid))
        story.append(Paragraph("Contact Details", SH))
        ct = Table([[
            Paragraph("Phone", LB), Paragraph(str(emp["mobile"] or "—"), VL),
            Paragraph("Email", LB), Paragraph(str(emp["email"]  or "—"), VL),
        ]], colWidths=[3.5*cm,5*cm,3.5*cm,5*cm])
        ct.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),
            ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]))
        story += [ct, Spacer(1,0.5*cm)]

        story.append(HRFlowable(width="100%",thickness=1,color=pmid))
        story.append(Spacer(1,0.2*cm))
        story.append(Paragraph(
            f"Generated by SNJ Workforce System &bull; {datetime.now().strftime('%d %B %Y, %I:%M %p')}", FT))

        doc.build(story)
        buf.seek(0)
        safe = secure_filename(emp["full_name"] or "employee").replace(" ","_")
        return send_file(buf, as_attachment=True,
                         download_name=f"SNJ_{emp['employee_id']}_{safe}.pdf",
                         mimetype="application/pdf")
    except ImportError:
        return "ReportLab not installed.", 500

@app.route("/update_employee_search")
@login_required
def update_employee_search():
    q = request.args.get("q","").strip()
    employees = []
    if q:
        with get_db() as conn:
            employees = conn.execute(
                "SELECT * FROM employees WHERE full_name LIKE ? OR employee_id LIKE ? ORDER BY full_name",
                (f"%{q}%",f"%{q}%")
            ).fetchall()
    return render_template("search_select.html", employees=employees, q=q,
                           title="Update Employee Info", icon="✏️",
                           btn_label="Edit", btn_url="update_employee", btn_class="btn-primary")

@app.route("/print_employee_search")
@login_required
def print_employee_search():
    q = request.args.get("q","").strip()
    employees = []
    if q:
        with get_db() as conn:
            employees = conn.execute(
                "SELECT * FROM employees WHERE full_name LIKE ? OR employee_id LIKE ? ORDER BY full_name",
                (f"%{q}%",f"%{q}%")
            ).fetchall()
    return render_template("search_select.html", employees=employees, q=q,
                           title="Print Employee Details", icon="🖨️",
                           btn_label="Download PDF", btn_url="print_employee", btn_class="btn-success")

@app.route("/uploads/<filename>")
@login_required
def serve_upload(filename):
    path = os.path.join(UPLOAD_DIR, secure_filename(filename))
    if not os.path.exists(path): abort(404)
    return send_file(path)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n✅  SNJ Workforce running at http://0.0.0.0:{port}\n")
    app.run(debug=False, host="0.0.0.0", port=port)
