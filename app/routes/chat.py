"""
Chat routes for RAG-based Q&A.
Handles conversational queries about uploaded documents.
"""
from flask import Blueprint, request, jsonify, current_app
from app.models.database import db, Document
from app.services.rag_engine import RAGEngine

chat_bp = Blueprint('chat', __name__)

# Global RAG engine instance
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


@chat_bp.route('/ask', methods=['POST'])
def ask_question():
    """
    Ask a question about a document using RAG.

    Expected JSON:
        {
            "document_id": int,
            "question": str,
            "difficulty_level": str (optional, default: "intermediate")
        }

    Returns:
        JSON with answer and source citations
    """
    data = request.get_json()

    if not data or 'document_id' not in data or 'question' not in data:
        return jsonify({'error': 'document_id and question are required'}), 400

    document_id = data['document_id']
    question = data['question']
    difficulty_level = data.get('difficulty_level', 'intermediate')

    # Verify document exists
    document = Document.query.get_or_404(document_id)

    if document.processing_status != 'completed':
        return jsonify({
            'error': f'Document is not ready. Status: {document.processing_status}'
        }), 400

    try:
        # Get RAG engine
        rag = get_rag_engine()

        # Get retrieval parameters
        top_k = data.get('top_k', current_app.config['RETRIEVAL_TOP_K'])

        # Query using RAG
        result = rag.query(
            question,
            document.vector_collection_id,
            top_k=top_k
        )

        # Format sources for response
        sources = []
        for chunk in result['sources']:
            sources.append({
                'text': chunk['text'],
                'metadata': chunk['metadata'],
                'distance': chunk['distance'],
                'rank': chunk['rank']
            })

        response = {
            'answer': result['answer'],
            'sources': sources,
            'document_id': document_id,
            'metadata': result['metadata']
        }

        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@chat_bp.route('/history', methods=['GET'])
def get_chat_history():
    """
    Get chat history for a document.

    Query params:
        - document_id: Document ID

    Returns:
        JSON array of previous Q&A interactions
    """
    document_id = request.args.get('document_id', type=int)

    if not document_id:
        return jsonify({'error': 'document_id is required'}), 400

    # Verify document exists
    document = Document.query.get_or_404(document_id)

    # TODO: Implement chat history storage (optional feature)
    # For now, return empty array
    return jsonify({
        'document_id': document_id,
        'history': []
    })


@chat_bp.route('/explain', methods=['POST'])
def explain_concept():
    """
    Request detailed explanation of a specific concept.

    Expected JSON:
        {
            "document_id": int,
            "concept": str,
            "explanation_style": str (optional: "simple", "detailed", "example")
        }

    Returns:
        JSON with detailed explanation
    """
    data = request.get_json()

    if not data or 'document_id' not in data or 'concept' not in data:
        return jsonify({'error': 'document_id and concept are required'}), 400

    document_id = data['document_id']
    concept = data['concept']
    explanation_style = data.get('explanation_style', 'detailed')

    # Verify document exists
    document = Document.query.get_or_404(document_id)

    try:
        # TODO: Implement concept explanation with RAG (Phase 2)
        response = {
            'concept': concept,
            'explanation': f'[Explanation engine not yet implemented] Concept: {concept}',
            'examples': [],
            'related_concepts': [],
            'style': explanation_style
        }

        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500
