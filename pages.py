BASE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Results portal</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<style>body{background:#f3f6f8;color:#14283b}header{background:#183a5a;border-bottom:4px solid #c59b3a}
header a,header .btn-link{color:#fff;text-decoration:none}h1,h2{font-family:Georgia,serif}
.panel{background:#fff;border:1px solid #d5dee6;border-radius:6px;padding:1.25rem;margin-bottom:1rem}
.btn-primary{background:#183a5a;border-color:#183a5a}</style>
<header class="p-3 d-flex flex-wrap gap-3 align-items-center"><a class="me-auto fs-5" href="/">{{ college }}</a>
{% if g.user %}<a href="/{{ g.role }}">Dashboard</a><a href="/rankers">Highest rankers</a>
<form method="post" action="/logout"><input type="hidden" name="csrf" value="{{ csrf }}"><button class="btn btn-link p-0">Sign out</button></form>
{% else %}<a href="/login">Sign in</a><a href="/admin/login">Admin</a>{% endif %}</header>
<main class="container py-4">{% for m in get_flashed_messages() %}<div class="alert alert-info">{{ m }}</div>{% endfor %}
{% block body %}{% endblock %}</main></html>"""

def page(body):
    return '{% extends "base.html" %}{% block body %}' + body + "{% endblock %}"

CSRF = '<input type="hidden" name="csrf" value="{{ csrf }}">'

PAGES = {
"base.html": BASE,
"home.html": page("""<h1>Student result management</h1><p>View marksheets, publish marks and track results.</p>
<a class="btn btn-primary" href="/login">Sign in</a> <a class="btn btn-outline-dark" href="/register/student">Register as student</a>
<a class="btn btn-outline-dark" href="/register/teacher">Register as teacher</a>"""),
"register.html": page("""<h1>Register as {{ role }}</h1><form method="post" class="panel row g-3">""" + CSRF + """
{% for f in fields %}<label class="col-md-6">{{ f.replace('_',' ')|capitalize }}
<input class="form-control" name="{{ f }}" value="{{ request.form.get(f,'') }}" required></label>{% endfor %}
<label class="col-md-6">Password<input class="form-control" type="password" name="password" minlength="8" required></label>
<label class="col-md-6">Confirm password<input class="form-control" type="password" name="confirm" required></label>
<div><button class="btn btn-primary">Register</button></div></form>"""),
"login.html": page("""<h1>{{ 'Admin sign in' if admin else 'Sign in' }}</h1><form method="post" class="panel col-md-6">""" + CSRF + """
<label class="d-block mb-2">{{ 'Admin name' if admin else 'Full name' }}<input class="form-control" name="name" required></label>
{% if not admin %}<label class="d-block mb-2">Email<input class="form-control" type="email" name="email" required></label>{% endif %}
<label class="d-block mb-3">Password<input class="form-control" type="password" name="password" required></label>
<button class="btn btn-primary">Sign in</button></form>"""),
"student.html": page("""<div class="row"><aside class="col-lg-3"><div class="panel"><h2 class="h5">{{ g.user.name }}</h2>
{% for k in ['roll','department','year','semester','contact','email','gender'] %}<div><b>{{ k|capitalize }}:</b> {{ g.user[k] }}</div>{% endfor %}
</div></aside><section class="col-lg-9"><h2>Marksheets</h2><div class="row">
{% for m in marks %}<div class="col-md-6"><a class="panel d-block text-reset text-decoration-none" href="/marksheet/{{ m.id }}">
<b>{{ m.paper }}</b> ({{ m.code }})<br>{{ m.exam }}, {{ m.date }}<br>{{ m.teacher }} ({{ m.teacher_id }})<br>
{{ m.obtained }} / {{ m.total }}, grade {{ m.grade }}</a></div>{% else %}<p>No marksheets yet. They appear here once your teacher publishes them.</p>{% endfor %}</div>
<h2>Final results</h2>{% if cgpa is not none %}<p class="fs-4">CGPA: {{ cgpa }}</p>{% endif %}
{% for k, r in results.items() %}<div class="panel"><h3 class="h6">{{ k[4] }}, {{ k[0] }}, semester {{ k[3] }}</h3>
Total {{ r.total }}, obtained {{ r.obtained }}, percentage {{ r.percentage }}%, percentile {{ r.percentile }}, SGPA {{ r.sgpa }}</div>
{% else %}<p>A result appears once all published papers for your class include your marks.</p>{% endfor %}</section></div>"""),
"marksheet.html": page("""<div class="panel"><h1 class="h3 text-center">{{ college }}</h1><table class="table table-bordered">
{% for label, v in [('Student',s.name),('Roll number',m.roll),('Department',m.department),('Year',m.year),('Semester',m.semester),
('Examination',m.exam),('Subject',m.paper),('Paper code',m.code),('Teacher',m.teacher ~ ' (' ~ m.teacher_id ~ ')'),('Date',m.date),
('Total marks',m.total),('Marks obtained',m.obtained),('Grade',m.grade)] %}<tr><th>{{ label }}</th><td>{{ v }}</td></tr>{% endfor %}</table>
<a class="btn btn-primary" href="/marksheet/{{ m.id }}/original">Download PDF</a>
<a class="btn btn-outline-dark" href="/marksheet/{{ m.id }}/generated">Download formatted result</a></div>"""),
"teacher.html": page("""<div class="row"><aside class="col-lg-3"><div class="panel"><h2 class="h5">{{ g.user.name }}</h2>
{% for k in ['teacher_id','department','contact','email'] %}<div>{{ g.user[k] }}</div>{% endfor %}</div></aside><section class="col-lg-9">
<h2>Upload marks</h2><form method="post" enctype="multipart/form-data" class="panel row g-3">""" + CSRF + """
<label class="col-12">Student<input class="form-control" name="roll" list="st" placeholder="Search by name or roll number" required></label>
<datalist id="st">{% for r, s in students.items() %}<option value="{{ r }}">{{ s.name }}</option>{% endfor %}</datalist>
{% for n, l, t in [('academic_year','Academic year','number'),('year','Student year','number'),('semester','Semester','number'),
('exam','Examination name','text'),('paper','Paper name','text'),('code','Paper code','text'),('date','Exam date','date'),
('total','Total marks','number'),('obtained','Marks obtained','number'),('credits','Credits','number')] %}
<label class="col-md-4">{{ l }}<input class="form-control" name="{{ n }}" type="{{ t }}" step="any" {% if n=='exam' %}value="Semester Examination"{% endif %} required></label>{% endfor %}
<label class="col-md-8">Marksheet PDF (max 5 MB)<input class="form-control" type="file" name="pdf" accept=".pdf" required></label>
<label class="col-12"><input type="checkbox" name="replace"> Replace my existing upload for this paper</label>
<div><button class="btn btn-primary">Publish</button></div></form>
<h2>Upload history</h2><form class="mb-2"><input class="form-control" name="q" value="{{ q }}" placeholder="Search roll number"></form>
<div class="table-responsive"><table class="table bg-white">{% for m in marks %}<tr><td>{{ m.roll }}</td><td>{{ m.code }}</td><td>{{ m.exam }}</td><td>{{ m.uploaded }}</td>
<td><a href="/marksheet/{{ m.id }}">View</a></td><td><form method="post" action="/delete/{{ m.id }}" onsubmit="return confirm('Delete this marksheet?')">""" + CSRF + """<button class="btn btn-sm btn-outline-danger">Delete</button></form></td></tr>{% endfor %}</table></div></section></div>"""),
"rankers.html": page("""<h1>Highest rankers</h1>{% if keys %}<form class="mb-3"><select class="form-select" name="c" onchange="this.form.submit()">
{% for k in keys %}<option value="{{ loop.index0 }}" {% if loop.index0==i %}selected{% endif %}>{{ k[1] }}, year {{ k[2] }}, semester {{ k[3] }}, {{ k[4] }} ({{ k[0] }})</option>{% endfor %}</select></form>{% endif %}
{% for r in rows %}<div class="panel"><h2 class="h4">Rank {{ r.rank }}: {{ r.name }}</h2>Percentage {{ r.percentage }}%, percentile {{ r.percentile }}, SGPA {{ r.sgpa }}</div>
{% else %}<p>No complete results yet.</p>{% endfor %}"""),
"admin.html": page("""<h1>Admin</h1><form class="mb-3"><input class="form-control" name="q" value="{{ q }}" placeholder="Search by name or ID"></form>
{% for role, users in people.items() %}<h2>{{ role|capitalize }}s ({{ users|length }})</h2><div class="table-responsive"><table class="table table-sm bg-white">
<tr>{% for f in fields[role] %}<th>{{ f.replace('_',' ')|capitalize }}</th>{% endfor %}<th>Access</th></tr>
{% for id, u in users.items() %}<tr>{% for f in fields[role] %}<td>{{ u[f] }}</td>{% endfor %}<td><form method="post" action="/admin/toggle/{{ role }}/{{ id }}">""" + CSRF + """
<button class="btn btn-sm btn-outline-dark">{{ 'Deactivate' if u.active else 'Activate' }}</button></form></td></tr>{% endfor %}</table></div>{% endfor %}
<h2>Uploads ({{ marks|length }})</h2><div class="table-responsive"><table class="table bg-white">{% for m in marks %}<tr><td>{{ m.roll }}</td><td>{{ m.code }}</td><td>{{ m.teacher }}</td><td>{{ m.uploaded }}</td>
<td><a href="/marksheet/{{ m.id }}">View</a></td><td><form method="post" action="/delete/{{ m.id }}" onsubmit="return confirm('Delete this marksheet?')">""" + CSRF + """<button class="btn btn-sm btn-outline-danger">Delete</button></form></td></tr>{% endfor %}</table></div>"""),
}
