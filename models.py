from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False) # In production this should be hashed
    role = db.Column(db.String(20), nullable=False, default='student')
    full_name = db.Column(db.String(100), nullable=False)
    enroll_no = db.Column(db.String(50), nullable=False)

    progresses = db.relationship('Progress', backref='user', lazy=True)
    assignments = db.relationship('Assignment', backref='user', lazy=True)
    resources = db.relationship('Resource', backref='user', lazy=True)
    sticky_notes = db.relationship('StickyNote', backref='user', lazy=True)

class Progress(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    subject_id = db.Column(db.String(50), nullable=False)
    enabled = db.Column(db.Boolean, default=False)
    # Store topics as a comma-separated string of boolean values ("true,false,true")
    topics_state = db.Column(db.Text, nullable=False, default="")

class Assignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    subject_id = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    due_date = db.Column(db.String(50), nullable=False)
    file_name = db.Column(db.String(300), nullable=True) # original file name
    file_path = db.Column(db.String(500), nullable=True) # local server path
    done = db.Column(db.Boolean, default=False)

class Resource(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    type = db.Column(db.String(50), nullable=False) # 'qp' or 'notes'
    subject_id = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    file_name = db.Column(db.String(300), nullable=True)
    file_path = db.Column(db.String(500), nullable=True)
    added_on = db.Column(db.String(50), nullable=False)

class StickyNote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    text = db.Column(db.Text, nullable=False)
    date = db.Column(db.String(50), nullable=False)
