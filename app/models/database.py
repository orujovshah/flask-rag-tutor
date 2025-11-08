"""
Database models for Tutorial Generator.
Defines tables for users, documents, progress tracking, and quizzes.
"""
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import JSON

db = SQLAlchemy()


def utc_now():
    """Return current UTC time (timezone-aware)"""
    return datetime.now(timezone.utc)


class User(db.Model):
    """User model for authentication and progress tracking"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now)

    # Relationships
    documents = db.relationship('Document', backref='user', lazy=True, cascade='all, delete-orphan')
    progress = db.relationship('UserProgress', backref='user', lazy=True, cascade='all, delete-orphan')
    quiz_attempts = db.relationship('QuizAttempt', backref='user', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<User {self.username}>'

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'created_at': self.created_at.replace(tzinfo=timezone.utc).isoformat() if self.created_at else None,
            'document_count': len(self.documents)
        }


class Document(db.Model):
    """Document model for uploaded educational content"""
    __tablename__ = 'documents'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_type = db.Column(db.String(10), nullable=False)  # pdf, txt, md, docx
    file_size = db.Column(db.Integer)  # bytes
    upload_date = db.Column(db.DateTime, default=utc_now)
    vector_collection_id = db.Column(db.String(100), unique=True)  # ChromaDB collection name
    total_chunks = db.Column(db.Integer, default=0)
    processing_status = db.Column(db.String(20), default='pending')  # pending, processing, completed, failed

    # Relationships
    sections = db.relationship('DocumentSection', backref='document', lazy=True, cascade='all, delete-orphan')
    progress_records = db.relationship('UserProgress', backref='document', lazy=True, cascade='all, delete-orphan')
    quizzes = db.relationship('Quiz', backref='document', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Document {self.filename}>'

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'filename': self.filename,
            'original_filename': self.original_filename,
            'file_type': self.file_type,
            'file_size': self.file_size,
            'upload_date': self.upload_date.replace(tzinfo=timezone.utc).isoformat() if self.upload_date else None,
            'vector_collection_id': self.vector_collection_id,
            'total_chunks': self.total_chunks,
            'processing_status': self.processing_status,
            'section_count': len(self.sections)
        }


class DocumentSection(db.Model):
    """Sections within a document for learning path organization"""
    __tablename__ = 'document_sections'

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'), nullable=False)
    section_name = db.Column(db.String(255), nullable=False)
    section_order = db.Column(db.Integer, nullable=False)  # Order in learning path
    difficulty_level = db.Column(db.String(20))  # beginner, intermediate, advanced
    chunk_ids = db.Column(JSON)  # List of chunk IDs belonging to this section
    estimated_time_minutes = db.Column(db.Integer)  # Estimated reading time

    # Relationships
    quizzes = db.relationship('Quiz', backref='section', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Section {self.section_name}>'

    def to_dict(self):
        return {
            'id': self.id,
            'document_id': self.document_id,
            'section_name': self.section_name,
            'section_order': self.section_order,
            'difficulty_level': self.difficulty_level,
            'chunk_count': len(self.chunk_ids) if self.chunk_ids else 0,
            'estimated_time_minutes': self.estimated_time_minutes,
            'quiz_count': len(self.quizzes)
        }


class Quiz(db.Model):
    """Quiz model for generated questions"""
    __tablename__ = 'quizzes'

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'), nullable=True)
    section_id = db.Column(db.Integer, db.ForeignKey('document_sections.id'), nullable=True)
    questions = db.Column(JSON, nullable=False)  # Array of question objects
    difficulty_level = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=utc_now)

    # Relationships
    attempts = db.relationship('QuizAttempt', backref='quiz', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Quiz {self.id} for Document {self.document_id} Section {self.section_id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'document_id': self.document_id,
            'section_id': self.section_id,
            'questions': self.questions,
            'difficulty_level': self.difficulty_level,
            'created_at': self.created_at.replace(tzinfo=timezone.utc).isoformat() if self.created_at else None,
            'attempt_count': len(self.attempts)
        }


class QuizAttempt(db.Model):
    """Quiz attempt records for tracking user performance"""
    __tablename__ = 'quiz_attempts'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quizzes.id'), nullable=False)
    answers = db.Column(JSON, nullable=False)  # User's answers
    score = db.Column(db.Float, nullable=False)  # Percentage score (0-1)
    time_taken_seconds = db.Column(db.Integer)
    attempt_date = db.Column(db.DateTime, default=utc_now)

    def __repr__(self):
        return f'<QuizAttempt {self.id}: {self.score*100:.1f}%>'

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'quiz_id': self.quiz_id,
            'answers': self.answers,
            'score': self.score,
            'score_percentage': f"{self.score * 100:.1f}%",
            'time_taken_seconds': self.time_taken_seconds,
            'attempt_date': self.attempt_date.replace(tzinfo=timezone.utc).isoformat() if self.attempt_date else None
        }


class UserProgress(db.Model):
    """User progress tracking for each document section"""
    __tablename__ = 'user_progress'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'), nullable=False)
    section_id = db.Column(db.Integer, db.ForeignKey('document_sections.id'), nullable=True)
    completed = db.Column(db.Boolean, default=False)
    last_accessed = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    time_spent_seconds = db.Column(db.Integer, default=0)
    current_chunk_index = db.Column(db.Integer, default=0)  # For resuming reading

    def __repr__(self):
        status = "✓" if self.completed else "○"
        return f'<Progress {status} User:{self.user_id} Doc:{self.document_id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'document_id': self.document_id,
            'section_id': self.section_id,
            'completed': self.completed,
            'last_accessed': self.last_accessed.replace(tzinfo=timezone.utc).isoformat() if self.last_accessed else None,
            'time_spent_seconds': self.time_spent_seconds,
            'current_chunk_index': self.current_chunk_index
        }


def init_db():
    """Initialize database tables"""
    db.create_all()
