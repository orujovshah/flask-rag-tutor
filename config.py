"""
Configuration management for Tutorial Generator application.
Loads settings from environment variables with sensible defaults.
"""
import os
from pathlib import Path

# Base directory of the project
BASE_DIR = Path(__file__).parent.absolute()


class Config:
    """Base configuration class with default settings"""

    # Flask settings
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    DEBUG = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'

    # File upload settings
    UPLOAD_FOLDER = BASE_DIR / 'uploads'
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_FILE_SIZE_MB', '10')) * 1024 * 1024  # 10MB default
    ALLOWED_EXTENSIONS = {'pdf', 'txt', 'md', 'docx'}

    # Database settings
    SQLALCHEMY_DATABASE_URI = os.getenv(
        'DATABASE_URL',
        f'sqlite:///{BASE_DIR / "tutorial_generator.db"}'
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Vector database settings
    VECTOR_DB_PATH = BASE_DIR / 'vector_db'
    EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'all-MiniLM-L6-v2')

    # RAG settings
    CHUNK_SIZE = int(os.getenv('CHUNK_SIZE', '1000'))
    CHUNK_OVERLAP = int(os.getenv('CHUNK_OVERLAP', '200'))
    RETRIEVAL_TOP_K = int(os.getenv('RETRIEVAL_TOP_K', '5'))
    MAX_CONTEXT_TOKENS = int(os.getenv('MAX_CONTEXT_TOKENS', '3000'))

    # LLM settings (Ollama - Free & Local)
    LLM_MODEL = os.getenv('LLM_MODEL', 'llama2')  # or 'mistral', 'llama3'
    OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
    LLM_TEMPERATURE = float(os.getenv('LLM_TEMPERATURE', '0.7'))
    LLM_MAX_TOKENS = int(os.getenv('LLM_MAX_TOKENS', '512'))

    # Quiz generation settings
    QUIZ_QUESTIONS_PER_SECTION = int(os.getenv('QUIZ_QUESTIONS_PER_SECTION', '5'))
    QUIZ_PASS_THRESHOLD = float(os.getenv('QUIZ_PASS_THRESHOLD', '0.7'))  # 70%

    # Learning path settings
    DIFFICULTY_LEVELS = ['beginner', 'intermediate', 'advanced']

    @staticmethod
    def init_app(app):
        """Initialize application with this configuration"""
        # Create necessary directories
        Config.UPLOAD_FOLDER.mkdir(exist_ok=True)
        Config.VECTOR_DB_PATH.mkdir(exist_ok=True)


class DevelopmentConfig(Config):
    """Development environment configuration"""
    DEBUG = True


class ProductionConfig(Config):
    """Production environment configuration"""
    DEBUG = False
    # In production, ensure SECRET_KEY is set via environment variable


class TestingConfig(Config):
    """Testing environment configuration"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'


# Configuration dictionary
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}
