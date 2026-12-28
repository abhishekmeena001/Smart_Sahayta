from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(50), nullable=False, default='owner')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'role': self.role,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class FAQ(db.Model):
    __tablename__ = 'faqs'

    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(100), nullable=False, default='General')
    keywords = db.Column(db.Text, nullable=True, default='')  # Comma-separated list of keywords
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'question': self.question,
            'answer': self.answer,
            'category': self.category,
            'keywords': [k.strip() for k in (self.keywords or '').split(',') if k.strip()],
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class ChatLog(db.Model):
    __tablename__ = 'chat_logs'

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(100), nullable=False, index=True)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    confidence_score = db.Column(db.Float, nullable=False, default=0.0)
    response_mode = db.Column(db.String(50), nullable=False)  # ai_grounded | retrieval_fallback | escalated
    latency_ms = db.Column(db.Float, nullable=False, default=0.0)
    helpful_feedback = db.Column(db.Boolean, nullable=True, default=None)  # True, False, or None
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {
            'id': self.id,
            'session_id': self.session_id,
            'question': self.question,
            'answer': self.answer,
            'confidence_score': round(self.confidence_score, 4),
            'response_mode': self.response_mode,
            'latency_ms': round(self.latency_ms, 2),
            'helpful_feedback': self.helpful_feedback,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class UnansweredLog(db.Model):
    __tablename__ = 'unanswered_logs'

    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.Text, nullable=False)
    session_id = db.Column(db.String(100), nullable=True)
    confidence_score = db.Column(db.Float, nullable=False, default=0.0)
    category_hint = db.Column(db.String(100), nullable=False, default='General')
    status = db.Column(db.String(50), nullable=False, default='pending')  # pending | resolved
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'question': self.question,
            'session_id': self.session_id,
            'confidence_score': round(self.confidence_score, 4),
            'category_hint': self.category_hint,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
