"""Jinja templates (auto-escaped because the names end in .html)."""
TEMPLATES = {}

TEMPLATES["base.html"] = """<!doctype html><html lang="en" data-bs-theme="dark"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{{INSTITUTE}} results</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<style>body{--bs-body-bg:#101a30;background:#101a30}.card,.side{background:#18254a;border:1px solid #2c3b66}
h1,h2,h3{font-family:Georgia,serif}.btn-primary{background:#d9a93f;border-color:#d9a93f;color:#101a30}
.num{font:700 2rem Georgia,serif;color:#e8bd5a}</style></head><body>
<nav class="container-fluid py-3 d-flex gap-3 flex-wrap align-items-center border-bottom">
<strong class="me-auto">{{INSTITUTE}}</strong>
{% if user %}<a href="/dashboard">Dashboard</a><a href="/rankers">Highest rankers</a>
<form method="post" action="/logout"><input type="hidden" name="csrf" value="{{csrf()}}"><button class="btn btn-sm btn-outline-light">Log out</button></form>{% endif %}</nav>
<main class="container-fluid py-4">{% for m in get_flashed_messages() %}<div class="alert alert-warning">{{m}}</div>{% endfor %}
{% block body %}{% endblock %}</main></body></html>"""

TEMPLATES["login.html"] = """{% extends "base.html" %}{% block body %}<div class="card p-4 mx-auto" style="max-width:420px">
<h1 class="h3">{{'Admin login' if admin else 'Log in'}}</h1><form method="post"><input type="hidden" name="csrf" value="{{csrf()}}">
<input class="form-control my-2" name="name" placeholder="{{'Admin name' if admin else 'Full name'}}" required>
{% if not admin %}<input class="form-control my-2" name="email" type="email" placeholder="Email" required>{% endif %}
<input class="form-control my-2" name="password" type="password" placeholder="Password" required>
<button class="btn btn-primary w-100">Log in</button></form>
<p class="mt-3 mb-0"><a href="/register/student">Register as student</a><br><a href="/register/teacher">Register as teacher</a><br>
<a href="{{'/login' if admin else '/login?admin=1'}}">{{'Student or teacher login' if admin else 'Admin login'}}</a></p></div>{% endblock %}"""

TEMPLATES["register.html"] = """{% extends "base.html" %}{% block body %}<div class="card p-4 mx-auto" style="max-width:760px">
<h1 class="h3">Register as {{role}}</h1><form method="post" class="row g-3"><input type="hidden" name="csrf" value="{{csrf()}}">
{% for f in fields %}<label class="col-md-6">{{('Roll number' if role=='student' else 'Teacher ID') if f=='id' else f.replace('_',' ').capitalize()}}
{% if f in ['department','gender','year','semester'] %}<select class="form-select" name="{{f}}" required><option value="">Choose</option>
{% for o in {'department':DEPTS,'gender':['Female','Male','Other'],'year':['1','2','3','4'],'semester':['1','2','3','4','5','6','7','8']}[f] %}<option {{'selected' if request.form.get(f)==o}}>{{o}}</option>{% endfor %}</select>
{% else %}<input class="form-control" name="{{f}}" type="{{'email' if f=='email' else 'text'}}" value="{{request.form.get(f,'')}}" required>{% endif %}</label>{% endfor %}
<label class="col-md-6">Password<input class="form-control" type="password" name="password" minlength="8" required></label>
<label class="col-md-6">Confirm password<input class="form-control" type="password" name="confirm" minlength="8" required></label>
<div><button class="btn btn-primary">Register</button> <a class="ms-3" href="/login">Back to login</a></div></form></div>{% endblock %}"""

TEMPLATES["dashboard.html"] = """{% extends "base.html" %}{% block body %}
{% macro post(url, label, style='outline-light') %}<form method="post" action="{{url}}" class="d-inline" onsubmit="return confirm('{{label}}: are you sure?')">
<input type="hidden" name="csrf" value="{{csrf()}}"><button class="btn btn-sm btn-{{style}}">{{label}}</button></form>{% endmacro %}
<div class="row g-4"><aside class="col-lg-3"><div class="side rounded p-3"><h2 class="h4">{{user.name}}</h2>
{% for k in ['id','department','year','semester','contact','email','gender'] if user.get(k) %}<div class="mb-2"><small class="text-secondary">{{'ID / Roll' if k=='id' else k.capitalize()}}</small><br>{{user[k]}}</div>{% endfor %}</div></aside>
<section class="col-lg-9">
{% if role=='student' %}<h2>Final results</h2>
{% for ck,r in finals %}<p class="mb-1">{{ck[3]}}, semester {{ck[2]}}</p><div class="row g-2 mb-3">
{% for label,v in [('Marks',(r.obtained|string)+' / '+(r.total|string)),('Percentage',r.pct),('Percentile',r.percentile),('CGPA',r.cgpa)] %}
<div class="col-6 col-md-3"><div class="card p-3"><span>{{label}}</span><span class="num">{{v}}</span></div></div>{% endfor %}</div>
{% else %}<p>Results appear once marks for every paper are published.</p>{% endfor %}
<h2>Marksheets</h2><div class="row g-3">{% for m in marks %}<div class="col-md-6"><a class="card p-3 text-decoration-none" href="/sheet/{{m.id}}">
<h3 class="h5">{{m.paper}} ({{m.code}})</h3>{{m.exam}}, {{m.date}}<br>{{m.teacher}} ({{m.teacher_id}})<br>{{m.obtained}} / {{m.total}}, grade {{m.grade}}</a></div>
{% else %}<p>No marksheets yet.</p>{% endfor %}</div>
{% elif role=='teacher' %}<h2>Upload marksheets</h2>
<form class="row g-2 mb-3">{% for k,n in [('year',4),('semester',8)] %}<div class="col-4"><select class="form-select" name="{{k}}" required><option value="">{{k.capitalize()}}</option>
{% for i in range(1,n+1) %}<option value="{{i}}" {{'selected' if sel[k]==i|string}}>{{k.capitalize()}} {{i}}</option>{% endfor %}</select></div>{% endfor %}
<div class="col-4"><button class="btn btn-outline-light">Show students</button></div></form>
{% if students %}<form method="post" action="/upload" enctype="multipart/form-data" class="card p-3"><input type="hidden" name="csrf" value="{{csrf()}}">
<input type="hidden" name="year" value="{{sel.year}}"><input type="hidden" name="semester" value="{{sel.semester}}">
<div class="row g-2">{% for k,l,t in [('exam','Examination name','text'),('paper','Paper name','text'),('code','Paper code','text'),('date','Exam date','date'),('total','Total marks','number'),('credits','Credits','number')] %}
<label class="col-md-4">{{l}}<input class="form-control" name="{{k}}" type="{{t}}" step="any" required></label>{% endfor %}</div>
<input class="form-control my-3" placeholder="Search by name or roll" oninput="for(const r of this.form.querySelectorAll('tbody tr'))r.hidden=!r.textContent.toLowerCase().includes(this.value.toLowerCase())">
<div class="table-responsive"><table class="table"><thead><tr><th>Roll</th><th>Name</th><th>Marks obtained</th><th>Marksheet PDF</th></tr></thead><tbody>
{% for s in students %}<tr><td>{{s.id}}</td><td>{{s.name}}</td><td><input class="form-control" type="number" step="any" min="0" name="marks_{{s.id}}"></td>
<td><input class="form-control" type="file" accept="application/pdf" name="file_{{s.id}}"></td></tr>{% endfor %}</tbody></table></div>
<button class="btn btn-primary">Publish marksheets</button></form>
{% elif sel.year %}<p>No students registered for this year and semester in your department.</p>{% endif %}
{% else %}<div class="row g-2 mb-3">{% for l,v in [('Students',students|length),('Teachers',teachers|length),('Marksheets',marks|length)] %}<div class="col-4"><div class="card p-3">{{l}}<span class="num">{{v}}</span></div></div>{% endfor %}</div>
{% for r,list in [('student',students),('teacher',teachers)] %}<h2>{{r.capitalize()}}s</h2><div class="table-responsive"><table class="table table-sm">
{% for u in list %}{% if loop.first %}<tr>{% for k in u if k not in ['password','active'] %}<th>{{k.replace('_',' ')}}</th>{% endfor %}<th>Actions</th></tr>{% endif %}
<tr>{% for k,v in u.items() if k not in ['password','active'] %}<td>{{v}}</td>{% endfor %}<td class="text-nowrap">{{post('/user/'+r+'/'+u.id+'/toggle','Deactivate' if u.active else 'Activate')}} {{post('/user/'+r+'/'+u.id+'/delete','Delete','outline-danger')}}</td></tr>
{% else %}<tr><td>None found.</td></tr>{% endfor %}</table></div>{% endfor %}{% endif %}
{% if role!='student' %}<h2 class="mt-4">{{'Upload history' if role=='teacher' else 'Uploaded marksheets'}}</h2>
<form class="d-flex gap-2 mb-2"><input class="form-control" name="q" value="{{q}}" placeholder="Search roll number (admin: also names and IDs)"><button class="btn btn-outline-light">Search</button></form>
<div class="table-responsive"><table class="table table-sm">{% for m in marks|reverse %}<tr><td>{{m.roll}}</td><td>{{m.student}}</td><td>{{m.code}}</td><td>{{m.exam}}</td><td>{{m.obtained}}/{{m.total}}</td>
<td class="text-nowrap"><a href="/sheet/{{m.id}}">View</a> {{post('/delete/'+m.id,'Delete','outline-danger')}}</td></tr>{% else %}<tr><td>Nothing uploaded yet.</td></tr>{% endfor %}</table></div>{% endif %}
{% if role=='admin' %}<h2>Activity</h2>{% for l in logs %}<div><small>{{l.at}}, {{l.by}}: {{l.action}}</small></div>{% endfor %}{% endif %}
</section></div>{% endblock %}"""

TEMPLATES["sheet.html"] = """{% extends "base.html" %}{% block body %}<div class="card p-4 mx-auto" style="max-width:700px">
<h1 class="h3 text-center">{{INSTITUTE}}</h1><p class="text-center">{{m.exam}}</p><table class="table">
{% for k in ['student','roll','department','year','semester','paper','code','teacher','teacher_id','date','total','obtained','grade'] %}<tr><th>{{k.replace('_',' ').capitalize()}}</th><td>{{m[k]}}</td></tr>{% endfor %}</table>
<div class="d-flex gap-2 flex-wrap"><a class="btn btn-primary" href="/pdf/{{m.id}}/original">Download PDF</a><a class="btn btn-outline-light" href="/pdf/{{m.id}}/generated">Download formatted marksheet</a></div></div>{% endblock %}"""

TEMPLATES["rankers.html"] = """{% extends "base.html" %}{% block body %}<h1>Highest rankers</h1>
<form class="row g-2 mb-4">{% for k,v in f.items() %}<div class="col-md-2"><input class="form-control" name="{{k}}" value="{{v}}" placeholder="{{k.capitalize()}}"></div>{% endfor %}<div class="col-md-2"><button class="btn btn-outline-light">Filter</button></div></form>
{% for ck,rows in boards %}<h2 class="h4">{{ck[0]}}, year {{ck[1]}}, semester {{ck[2]}}, {{ck[3]}}</h2><div class="row g-3 mb-4">
{% for r in rows %}<div class="col-md-4"><div class="card p-3"><span class="num">#{{r.rank}}</span><h3 class="h5">{{names.get(r.roll,r.roll)}}</h3>{{r.pct}}%, percentile {{r.percentile}}, CGPA {{r.cgpa}}</div></div>{% endfor %}</div>
{% else %}<p>No complete results match.</p>{% endfor %}{% endblock %}"""
