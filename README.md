# flask-rag-tutor

A Flask-based web application that uses RAG (Retrieval Augmented Generation) to create interactive learning experiences from uploaded documents. Built with **100% free tools** - no paid APIs required!

> AI-powered tutorial generator that transforms documents into intelligent Q&A systems with automatic quiz generation and progress tracking.

## 🌟 Features

- **Document Upload & Processing**: Upload PDF, TXT, MD, and DOCX files
- **RAG-Powered Chat**: Ask questions about your documents with AI-powered responses
- **Automatic Quiz Generation**: Generate quizzes from document content
- **Adaptive Learning Paths**: Progressive difficulty levels (beginner → intermediate → advanced)
- **Progress Tracking**: Monitor learning progress and quiz performance
- **User Analytics**: Leaderboards and comprehensive statistics

## 🛠️ Tech Stack

### Core Framework
- **Flask** - Web framework
- **SQLAlchemy** - Database ORM
- **SQLite** - Database (upgradeable to PostgreSQL)

### RAG & AI (100% Free!)
- **LangChain** - RAG pipeline orchestration
- **ChromaDB** - Vector database (persistent, local)
- **Sentence Transformers** - Free embeddings (`all-MiniLM-L6-v2`)
- **Ollama** - Free local LLM (Llama 2, Mistral, etc.)

### Document Processing
- **PyPDF2** / **pdfplumber** - PDF parsing
- **python-docx** - Word document support
- **markdown** - Markdown support

## 📋 Prerequisites

- Python 3.8+
- Ollama (for LLM): [Install from ollama.ai](https://ollama.ai)

## 🚀 Quick Start

### 1. Clone Repository

```bash
cd web-rag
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
# Then pull a model:
ollama pull llama2
# OR
ollama pull mistral
```

### 5. Configure Environment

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

Each module has test code at the bottom. Run individual tests:

```bash
# Test configuration
python config.py

# Test database models
python app/models/database.py

# Test upload routes
python app/routes/upload.py

# Test chat routes
python app/routes/chat.py

# Test quiz routes
python app/routes/quiz.py

# Test progress routes
python app/routes/progress.py

# Test Flask app
python app/__init__.py
```

Run all tests with pytest:

```bash
pytest tests/
```

## 📁 Project Structure

```
flask-rag-tutor/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── routes/              # API endpoints
│   │   ├── upload.py        # Document upload
│   │   ├── chat.py          # RAG chat
│   │   ├── quiz.py          # Quiz generation
│   │   └── progress.py      # Progress tracking
│   ├── services/            # Business logic (Phase 2)
│   │   ├── document_processor.py
│   │   ├── rag_engine.py
│   │   ├── quiz_generator.py
│   │   └── learning_path.py
│   ├── models/
│   │   └── database.py      # SQLAlchemy models
│   ├── static/              # Frontend assets
│   └── templates/           # HTML templates
├── uploads/                 # Uploaded documents
├── vector_db/              # ChromaDB storage
├── config.py               # Configuration
├── run.py                  # Application entry point
├── requirements.txt        # Dependencies
└── README.md
```

## 🔌 API Endpoints

### Upload
- `POST /api/upload/upload` - Upload document
- `GET /api/upload/documents` - List documents
- `GET /api/upload/documents/<id>` - Get document
- `DELETE /api/upload/documents/<id>` - Delete document

### Chat
- `POST /api/chat/ask` - Ask question about document
- `GET /api/chat/history` - Get chat history
- `POST /api/chat/explain` - Request concept explanation

### Quiz
- `POST /api/quiz/generate` - Generate quiz
- `GET /api/quiz/<id>` - Get quiz (answers hidden)
- `POST /api/quiz/submit` - Submit quiz answers
- `GET /api/quiz/section/<id>` - Get section quizzes

### Progress
- `POST /api/progress/update` - Update progress
- `GET /api/progress/user/<username>` - Get user progress
- `GET /api/progress/document/<id>` - Get document progress
- `GET /api/progress/stats/<username>` - Get user statistics
- `GET /api/progress/leaderboard` - Get leaderboard

## 📊 Database Schema

### Users
- Track user accounts and relationships

### Documents
- Store uploaded document metadata
- Link to vector collections

### DocumentSections
- Organize documents into learning sections
- Track difficulty levels

### Quizzes
- Store generated quiz questions
- JSON format for flexibility

### QuizAttempts
- Track user quiz performance
- Calculate scores and pass/fail

### UserProgress
- Monitor section completion
- Track time spent learning

## ⚙️ Configuration

Key settings in `config.py` (override via `.env`):

```python
# File Upload
MAX_FILE_SIZE_MB = 10
ALLOWED_EXTENSIONS = {'pdf', 'txt', 'md', 'docx'}

# RAG
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
RETRIEVAL_TOP_K = 5

# LLM (Ollama)
LLM_MODEL = 'llama2'
OLLAMA_BASE_URL = 'http://localhost:11434'
LLM_TEMPERATURE = 0.7

# Quiz
QUIZ_QUESTIONS_PER_SECTION = 5
QUIZ_PASS_THRESHOLD = 0.7  # 70%
```

## 🎯 Development Roadmap

### ✅ Phase 1: Setup & Infrastructure (COMPLETE)
- Project structure
- Database models
- API routes (stubs)
- Configuration system

### 🚧 Phase 2: Document Processing (NEXT)
- Text extraction
- Intelligent chunking
- Embedding generation
- Vector storage

### 🚧 Phase 3: RAG Engine
- Retrieval system
- LLM integration (Ollama)
- Context management
- Prompt engineering

### 🚧 Phase 4: Quiz Generation
- LLM-based question generation
- Multiple question types
- Automated grading
- Quality assurance

### 🚧 Phase 5: Learning Paths
- Difficulty assessment
- Progressive sequencing
- Adaptive learning

### 🚧 Phase 6: Frontend
- Document upload UI
- Chat interface
- Quiz interface
- Progress dashboard

## 🔧 Troubleshooting

### Ollama Connection Error
```bash
# Ensure Ollama is running:
ollama serve
```

### Import Errors
```bash
# Reinstall dependencies:
pip install -r requirements.txt --force-reinstall
```

### Database Errors
```bash
# Delete and recreate database:
rm tutorial_generator.db
python app/models/database.py
```

### ChromaDB Issues
```bash
# Clear vector database:
rm -rf vector_db/
```

## 📝 Usage Examples

### Upload Document (curl)
```bash
curl -X POST -F "file=@python_tutorial.pdf" \
     -F "username=john" \
     http://localhost:5000/api/upload/upload
```

### Ask Question (curl)
```bash
curl -X POST http://localhost:5000/api/chat/ask \
     -H "Content-Type: application/json" \
     -d '{"document_id": 1, "question": "What is a variable?"}'
```

### Generate Quiz (curl)
```bash
curl -X POST http://localhost:5000/api/quiz/generate \
     -H "Content-Type: application/json" \
     -d '{"section_id": 1, "difficulty_level": "beginner"}'
```

## 🤝 Contributing

This is a portfolio project, but suggestions are welcome!

## 📄 License

MIT License - Free to use for portfolio and learning purposes.

## 🙏 Acknowledgments

- **LangChain** - RAG framework
- **Ollama** - Free local LLM hosting
- **ChromaDB** - Vector database
- **Sentence Transformers** - Free embeddings
- **Flask** - Web framework

---

**Built with ❤️ using 100% free and open-source tools**
