"""
Flask application factory for Tutorial Generator.
Creates and configures the Flask app with all necessary extensions.
"""
from flask import Flask
from flask_cors import CORS
from pathlib import Path


def create_app(config_name='development'):
    """
    Application factory pattern.

    Args:
        config_name: Configuration to use ('development', 'production', 'testing')

    Returns:
        Configured Flask application instance
    """
    app = Flask(__name__)

    # Load configuration
    from config import config
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)

    # Enable CORS for frontend-backend communication
    CORS(app)

    # Initialize database
    from app.models.database import db, init_db
    db.init_app(app)

    # Create database tables
    with app.app_context():
        init_db()

    # Register blueprints (routes)
    from app.routes.upload import upload_bp
    from app.routes.chat import chat_bp
    from app.routes.quiz import quiz_bp
    from app.routes.progress import progress_bp

    app.register_blueprint(upload_bp, url_prefix='/api/upload')
    app.register_blueprint(chat_bp, url_prefix='/api/chat')
    app.register_blueprint(quiz_bp, url_prefix='/api/quiz')
    app.register_blueprint(progress_bp, url_prefix='/api/progress')

    # Root route
    @app.route('/')
    def index():
        return {
            'message': 'Tutorial Generator API',
            'version': '1.0.0',
            'endpoints': {
                'upload': '/api/upload',
                'chat': '/api/chat',
                'quiz': '/api/quiz',
                'progress': '/api/progress'
            }
        }

    @app.route('/health')
    def health():
        return {'status': 'healthy', 'database': 'connected'}

    return app
