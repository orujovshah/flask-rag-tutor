# Flask RAG Tutor

A Flask-based web application that uses RAG (Retrieval Augmented Generation) to create interactive learning experiences from uploaded documents. Built with **100% free tools** - no paid APIs required!

> AI-powered learning platform that transforms documents into intelligent Q&A systems with automatic quiz generation, progress tracking, and adaptive learning paths.

## 🌟 Features

- **📄 Document Upload & Processing**: Upload PDF, TXT, MD, and DOCX files (up to 50MB)
- **💬 RAG-Powered Chat**: Ask questions about your documents with AI-powered responses
- **📝 Automatic Quiz Generation**: Generate quizzes from document content with multiple difficulty levels
- **📊 Dashboard**: Comprehensive analytics with progress tracking and performance insights
- **🎯 Adaptive Learning**: Progressive difficulty assessment and personalized recommendations
- **⚡ Real-time Processing**: Background document processing with live progress updates
- **🎨 Modern UI**: Clean, responsive web interface with dark/light mode support

## 🛠️ Tech Stack

### Core Framework
- **Flask** - Web framework
- **SQLAlchemy 2.0+** - Modern database ORM
- **SQLite** - Database (upgradeable to PostgreSQL)

### RAG & AI (100% Free!)
- **ChromaDB** - Vector database (persistent, local)
- **Sentence Transformers** - Free embeddings (`all-MiniLM-L6-v2`)
- **Ollama + Llama3** - Free local LLM

### Document Processing
- **PyMuPDF** - Fast PDF processing (5-10x faster)
- **pypdf** - Fallback PDF processor
- **python-docx** - Word document support

### Frontend
- **Vanilla JavaScript** - No heavy frameworks
- **CSS3** - Modern, responsive design
- **HTML5** - Semantic templates

## 📋 Prerequisites

- **Python 3.13** (or 3.8+)
- **Ollama** (for LLM): [Install from ollama.ai](https://ollama.ai)

## 🚀 Quick Start

### 1. Clone Repository

```bash
git clone https://gitlab.com/orujovshahmurad/flask-rag-tutor.git
cd flask-rag-tutor
```

### 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Ollama & Pull Model

```bash
# Install Ollama from: https://ollama.ai
# Then pull the Llama3 model:
ollama pull llama3

# Start Ollama service:
ollama serve
```

### 5. Configure Environment (Optional)

```bash
cp .env.example .env
# Edit .env if needed (defaults work fine)
```

### 6. Run the Application

```bash
python run.py
```

Visit: `http://localhost:5000`

## 🧪 Testing

Run the comprehensive test suite:

```bash
# Run all tests
pytest test_complete_application.py -v

# Run with coverage
pytest test_complete_application.py --cov=app --cov-report=html
```

The test suite includes:
- User model tests
- Document upload and processing
- Quiz generation and submission
- Progress tracking
- API endpoint validation

## 📁 Project Structure

```
flask-rag-tutor/
├── app/
│   ├── __init__.py              # Flask app factory
│   ├── routes/                  # API endpoints & frontend routes
│   │   ├── frontend.py          # HTML template routes
│   │   ├── upload.py            # Document upload & management
│   │   ├── chat.py              # RAG-powered chat
│   │   ├── quiz.py              # Quiz generation & submission
│   │   ├── progress.py          # Progress tracking & analytics
│   │   └── learning_path.py     # Adaptive learning paths
│   ├── services/                # Business logic
│   │   ├── document_processor.py  # Document parsing & chunking
│   │   ├── embedding_service.py   # Embedding generation
│   │   ├── vector_store.py        # ChromaDB interface
│   │   ├── rag_engine.py          # RAG pipeline
│   │   ├── quiz_generator.py      # Quiz generation
│   │   └── learning_path.py       # Learning path manager
│   ├── models/
│   │   └── database.py          # SQLAlchemy models
│   ├── static/                  # Frontend assets
│   │   ├── css/style.css        # Styles
│   │   └── js/                  # JavaScript modules
│   │       ├── main.js          # Utilities & helpers
│   │       ├── upload.js        # Upload page
│   │       ├── documents.js     # Documents page
│   │       ├── chat.js          # Chat interface
│   │       ├── quiz.js          # Quiz interface
│   │       ├── dashboard.js     # Dashboard
│   │       └── progress.js      # Progress tracking
│   └── templates/               # HTML templates
│       ├── base.html            # Base template
│       ├── index.html           # Home page
│       ├── upload.html          # Upload page
│       ├── documents.html       # Documents list
│       ├── chat.html            # Chat interface
│       ├── quiz.html            # Quiz interface
│       ├── dashboard.html       # Analytics dashboard
│       └── progress.html        # Progress tracking
├── uploads/                     # Uploaded documents (gitignored)
├── vector_db/                   # ChromaDB storage (gitignored)
├── config.py                    # Configuration
├── run.py                       # Application entry point
├── requirements.txt             # Dependencies
├── test_complete_application.py # Test suite
└── README.md
```

## 🔌 API Endpoints

### Upload
- `POST /api/upload/` - Upload document
- `GET /api/upload/documents` - List documents for user
- `GET /api/upload/documents/<id>` - Get document with progress
- `DELETE /api/upload/documents/<id>` - Delete document
- `POST /api/upload/documents/<id>/cancel` - Cancel processing
- `POST /api/upload/documents/clear-all` - Clear all documents

### Chat
- `POST /api/chat/ask` - Ask question about document (supports streaming)
- `GET /api/chat/history` - Get chat history
- `POST /api/chat/stream` - Stream chat response

### Quiz
- `POST /api/quiz/generate` - Generate quiz from section
- `POST /api/quiz/generate-from-document` - Generate quiz from entire document
- `GET /api/quiz/<id>` - Get quiz (answers hidden)
- `POST /api/quiz/submit` - Submit quiz answers and get score
- `GET /api/quiz/section/<id>` - Get all quizzes for section

### Progress
- `POST /api/progress/update` - Update user progress
- `GET /api/progress/user/<username>` - Get user progress with quiz attempts
- `GET /api/progress/document/<id>` - Get document-specific progress
- `GET /api/progress/stats/<username>` - Get comprehensive user statistics
- `GET /api/progress/leaderboard` - Get user leaderboard

### Learning Path
- `GET /api/learning-path/<username>/document/<id>` - Get adaptive learning path
- `GET /api/learning-path/<username>/overview` - Get learning overview

## 📊 Database Schema

### Users
```python
id: Integer (Primary Key)
username: String(80) - Unique
created_at: DateTime (UTC)
```

### Documents
```python
id: Integer (Primary Key)
user_id: Integer (Foreign Key)
filename: String(255)
original_filename: String(255)
file_type: String(10) - pdf, txt, md, docx
file_size: Integer (bytes)
upload_date: DateTime (UTC)
vector_collection_id: String(100) - Unique
total_chunks: Integer
processing_status: String(20) - pending, processing, completed, failed
```

### DocumentSections
```python
id: Integer (Primary Key)
document_id: Integer (Foreign Key)
section_name: String(255)
section_order: Integer
difficulty_level: String(20)
chunk_ids: JSON - Array of chunk IDs
estimated_time_minutes: Integer
```

### Quizzes
```python
id: Integer (Primary Key)
document_id: Integer (Foreign Key)
section_id: Integer (Foreign Key, nullable)
questions: JSON - Array of question objects
difficulty_level: String(20)
created_at: DateTime (UTC)
```

### QuizAttempts
```python
id: Integer (Primary Key)
user_id: Integer (Foreign Key)
quiz_id: Integer (Foreign Key)
answers: JSON - User's answers
score: Float - Score percentage (0.0-1.0)
time_taken_seconds: Integer
attempt_date: DateTime (UTC)
```

### UserProgress
```python
id: Integer (Primary Key)
user_id: Integer (Foreign Key)
document_id: Integer (Foreign Key)
section_id: Integer (Foreign Key, nullable)
completed: Boolean
last_accessed: DateTime (UTC)
time_spent_seconds: Integer
current_chunk_index: Integer
```

## ⚙️ Configuration

Key settings in `config.py` (override via `.env`):

```python
# Flask
SECRET_KEY = 'dev-secret-key-change-in-production'
DEBUG = True

# File Upload
MAX_FILE_SIZE_MB = 50  # Maximum upload size
ALLOWED_EXTENSIONS = {'pdf', 'txt', 'md', 'docx'}

# RAG Settings
CHUNK_SIZE = 1500  # Optimized for speed
CHUNK_OVERLAP = 200
RETRIEVAL_TOP_K = 15  # Retrieve top 15 chunks
MAX_CONTEXT_TOKENS = 4000

# LLM (Ollama)
LLM_MODEL = 'llama3'
OLLAMA_BASE_URL = 'http://localhost:11434'
LLM_TEMPERATURE = 0.7
LLM_MAX_TOKENS = 512

# Embeddings
EMBEDDING_MODEL = 'all-MiniLM-L6-v2'

# Quiz Settings
QUIZ_QUESTIONS_PER_SECTION = 5
QUIZ_PASS_THRESHOLD = 0.7  # 70%
QUIZ_MASTERY_THRESHOLD = 0.85  # 85%

# Learning Path
DIFFICULTY_LEVELS = ['beginner', 'intermediate', 'advanced']
```

## 🎨 Features Deep Dive

### Document Processing
- **Multi-format support**: PDF (with PyMuPDF for speed), TXT, MD, DOCX
- **Intelligent chunking**: Optimized 1500-character chunks with 200-char overlap
- **Background processing**: Non-blocking document processing with progress tracking
- **Batch embedding**: Efficient embedding generation with GPU/MPS support

### RAG Engine
- **Semantic search**: Vector similarity search with ChromaDB
- **Context optimization**: Top-K retrieval with relevance scoring
- **Streaming responses**: Real-time LLM response streaming
- **Prompt engineering**: Optimized prompts for educational content

### Quiz Generation
- **Multiple question types**: Multiple choice and true/false questions
- **Difficulty levels**: Beginner, intermediate, and advanced
- **Automatic grading**: Instant scoring with detailed explanations
- **Performance tracking**: Track attempts, scores, and improvement over time

### Progress Tracking
- **Time tracking**: Accurate learning time measurement
- **Section completion**: Track progress through document sections
- **Analytics**: Detailed statistics and performance metrics
- **Leaderboards**: Compare progress with other users

### Adaptive Learning
- **Difficulty assessment**: Analyze quiz performance to recommend appropriate difficulty
- **Progressive paths**: Sequential learning recommendations
- **Mastery tracking**: Monitor mastery levels for each section
- **Personalized recommendations**: Suggest next sections based on performance

## 🔧 Troubleshooting

### Ollama Connection Error
```bash
# Ensure Ollama is running:
ollama serve

# Verify model is available:
ollama list

# Pull llama3 if not installed:
ollama pull llama3
```

### Import Errors
```bash
# Reinstall dependencies:
pip install -r requirements.txt --force-reinstall

# Ensure Python 3.13 compatibility:
python --version
```

### Database Errors
```bash
# Delete and recreate database:
rm tutorial_generator.db

# Run the app (it will auto-create):
python run.py
```

### ChromaDB Issues
```bash
# Clear vector database:
rm -rf vector_db/

# Upload documents again to rebuild
```

### Test Failures
```bash
# Clean up test artifacts:
rm -rf test_uploads/ test_vector_db/

# Run tests:
pytest test_complete_application.py -v
```

## 📝 Usage Examples

### 1. Upload a Document
1. Navigate to the Upload page
2. Enter your username
3. Select a document (PDF, TXT, MD, or DOCX)
4. Click "Upload Document"
5. Wait for processing to complete (watch the progress indicator)

### 2. Ask Questions
1. Go to the Documents page
2. Click "Chat" on a completed document
3. Type your question in the chat interface
4. Get AI-powered answers based on the document content

### 3. Take a Quiz
1. Go to the Documents page
2. Click "Generate Quiz" on a document
3. Answer the generated questions
4. Submit to see your score and explanations

### 4. Track Progress
1. Visit the Dashboard
2. View your learning statistics
3. See quiz performance over time
4. Track time spent on each document

## 🚀 Performance Optimizations

- **PyMuPDF**: 5-10x faster PDF processing compared to pypdf
- **Batch Embeddings**: Process multiple chunks simultaneously
- **Model Caching**: Reuse loaded embedding models
- **GPU Support**: Automatic GPU/MPS detection for embeddings
- **Streaming**: Real-time response streaming for better UX
- **Background Processing**: Non-blocking document processing
- **Connection Pooling**: Efficient database connections

## 🔒 Security Considerations

- **File Validation**: Strict file type checking
- **Size Limits**: 50MB upload limit (configurable)
- **Secure Filenames**: werkzeug secure_filename sanitization
- **SQL Injection Protection**: SQLAlchemy parameterized queries
- **XSS Prevention**: Jinja2 auto-escaping
- **CORS**: Configured for local development

## 📈 Future Enhancements

- [ ] User authentication and authorization
- [ ] Multi-user document sharing
- [ ] Advanced quiz types (fill-in-blank, essay)
- [ ] Document annotations and highlights
- [ ] Export progress reports (PDF/CSV)
- [ ] Mobile-responsive improvements
- [ ] Real-time collaboration features
- [ ] Integration with external LMS platforms

## 🤝 Contributing

This is a portfolio project, but suggestions and contributions are welcome!

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Write/update tests
5. Submit a pull request

## 📄 License

MIT License - Free to use for portfolio and learning purposes.

## 🙏 Acknowledgments

- **Ollama** - Free local LLM hosting
- **ChromaDB** - Vector database
- **Sentence Transformers** - Free embeddings
- **Flask** - Web framework
- **PyMuPDF** - Fast PDF processing
- **SQLAlchemy** - Database ORM

---

**Built with ❤️ using 100% free and open-source tools**

**No OpenAI API • No Paid Services • 100% Local & Private**
