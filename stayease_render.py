from flask import Flask, request, redirect, session, url_for, render_template_string, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import sqlite3
from datetime import date
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-hosting")
DB = "stayease.db"

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT,
      role TEXT, student_id INTEGER
    );
    CREATE TABLE IF NOT EXISTS students(
      id INTEGER PRIMARY KEY, name TEXT NOT NULL, course TEXT, phone TEXT,
      guardian TEXT, username TEXT UNIQUE
    );
    CREATE TABLE IF NOT EXISTS rooms(
      id INTEGER PRIMARY KEY, room_no TEXT UNIQUE, room_type TEXT,
      capacity INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS allocations(
      id INTEGER PRIMARY KEY, student_id INTEGER UNIQUE, room_id INTEGER,
      FOREIGN KEY(student_id) REFERENCES students(id),
      FOREIGN KEY(room_id) REFERENCES rooms(id)
    );
    CREATE TABLE IF NOT EXISTS fees(
      id INTEGER PRIMARY KEY, student_id INTEGER, amount REAL,
      month TEXT, status TEXT DEFAULT 'Pending'
    );
    CREATE TABLE IF NOT EXISTS attendance(
      id INTEGER PRIMARY KEY, student_id INTEGER, day TEXT, status TEXT
    );
    CREATE TABLE IF NOT EXISTS complaints(
      id INTEGER PRIMARY KEY, student_id INTEGER, message TEXT,
      status TEXT DEFAULT 'Open'
    );
    CREATE TABLE IF NOT EXISTS notices(
      id INTEGER PRIMARY KEY, title TEXT, body TEXT, created TEXT
    );
    CREATE TABLE IF NOT EXISTS visitors(
      id INTEGER PRIMARY KEY, visitor TEXT, student_name TEXT,
      purpose TEXT, visit_date TEXT
    );
    """)
    if not con.execute("SELECT id FROM users WHERE username='admin'").fetchone():
        con.execute("INSERT INTO users(username,password,role) VALUES(?,?,?)",
                    ("admin", generate_password_hash("admin123"), "admin"))
    con.commit()
    con.close()

def login_required(role=None):
    def deco(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("uid"):
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                return redirect(url_for("home"))
            return fn(*args, **kwargs)
        return wrapped
    return deco

# Create the SQLite tables when the hosted WSGI server imports this module.
init_db()

BASE = """
<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>StayEase</title><style>
*{box-sizing:border-box}body{margin:0;font-family:Arial;background:#f5f2ff;color:#28213d}
header{background:#4b258b;color:white;padding:17px 22px;display:flex;justify-content:space-between;align-items:center}
header a{color:white;text-decoration:none;margin-left:12px}.wrap{max-width:1050px;margin:22px auto;padding:0 14px}
h1,h2{color:#4b258b}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px}
.card{background:white;border-radius:14px;padding:18px;box-shadow:0 3px 14px #30204a12;margin-bottom:14px}
.stat{font-size:28px;font-weight:bold;color:#6c3db0}input,select,textarea{width:100%;padding:11px;border:1px solid #d8cde9;border-radius:8px;margin:6px 0 12px}
button,.btn{background:#6336a2;color:white;border:0;padding:10px 15px;border-radius:8px;text-decoration:none;cursor:pointer;display:inline-block}
.danger{background:#b83255}table{width:100%;border-collapse:collapse;background:white}td,th{padding:10px;border-bottom:1px solid #eee;text-align:left}
nav{padding:12px;background:#eee7fa;border-radius:10px;margin-bottom:16px}nav a{margin:5px 9px;color:#4b258b;text-decoration:none}
small{color:#71677e}.msg{padding:10px;background:#e8ddfa;border-radius:8px;margin:10px 0}
@media(max-width:600px){header{display:block}header a{display:inline-block;margin:8px 8px 0 0}table{font-size:13px}}
</style></head><body><header><b>StayEase</b><span>
{% if session.get('uid') %}{{session.get('username')}} · <a href="{{url_for('logout')}}">Logout</a>{% endif %}
</span></header><div class="wrap">
{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="msg">{{m}}</div>{% endfor %}{% endwith %}
{% if session.get('uid') %}<nav>
<a href="{{url_for('home')}}">Dashboard</a>
{% if session.get('role')=='admin' %}
<a href="{{url_for('students')}}">Students</a><a href="{{url_for('rooms')}}">Rooms</a>
<a href="{{url_for('fees')}}">Fees</a><a href="{{url_for('attendance')}}">Attendance</a>
<a href="{{url_for('complaints')}}">Complaints</a><a href="{{url_for('notices')}}">Notices</a>
<a href="{{url_for('visitors')}}">Visitors</a>
{% else %}<a href="{{url_for('my_profile')}}">My Profile</a><a href="{{url_for('my_fees')}}">My Fees</a>
<a href="{{url_for('my_attendance')}}">Attendance</a><a href="{{url_for('my_complaints')}}">Complaints</a><a href="{{url_for('notices')}}">Notices</a>{% endif %}
</nav>{% endif %}
{{content|safe}}</div></body></html>
"""

def page(content, **kw):
    return render_template_string(BASE, content=render_template_string(content, **kw))

@app.route("/", methods=["GET"])
def login():
    if session.get("uid"): return redirect(url_for("home"))
    return page("""<div class="card" style="max-width:420px;margin:45px auto"><h1>Welcome to StayEase</h1>
    <p>Smart Hostel Management System</p><form method="post" action="{{url_for('do_login')}}">
    <label>Username</label><input name="username" required><label>Password</label><input name="password" type="password" required>
    <button>Login</button></form><small>Demo admin: admin / admin123</small></div>""")

@app.post("/login")
def do_login():
    con=db(); u=con.execute("SELECT * FROM users WHERE username=?",(request.form["username"],)).fetchone(); con.close()
    if u and check_password_hash(u["password"],request.form["password"]):
        session.update(uid=u["id"],username=u["username"],role=u["role"],student_id=u["student_id"])
        return redirect(url_for("home"))
    flash("Incorrect username or password."); return redirect(url_for("login"))

@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))

@app.route("/dashboard")
@login_required()
def home():
    if session["role"]=="student": return redirect(url_for("my_profile"))
    con=db()
    counts=[con.execute("SELECT COUNT(*) FROM students").fetchone()[0],
            con.execute("SELECT COUNT(*) FROM rooms").fetchone()[0],
            con.execute("SELECT COUNT(*) FROM allocations").fetchone()[0],
            con.execute("SELECT COUNT(*) FROM fees WHERE status='Pending'").fetchone()[0]]
    con.close()
    return page("""<h1>Admin Dashboard</h1><div class="grid">
    {% for label,n in [('Students',c[0]),('Rooms',c[1]),('Occupied beds',c[2]),('Pending fees',c[3])] %}
    <div class="card"><small>{{label}}</small><div class="stat">{{n}}</div></div>{% endfor %}</div>
    <div class="card"><h2>Welcome to StayEase</h2>Manage students, rooms, fees, attendance and hostel services from one place.</div>""",c=counts)

@app.route("/students",methods=["GET","POST"])
@login_required("admin")
def students():
    con=db()
    if request.method=="POST":
        name=request.form["name"].strip(); username=request.form["username"].strip()
        try:
            cur=con.execute("INSERT INTO students(name,course,phone,guardian,username) VALUES(?,?,?,?,?)",
              (name,request.form.get("course"),request.form.get("phone"),request.form.get("guardian"),username))
            sid=cur.lastrowid
            con.execute("INSERT INTO users(username,password,role,student_id) VALUES(?,?,?,?)",
              (username,generate_password_hash(request.form["password"]),"student",sid))
            con.commit(); flash("Student and login account added.")
        except sqlite3.IntegrityError: flash("Username already exists.")
    rows=con.execute("SELECT * FROM students ORDER BY id DESC").fetchall(); con.close()
    return page("""<h1>Student Management</h1><div class="card"><h2>Add Student</h2><form method="post">
    <input name="name" placeholder="Student full name" required><input name="course" placeholder="Course / Class">
    <input name="phone" placeholder="Phone"><input name="guardian" placeholder="Guardian name">
    <input name="username" placeholder="Student login username" required><input name="password" type="password" placeholder="Temporary password" required>
    <button>Add Student</button></form></div><div class="card"><h2>Student List</h2><table><tr><th>Name</th><th>Course</th><th>Username</th><th>Action</th></tr>
    {% for s in rows %}<tr><td>{{s.name}}</td><td>{{s.course or '-'}}</td><td>{{s.username}}</td><td><a class="btn danger" href="{{url_for('delete_student',sid=s.id)}}">Delete</a></td></tr>{% else %}<tr><td colspan="4">No students yet.</td></tr>{% endfor %}</table></div>""",rows=rows)

@app.route("/students/delete/<int:sid>")
@login_required("admin")
def delete_student(sid):
    con=db(); con.execute("DELETE FROM users WHERE student_id=?",(sid,)); con.execute("DELETE FROM allocations WHERE student_id=?",(sid,))
    for t in ("fees","attendance","complaints"): con.execute(f"DELETE FROM {t} WHERE student_id=?",(sid,))
    con.execute("DELETE FROM students WHERE id=?",(sid,)); con.commit(); con.close(); flash("Student deleted."); return redirect(url_for("students"))

@app.route("/rooms",methods=["GET","POST"])
@login_required("admin")
def rooms():
    con=db()
    if request.method=="POST":
        try: con.execute("INSERT INTO rooms(room_no,room_type,capacity) VALUES(?,?,?)",(request.form["room_no"],request.form["room_type"],int(request.form["capacity"]))); con.commit(); flash("Room added.")
        except sqlite3.IntegrityError: flash("Room number already exists.")
    rows=con.execute("""SELECT r.*,COUNT(a.id) occupied FROM rooms r LEFT JOIN allocations a ON a.room_id=r.id GROUP BY r.id""").fetchall()
    students_list=con.execute("SELECT * FROM students WHERE id NOT IN (SELECT student_id FROM allocations)").fetchall()
    con.close()
    return page("""<h1>Room Management</h1><div class="card"><form method="post"><input name="room_no" placeholder="Room number" required>
    <input name="room_type" placeholder="Room type (Single/Double)" required><input name="capacity" type="number" min="1" placeholder="Bed capacity" required><button>Add Room</button></form></div>
    <div class="card"><table><tr><th>Room</th><th>Type</th><th>Capacity</th><th>Occupied</th><th>Available</th></tr>
    {% for r in rows %}<tr><td>{{r.room_no}}</td><td>{{r.room_type}}</td><td>{{r.capacity}}</td><td>{{r.occupied}}</td><td>{{r.capacity-r.occupied}}</td></tr>{% else %}<tr><td colspan="5">No rooms added.</td></tr>{% endfor %}</table></div>
    <div class="card"><h2>Allocate Room</h2><form method="post" action="{{url_for('allocate')}}"><select name="student_id" required>{% for s in ss %}<option value="{{s.id}}">{{s.name}}</option>{% endfor %}</select>
    <select name="room_id" required>{% for r in rows if r.occupied<r.capacity %}<option value="{{r.id}}">{{r.room_no}} ({{r.capacity-r.occupied}} available)</option>{% endfor %}</select><button>Allocate</button></form></div>""",rows=rows,ss=students_list)

@app.post("/allocate")
@login_required("admin")
def allocate():
    con=db(); sid=int(request.form["student_id"]); rid=int(request.form["room_id"])
    r=con.execute("SELECT capacity,(SELECT COUNT(*) FROM allocations WHERE room_id=?) n FROM rooms WHERE id=?",(rid,rid)).fetchone()
    if r and r["n"]<r["capacity"]:
        try: con.execute("INSERT INTO allocations(student_id,room_id) VALUES(?,?)",(sid,rid)); con.commit(); flash("Room allocated.")
        except sqlite3.IntegrityError: flash("Student already has a room.")
    else: flash("Room is full or unavailable.")
    con.close(); return redirect(url_for("rooms"))

@app.route("/fees",methods=["GET","POST"])
@login_required("admin")
def fees():
    con=db()
    if request.method=="POST":
        con.execute("INSERT INTO fees(student_id,amount,month,status) VALUES(?,?,?,?)",(request.form["student_id"],float(request.form["amount"]),request.form["month"],request.form["status"])); con.commit(); flash("Fee record saved.")
    rows=con.execute("SELECT f.*,s.name FROM fees f JOIN students s ON s.id=f.student_id ORDER BY f.id DESC").fetchall()
    ss=con.execute("SELECT * FROM students").fetchall(); con.close()
    return page("""<h1>Fee Management</h1><div class="card"><form method="post"><select name="student_id">{% for s in ss %}<option value="{{s.id}}">{{s.name}}</option>{% endfor %}</select>
    <input name="amount" type="number" step="0.01" placeholder="Amount" required><input name="month" placeholder="Month (e.g. Jan 2027)" required>
    <select name="status"><option>Pending</option><option>Paid</option></select><button>Save Fee</button></form></div>
    <div class="card"><table><tr><th>Student</th><th>Month</th><th>Amount</th><th>Status</th></tr>{% for f in rows %}<tr><td>{{f.name}}</td><td>{{f.month}}</td><td>₹{{f.amount}}</td><td>{{f.status}}</td></tr>{% else %}<tr><td colspan="4">No fee records.</td></tr>{% endfor %}</table></div>""",rows=rows,ss=ss)

@app.route("/attendance",methods=["GET","POST"])
@login_required("admin")
def attendance():
    con=db()
    if request.method=="POST":
        con.execute("INSERT INTO attendance(student_id,day,status) VALUES(?,?,?)",(request.form["student_id"],request.form.get("day") or str(date.today()),request.form["status"])); con.commit(); flash("Attendance saved.")
    rows=con.execute("SELECT a.*,s.name FROM attendance a JOIN students s ON s.id=a.student_id ORDER BY a.id DESC").fetchall()
    ss=con.execute("SELECT * FROM students").fetchall(); con.close()
    return page("""<h1>Attendance</h1><div class="card"><form method="post"><select name="student_id">{% for s in ss %}<option value="{{s.id}}">{{s.name}}</option>{% endfor %}</select>
    <input type="date" name="day" value="{{today}}"><select name="status"><option>Present</option><option>Absent</option></select><button>Save Attendance</button></form></div>
    <div class="card"><table><tr><th>Student</th><th>Date</th><th>Status</th></tr>{% for a in rows %}<tr><td>{{a.name}}</td><td>{{a.day}}</td><td>{{a.status}}</td></tr>{% else %}<tr><td colspan="3">No attendance yet.</td></tr>{% endfor %}</table></div>""",rows=rows,ss=ss,today=str(date.today()))

@app.route("/complaints",methods=["GET","POST"])
@login_required()
def complaints():
    con=db()
    if request.method=="POST" and session["role"]=="student":
        con.execute("INSERT INTO complaints(student_id,message) VALUES(?,?)",(session["student_id"],request.form["message"])); con.commit(); flash("Complaint submitted.")
    if request.args.get("resolve") and session["role"]=="admin":
        con.execute("UPDATE complaints SET status='Resolved' WHERE id=?",(request.args["resolve"],)); con.commit()
    if session["role"]=="admin": rows=con.execute("SELECT c.*,s.name FROM complaints c JOIN students s ON s.id=c.student_id ORDER BY c.id DESC").fetchall()
    else: rows=con.execute("SELECT c.*,? name FROM complaints c WHERE student_id=? ORDER BY id DESC",(session["username"],session["student_id"])).fetchall()
    con.close()
    return page("""<h1>Complaints</h1>{% if session.get('role')=='student' %}<div class="card"><form method="post"><textarea name="message" placeholder="Describe your complaint" required></textarea><button>Submit Complaint</button></form></div>{% endif %}
    <div class="card"><table><tr><th>Student</th><th>Complaint</th><th>Status</th><th></th></tr>{% for c in rows %}<tr><td>{{c.name}}</td><td>{{c.message}}</td><td>{{c.status}}</td><td>{% if session.get('role')=='admin' and c.status=='Open' %}<a class="btn" href="{{url_for('complaints',resolve=c.id)}}">Resolve</a>{% endif %}</td></tr>{% else %}<tr><td colspan="4">No complaints.</td></tr>{% endfor %}</table></div>""",rows=rows)

@app.route("/notices",methods=["GET","POST"])
@login_required()
def notices():
    con=db()
    if request.method=="POST" and session["role"]=="admin":
        con.execute("INSERT INTO notices(title,body,created) VALUES(?,?,?)",(request.form["title"],request.form["body"],str(date.today()))); con.commit(); flash("Notice published.")
    rows=con.execute("SELECT * FROM notices ORDER BY id DESC").fetchall(); con.close()
    return page("""<h1>Notice Board</h1>{% if session.get('role')=='admin' %}<div class="card"><form method="post"><input name="title" placeholder="Notice title" required><textarea name="body" placeholder="Notice details" required></textarea><button>Publish Notice</button></form></div>{% endif %}
    {% for n in rows %}<div class="card"><h2>{{n.title}}</h2><p>{{n.body}}</p><small>{{n.created}}</small></div>{% else %}<p>No notices published.</p>{% endfor %}""",rows=rows)

@app.route("/visitors",methods=["GET","POST"])
@login_required("admin")
def visitors():
    con=db()
    if request.method=="POST":
        con.execute("INSERT INTO visitors(visitor,student_name,purpose,visit_date) VALUES(?,?,?,?)",(request.form["visitor"],request.form["student_name"],request.form["purpose"],request.form.get("visit_date") or str(date.today()))); con.commit(); flash("Visitor entry saved.")
    rows=con.execute("SELECT * FROM visitors ORDER BY id DESC").fetchall(); con.close()
    return page("""<h1>Visitor Register</h1><div class="card"><form method="post"><input name="visitor" placeholder="Visitor name" required><input name="student_name" placeholder="Student to visit" required><input name="purpose" placeholder="Purpose" required><input type="date" name="visit_date"><button>Save Visitor</button></form></div>
    <div class="card"><table><tr><th>Visitor</th><th>Student</th><th>Purpose</th><th>Date</th></tr>{% for v in rows %}<tr><td>{{v.visitor}}</td><td>{{v.student_name}}</td><td>{{v.purpose}}</td><td>{{v.visit_date}}</td></tr>{% else %}<tr><td colspan="4">No visitor entries.</td></tr>{% endfor %}</table></div>""",rows=rows)

@app.route("/me")
@login_required("student")
def my_profile():
    con=db(); s=con.execute("SELECT * FROM students WHERE id=?",(session["student_id"],)).fetchone()
    a=con.execute("SELECT r.room_no,r.room_type FROM allocations a JOIN rooms r ON r.id=a.room_id WHERE a.student_id=?",(session["student_id"],)).fetchone(); con.close()
    return page("""<h1>My Profile</h1><div class="card"><h2>{{s.name}}</h2><p>Course: {{s.course or '-'}}</p><p>Phone: {{s.phone or '-'}}</p><p>Guardian: {{s.guardian or '-'}}</p><p>Room: {{a.room_no if a else 'Not allocated'}}</p></div>""",s=s,a=a)

@app.route("/my-fees")
@login_required("student")
def my_fees():
    con=db(); rows=con.execute("SELECT * FROM fees WHERE student_id=? ORDER BY id DESC",(session["student_id"],)).fetchall(); con.close()
    return page("""<h1>My Fees</h1><div class="card"><table><tr><th>Month</th><th>Amount</th><th>Status</th></tr>{% for f in rows %}<tr><td>{{f.month}}</td><td>₹{{f.amount}}</td><td>{{f.status}}</td></tr>{% else %}<tr><td colspan="3">No fee records.</td></tr>{% endfor %}</table></div>""",rows=rows)

@app.route("/my-attendance")
@login_required("student")
def my_attendance():
    con=db(); rows=con.execute("SELECT * FROM attendance WHERE student_id=? ORDER BY id DESC",(session["student_id"],)).fetchall(); con.close()
    return page("""<h1>My Attendance</h1><div class="card"><table><tr><th>Date</th><th>Status</th></tr>{% for a in rows %}<tr><td>{{a.day}}</td><td>{{a.status}}</td></tr>{% else %}<tr><td colspan="2">No attendance records.</td></tr>{% endfor %}</table></div>""",rows=rows)

if __name__ == "__main__":
    init_db()
    print("StayEase is running at http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
