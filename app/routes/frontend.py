"""
Frontend routes for serving HTML pages.
Provides web interface for interacting with the RAG tutor.
"""
from flask import Blueprint, render_template

frontend_bp = Blueprint('frontend', __name__)


@frontend_bp.route('/')
def index():
    """Homepage"""
    return render_template('index.html')


@frontend_bp.route('/upload')
def upload_page():
    """Document upload page"""
    return render_template('upload.html')


@frontend_bp.route('/documents')
def documents_page():
    """Documents list page"""
    return render_template('documents.html')


@frontend_bp.route('/chat')
def chat_page():
    """Chat interface page"""
    return render_template('chat.html')


@frontend_bp.route('/dashboard')
def dashboard_page():
    """Dashboard overview page showing all documents"""
    return render_template('dashboard.html')


@frontend_bp.route('/progress')
def progress_page():
    """Progress tracking page for individual documents"""
    return render_template('progress.html')


@frontend_bp.route('/quiz/<int:quiz_id>')
def quiz_page(quiz_id):
    """Quiz taking page"""
    return render_template('quiz.html', quiz_id=quiz_id)
