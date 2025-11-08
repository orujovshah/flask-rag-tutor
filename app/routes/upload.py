"""
Upload routes for document management.
Handles file upload, validation, and processing initiation.
"""
from flask import Blueprint, request, jsonify, current_app, abort
from werkzeug.utils import secure_filename
from pathlib import Path
import os
import threading

from app.models.database import db, User, Document
from app.services.rag_engine import RAGEngine

upload_bp = Blueprint('upload', __name__)


def get_or_404(model, id):
    """Get a model instance by ID or abort with 404"""
    obj = db.session.get(model, id)
    if obj is None:
        abort(404)
    return obj

# Global RAG engine instance (initialized on first use)
_rag_engine = None

# Track processing threads, cancellation flags, and progress
_processing_threads = {}
_cancellation_flags = {}
_processing_progress = {}  # {doc_id: {'stage': str, 'progress': int, 'message': str}}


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


@upload_bp.route('/', methods=['POST'])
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

        # Create unique filename with timestamp (including microseconds for uniqueness)
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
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
            global _processing_threads, _cancellation_flags, _processing_progress

            try:
                # Initialize cancellation flag and progress
                _cancellation_flags[doc_id] = False
                _processing_progress[doc_id] = {
                    'stage': 'initializing',
                    'progress': 0,
                    'message': 'Starting processing...'
                }

                # Check for cancellation early
                if _cancellation_flags.get(doc_id, False):
                    print(f"⊘ Document {doc_id} processing cancelled before start")
                    return

                # Update status to processing
                _processing_progress[doc_id] = {
                    'stage': 'starting',
                    'progress': 5,
                    'message': 'Preparing document...'
                }
                try:
                    with app.app_context():
                        doc = db.session.get(Document, doc_id)
                        if not doc:
                            print(f"⊘ Document {doc_id} was deleted before processing started")
                            return
                        doc.processing_status = 'processing'
                        db.session.commit()
                        print(f"✓ Document {doc_id} status updated to 'processing'")
                except Exception as e:
                    print(f"⊘ Document {doc_id} update failed (likely deleted): {e}")
                    return

                # Check for cancellation again
                if _cancellation_flags.get(doc_id, False):
                    print(f"⊘ Document {doc_id} processing cancelled (already deleted)")
                    return

                # Process the document
                with app.app_context():
                    rag = get_rag_engine()

                    # Check cancellation periodically during processing
                    if _cancellation_flags.get(doc_id, False):
                        print(f"⊘ Document {doc_id} processing cancelled during execution")
                        return

                    # Update progress: Starting
                    _processing_progress[doc_id] = {
                        'stage': 'processing',
                        'progress': 20,
                        'message': 'Processing document...'
                    }

                    result = rag.process_document(
                        str(filepath),
                        filetype,
                        coll_id
                    )

                    # Check cancellation after processing
                    if _cancellation_flags.get(doc_id, False):
                        return

                    # Update progress: Nearly complete
                    _processing_progress[doc_id] = {
                        'stage': 'finalizing',
                        'progress': 90,
                        'message': 'Finalizing...'
                    }

                    # Final cancellation check
                    if _cancellation_flags.get(doc_id, False):
                        print(f"⊘ Document {doc_id} cancelled after completion")
                        return

                    # Update document status to completed
                    _processing_progress[doc_id] = {
                        'stage': 'completing',
                        'progress': 95,
                        'message': 'Finalizing...'
                    }

                    try:
                        doc = db.session.get(Document, doc_id)
                        if doc:
                            doc.processing_status = 'completed'
                            doc.total_chunks = result['total_chunks']
                            db.session.commit()

                            # Set to 100% complete
                            _processing_progress[doc_id] = {
                                'stage': 'completed',
                                'progress': 100,
                                'message': 'Processing complete!'
                            }

                            print(f"✓ Document {doc_id} processing completed: {result['total_chunks']} chunks")
                        else:
                            print(f"⊘ Document {doc_id} was deleted after processing")
                    except Exception as e:
                        print(f"⊘ Could not update document {doc_id} status (likely deleted): {e}")

            except Exception as e:
                # Check if this was due to cancellation (document deleted)
                if _cancellation_flags.get(doc_id, False):
                    print(f"⊘ Document {doc_id} processing stopped (document was deleted)")
                else:
                    print(f"✗ Error processing document {doc_id}: {e}")
                    import traceback
                    traceback.print_exc()

                    # Try to mark as failed (document might have been deleted)
                    try:
                        with app.app_context():
                            doc = db.session.get(Document, doc_id)
                            if doc:
                                doc.processing_status = 'failed'
                                db.session.commit()
                    except:
                        pass  # Document was deleted, ignore
            finally:
                # Cleanup
                _processing_threads.pop(doc_id, None)
                _cancellation_flags.pop(doc_id, None)
                # Keep progress for a bit so frontend can see completion
                # Will be cleaned up on next check or server restart

        # Start background processing
        thread = threading.Thread(
            target=process_document_async,
            args=(current_app._get_current_object(), document.id, file_path, file_ext, collection_id)
        )
        thread.daemon = True
        thread.start()
        _processing_threads[document.id] = thread
        print(f"✓ Background processing thread started for document {document.id}")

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
    """Get details of a specific document with processing progress"""
    global _processing_progress

    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

    # Get document data
    doc_data = document.to_dict()

    # Add processing progress if available
    if document_id in _processing_progress:
        doc_data['progress'] = _processing_progress[document_id]
    elif document.processing_status == 'completed':
        doc_data['progress'] = {
            'stage': 'completed',
            'progress': 100,
            'message': 'Processing complete!'
        }
    elif document.processing_status == 'failed':
        doc_data['progress'] = {
            'stage': 'failed',
            'progress': 0,
            'message': 'Processing failed'
        }

    return jsonify(doc_data)


@upload_bp.route('/documents/clear-all', methods=['POST'])
def clear_all_documents():
    """
    Clear all documents for a user.

    Expected JSON:
        {
            "username": str
        }

    Returns:
        JSON with deletion result
    """
    data = request.get_json()

    if not data or 'username' not in data:
        return jsonify({'error': 'username is required'}), 400

    username = data['username']

    try:
        # Get user
        user = User.query.filter_by(username=username).first()
        if not user:
            return jsonify({'message': 'No user found'}), 200

        # Get all documents for this user
        documents = Document.query.filter_by(user_id=user.id).all()
        count = len(documents)

        if count == 0:
            return jsonify({'message': 'No documents to delete'}), 200

        # Get RAG engine for vector store deletion
        rag = get_rag_engine()

        # Delete all documents (cascade will handle related records)
        for doc in documents:
            # Delete the file
            upload_folder = Path(current_app.config['UPLOAD_FOLDER'])
            file_path = upload_folder / doc.filename
            if file_path.exists():
                file_path.unlink()

            # Delete vector collection
            try:
                rag.vector_store.delete_collection(doc.vector_collection_id)
            except Exception as vec_error:
                print(f"  ⚠ Could not delete vector collection {doc.vector_collection_id}: {vec_error}")

            db.session.delete(doc)

        db.session.commit()

        print(f"✓ Deleted {count} documents for user: {username}")

        return jsonify({
            'message': f'Successfully deleted {count} documents',
            'count': count
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@upload_bp.route('/documents/<int:document_id>/cancel', methods=['POST'])
def cancel_processing(document_id):
    """
    Immediately cancel and delete document processing.

    Returns:
        JSON with cancellation result
    """
    global _cancellation_flags

    # Get document
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

    try:
        # Set cancellation flag first (processing thread will see it)
        _cancellation_flags[document_id] = True

        # Immediately delete physical file
        file_path = Path(current_app.config['UPLOAD_FOLDER']) / document.filename
        if file_path.exists():
            file_path.unlink()
            print(f"  ✓ Deleted file: {document.filename}")

        # Delete vector collection if it exists
        try:
            rag = get_rag_engine()
            rag.vector_store.delete_collection(document.vector_collection_id)
            print(f"  ✓ Deleted vector collection: {document.vector_collection_id}")
        except Exception as vec_error:
            print(f"  ⚠ Could not delete vector collection: {vec_error}")

        # Immediately delete from database
        db.session.delete(document)
        db.session.commit()

        print(f"⊘ Document {document_id} cancelled and deleted immediately (status was: {document.processing_status})")
        return jsonify({
            'message': 'Document cancelled and deleted',
            'document_id': document_id
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to delete document: {str(e)}'}), 500


@upload_bp.route('/documents/<int:document_id>', methods=['DELETE'])
def delete_document(document_id):
    """Delete a document and all associated data"""
    document = get_or_404(Document, document_id)

    try:
        # Delete physical file
        file_path = Path(current_app.config['UPLOAD_FOLDER']) / document.filename
        if file_path.exists():
            file_path.unlink()
            print(f"  ✓ Deleted file: {document.filename}")

        # Delete vector collection from ChromaDB
        try:
            rag = get_rag_engine()
            rag.vector_store.delete_collection(document.vector_collection_id)
            print(f"  ✓ Deleted vector collection: {document.vector_collection_id}")
        except Exception as vec_error:
            print(f"  ⚠ Could not delete vector collection: {vec_error}")
            # Continue with deletion even if vector store cleanup fails

        # Delete from database (cascade will handle related records)
        db.session.delete(document)
        db.session.commit()

        print(f"✓ Document {document_id} deleted successfully")
        return jsonify({'message': 'Document deleted successfully'})

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
