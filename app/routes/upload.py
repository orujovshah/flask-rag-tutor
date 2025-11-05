"""
Upload routes for document management.
Handles file upload, validation, and processing initiation.
"""
from flask import Blueprint, request, jsonify, current_app
from werkzeug.utils import secure_filename
from pathlib import Path
import os
import threading

from app.models.database import db, User, Document
from app.services.rag_engine import RAGEngine

upload_bp = Blueprint('upload', __name__)

# Global RAG engine instance (initialized on first use)
_rag_engine = None


def get_rag_engine():
    """Get or create RAG engine instance"""
    global _rag_engine
    if _rag_engine is None:
        _rag_engine = RAGEngine(
            vector_db_path=current_app.config['VECTOR_DB_PATH'],
            embedding_model=current_app.config['EMBEDDING_MODEL'],
            chunk_size=current_app.config['CHUNK_SIZE'],
            chunk_overlap=current_app.config['CHUNK_OVERLAP'],
            ollama_base_url=current_app.config['OLLAMA_BASE_URL'],
            llm_model=current_app.config['LLM_MODEL']
        )
    return _rag_engine


def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']


@upload_bp.route('/upload', methods=['POST'])
def upload_document():
    """
    Upload a document for processing.

    Expected form data:
        - file: The document file
        - username: User identifier

    Returns:
        JSON response with document ID and status
    """
    # Check if file is present
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    username = request.form.get('username', 'default_user')

    # Check if filename is empty
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    # Validate file type
    if not allowed_file(file.filename):
        return jsonify({
            'error': f'File type not allowed. Allowed types: {current_app.config["ALLOWED_EXTENSIONS"]}'
        }), 400

    try:
        # Get or create user
        user = User.query.filter_by(username=username).first()
        if not user:
            user = User(username=username)
            db.session.add(user)
            db.session.commit()

        # Secure the filename
        original_filename = file.filename
        filename = secure_filename(file.filename)

        # Create unique filename with timestamp
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        file_ext = filename.rsplit('.', 1)[1].lower()
        unique_filename = f"{user.id}_{timestamp}_{filename}"

        # Save file
        upload_folder = Path(current_app.config['UPLOAD_FOLDER'])
        file_path = upload_folder / unique_filename
        file.save(str(file_path))

        # Get file size
        file_size = os.path.getsize(file_path)

        # Create document record
        collection_id = f"doc_{user.id}_{timestamp}"
        document = Document(
            user_id=user.id,
            filename=unique_filename,
            original_filename=original_filename,
            file_type=file_ext,
            file_size=file_size,
            vector_collection_id=collection_id,
            processing_status='pending'
        )
        db.session.add(document)
        db.session.commit()

        # Process document asynchronously
        def process_document_async(app, doc_id, filepath, filetype, coll_id):
            """Process document in background"""
            try:
                with app.app_context():
                    rag = get_rag_engine()
                    result = rag.process_document(
                        str(filepath),
                        filetype,
                        coll_id
                    )

                    # Update document status
                    doc = Document.query.get(doc_id)
                    if doc:
                        doc.processing_status = 'completed'
                        doc.total_chunks = result['total_chunks']
                        db.session.commit()

            except Exception as e:
                print(f"Error processing document: {e}")
                with app.app_context():
                    doc = Document.query.get(doc_id)
                    if doc:
                        doc.processing_status = 'failed'
                        db.session.commit()

        # Start background processing
        thread = threading.Thread(
            target=process_document_async,
            args=(current_app._get_current_object(), document.id, file_path, file_ext, collection_id)
        )
        thread.daemon = True
        thread.start()

        return jsonify({
            'message': 'File uploaded successfully and processing started',
            'document': {
                'id': document.id,
                'filename': original_filename,
                'file_type': file_ext,
                'file_size': file_size,
                'processing_status': 'processing',
                'vector_collection_id': collection_id
            }
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@upload_bp.route('/documents', methods=['GET'])
def list_documents():
    """
    List all documents for a user.

    Query params:
        - username: User identifier (optional, defaults to 'default_user')

    Returns:
        JSON array of documents
    """
    username = request.args.get('username', 'default_user')

    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'documents': []})

    documents = Document.query.filter_by(user_id=user.id).all()

    return jsonify({
        'documents': [doc.to_dict() for doc in documents]
    })


@upload_bp.route('/documents/<int:document_id>', methods=['GET'])
def get_document(document_id):
    """Get details of a specific document"""
    document = Document.query.get_or_404(document_id)
    return jsonify(document.to_dict())


@upload_bp.route('/documents/<int:document_id>', methods=['DELETE'])
def delete_document(document_id):
    """Delete a document and all associated data"""
    document = Document.query.get_or_404(document_id)

    try:
        # Delete physical file
        file_path = Path(current_app.config['UPLOAD_FOLDER']) / document.filename
        if file_path.exists():
            file_path.unlink()

        # Delete from database (cascade will handle related records)
        db.session.delete(document)
        db.session.commit()

        return jsonify({'message': 'Document deleted successfully'})

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
