import os
import uuid
from datetime import datetime
from flask import Flask, request, jsonify, session, render_template, send_from_directory
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Progress, Assignment, Resource, StickyNote

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

app = Flask(__name__, template_folder=BASE_DIR)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev_key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///portal.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

os.makedirs(os.path.join(UPLOAD_FOLDER, 'assignments'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'resources'), exist_ok=True)

db.init_app(app)

with app.app_context():
    db.create_all()
    # Seed initial data if empty
    if not User.query.filter_by(username='admin').first():
        admin = User(username='admin', password=generate_password_hash('password'), role='admin', full_name='Admin House', enroll_no='ADMIN-001')
        db.session.add(admin)
        db.session.commit()

# Serve HTML frontend
@app.route('/')
def index():
    return render_template('gla_exam_portal.html')

# API Auth
@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    u = data.get('username')
    p = data.get('password')
    user = User.query.filter_by(username=u).first()
    if user and check_password_hash(user.password, p):
        session['user_id'] = user.id
        return jsonify({
            "status": "success",
            "user": {"id": user.id, "username": user.username, "name": user.full_name, "role": user.role, "enroll_no": user.enroll_no}
        })
    return jsonify({"status": "error", "message": "Invalid credentials"}), 401

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.pop('user_id', None)
    return jsonify({"status": "success"})

@app.route('/api/auth/me', methods=['GET'])
def me():
    user = get_current_user()
    if user:
        return jsonify({
            "status": "success",
            "user": {"id": user.id, "username": user.username, "name": user.full_name, "role": user.role, "enroll_no": user.enroll_no}
        })
    return jsonify({"status": "unauthorized"}), 401

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    if User.query.filter_by(username=data['username']).first():
        return jsonify({"status": "error", "message": "Username already exists"}), 400
    new_user = User(
        username=data['username'],
        password=generate_password_hash(data['password']),
        full_name=data['name'],
        enroll_no=data.get('enrollNo', f"NEW-{uuid.uuid4().hex[:4].upper()}"),
        role='student'
    )
    db.session.add(new_user)
    db.session.commit()
    session['user_id'] = new_user.id
    return jsonify({"status": "success", "user": {
        "id": new_user.id, "username": new_user.username, "name": new_user.full_name, "role": new_user.role, "enroll_no": new_user.enroll_no
    }})

def get_current_user():
    if 'user_id' in session:
        return db.session.get(User, session['user_id'])
    return None

# Student API
@app.route('/api/student/progress', methods=['GET', 'POST'])
def handle_progress():
    user = get_current_user()
    if not user: return jsonify({"status": "unauthorized"}), 401

    if request.method == 'GET':
        prog_records = Progress.query.filter_by(user_id=user.id).all()
        res = {}
        for r in prog_records:
            res[r.subject_id] = {
                "enabled": r.enabled,
                "topics": [t.lower() == 'true' for t in r.topics_state.split(',')] if r.topics_state else []
            }
        return jsonify(res)
    else: # POST
        data = request.json # {subject_id: {enabled: true, topics: [bool, bool, ...]}}
        for subj_id, subj_data in data.items():
            p = Progress.query.filter_by(user_id=user.id, subject_id=subj_id).first()
            if not p:
                p = Progress(user_id=user.id, subject_id=subj_id)
                db.session.add(p)
            p.enabled = subj_data.get('enabled', False)
            topics = subj_data.get('topics', [])
            p.topics_state = ",".join(['true' if val else 'false' for val in topics])
        db.session.commit()
        return jsonify({"status": "success"})

@app.route('/api/student/assignments', methods=['GET', 'POST'])
def handle_assignments():
    user = get_current_user()
    if not user: return jsonify({"status": "unauthorized"}), 401

    if request.method == 'GET':
        assignments = Assignment.query.filter_by(user_id=user.id).all()
        return jsonify([{
            "id": a.id, "subject": a.subject_id, "title": a.title, "date": a.due_date, 
            "fileName": a.file_name, "filePath": a.file_path, "done": a.done
        } for a in assignments])
    else:
        # Using form data for file uploads
        subject = request.form.get('subject')
        title = request.form.get('title')
        date = request.form.get('date')
        
        file_path = None
        file_name = None
        if 'file' in request.files:
            file = request.files['file']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                unique_filename = f"{uuid.uuid4().hex}_{filename}"
                dest = os.path.join(app.config['UPLOAD_FOLDER'], 'assignments', unique_filename)
                file.save(dest)
                file_path = f"/uploads/assignments/{unique_filename}"
                file_name = filename

        a = Assignment(user_id=user.id, subject_id=subject, title=title, due_date=date, file_name=file_name, file_path=file_path)
        db.session.add(a)
        db.session.commit()
        return jsonify({"status": "success"})

@app.route('/api/student/assignments/<int:aid>', methods=['PUT', 'DELETE'])
def update_assignment(aid):
    user = get_current_user()
    if not user: return jsonify({"status": "unauthorized"}), 401
    a = Assignment.query.filter_by(id=aid, user_id=user.id).first()
    if not a: return jsonify({"status": "error", "message": "Not found"}), 404
    
    if request.method == 'PUT':
        data = request.json
        if 'done' in data: a.done = data['done']
        db.session.commit()
        return jsonify({"status": "success"})
    elif request.method == 'DELETE':
        if a.file_path:
            try:
                os.remove(os.path.join(BASE_DIR, a.file_path.strip("/")))
            except:
                pass
        db.session.delete(a)
        db.session.commit()
        return jsonify({"status": "success"})

@app.route('/api/student/resources', methods=['GET', 'POST'])
def handle_resources():
    user = get_current_user()
    if not user: return jsonify({"status": "unauthorized"}), 401

    if request.method == 'GET':
        resources = Resource.query.filter_by(user_id=user.id).all()
        return jsonify([{
            "id": r.id, "type": r.type, "subject": r.subject_id, "title": r.title,
            "fileName": r.file_name, "filePath": r.file_path, "addedOn": r.added_on
        } for r in resources])
    else:
        res_type = request.form.get('type')
        subject = request.form.get('subject')
        title = request.form.get('title')
        
        file_path = None
        file_name = None
        if 'file' in request.files:
            file = request.files['file']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                unique_filename = f"{uuid.uuid4().hex}_{filename}"
                dest = os.path.join(app.config['UPLOAD_FOLDER'], 'resources', unique_filename)
                file.save(dest)
                file_path = f"/uploads/resources/{unique_filename}"
                file_name = filename
                
        now_str = datetime.now().strftime("%d %b, %Y")

        r = Resource(user_id=user.id, type=res_type, subject_id=subject, title=title, file_name=file_name, file_path=file_path, added_on=now_str)
        db.session.add(r)
        db.session.commit()
        return jsonify({"status": "success"})

@app.route('/api/student/resources/<int:rid>', methods=['DELETE'])
def delete_resource(rid):
    user = get_current_user()
    if not user: return jsonify({"status": "unauthorized"}), 401
    r = Resource.query.filter_by(id=rid, user_id=user.id).first()
    if not r: return jsonify({"status": "error", "message": "Not found"}), 404
    if r.file_path:
        try:
            os.remove(os.path.join(BASE_DIR, r.file_path.strip("/")))
        except:
            pass
    db.session.delete(r)
    db.session.commit()
    return jsonify({"status": "success"})


@app.route('/api/student/notes', methods=['GET', 'POST'])
def handle_notes():
    user = get_current_user()
    if not user: return jsonify({"status": "unauthorized"}), 401

    if request.method == 'GET':
        notes = StickyNote.query.filter_by(user_id=user.id).all()
        return jsonify([{"id": n.id, "text": n.text, "date": n.date} for n in notes])
    else:
        data = request.json
        n = StickyNote(user_id=user.id, text=data.get('text'), date=data.get('date'))
        db.session.add(n)
        db.session.commit()
        return jsonify({"status": "success", "id": n.id})

@app.route('/api/student/notes/<int:nid>', methods=['DELETE'])
def delete_note(nid):
    user = get_current_user()
    if not user: return jsonify({"status": "unauthorized"}), 401
    n = StickyNote.query.filter_by(id=nid, user_id=user.id).first()
    if not n: return jsonify({"status": "error", "message": "Not found"}), 404
    
    db.session.delete(n)
    db.session.commit()
    return jsonify({"status": "success"})

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# Admin API
@app.route('/api/admin/data', methods=['GET'])
def admin_data():
    user = get_current_user()
    if not user or user.role != 'admin': return jsonify({"status": "unauthorized"}), 401
    
    students = User.query.filter_by(role='student').all()
    class_data = []
    for s in students:
        s_prog = Progress.query.filter_by(user_id=s.id).all()
        prog_dict = {}
        for p in s_prog:
            prog_dict[p.subject_id] = {
                "enabled": p.enabled,
                "topics": [t.lower() == 'true' for t in p.topics_state.split(',')] if p.topics_state else []
            }
        class_data.append({
            "username": s.username,
            "name": s.full_name,
            "enrollNo": s.enroll_no,
            "progress": prog_dict
        })
    return jsonify({"students": class_data})

if __name__ == '__main__':
    app.run(debug=False, port=5000)