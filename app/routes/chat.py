"""
Chat routes for RAG-based Q&A.
Handles conversational queries about uploaded documents.
"""
from flask import Blueprint, request, jsonify, current_app, Response, stream_with_context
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
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

    if document.processing_status != 'completed':
        return jsonify({
            'error': f'Document is not ready. Status: {document.processing_status}'
        }), 400

    try:
        # Get RAG engine
        rag = get_rag_engine()

        # Retrieve relevant chunks using similarity search
        print(f"\n🔍 Query: {question}")
        print(f"  📚 Retrieving relevant chunks...")

        # Use more chunks for better context, but not all
        top_k = current_app.config.get('RETRIEVAL_TOP_K', 15)
        relevant_chunks = rag.retrieve(question, document.vector_collection_id, top_k=top_k)
        print(f"     ✓ Retrieved {len(relevant_chunks)} relevant chunks")

        # Generate response using relevant chunks
        print(f"  🤖 Generating response with {rag.llm_model}...")
        answer_result = rag.generate_response(
            question,
            relevant_chunks,
            temperature=current_app.config['LLM_TEMPERATURE'],
            max_tokens=current_app.config['LLM_MAX_TOKENS']
        )

        # Format sources for response
        sources = []
        for chunk in relevant_chunks:
            sources.append({
                'text': chunk['text'],
                'metadata': chunk['metadata'],
                'rank': chunk['rank'],
                'similarity': 1 - chunk.get('distance', 0)  # Convert distance to similarity score
            })

        response = {
            'answer': answer_result['answer'],
            'sources': sources,
            'document_id': document_id,
            'metadata': {
                'chunks_used': len(relevant_chunks),
                'model': answer_result.get('model', rag.llm_model)
            }
        }

        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@chat_bp.route('/ask/stream', methods=['POST'])
def ask_question_stream():
    """
    Ask a question about a document using RAG with streaming response.

    Expected JSON:
        {
            "document_id": int,
            "question": str
        }

    Returns:
        Server-Sent Events stream with progressive response
    """
    data = request.get_json()

    if not data or 'document_id' not in data or 'question' not in data:
        return jsonify({'error': 'document_id and question are required'}), 400

    document_id = data['document_id']
    question = data['question']

    # Verify document exists
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

    if document.processing_status != 'completed':
        return jsonify({
            'error': f'Document is not ready. Status: {document.processing_status}'
        }), 400

    def generate():
        try:
            # Get RAG engine
            rag = get_rag_engine()

            # Retrieve relevant chunks using similarity search
            print(f"\n🔍 Query (streaming): {question}")
            print(f"  📚 Retrieving relevant chunks...")

            # Use more chunks for better context, but not all
            top_k = current_app.config.get('RETRIEVAL_TOP_K', 15)
            relevant_chunks = rag.retrieve(question, document.vector_collection_id, top_k=top_k)
            print(f"     ✓ Retrieved {len(relevant_chunks)} relevant chunks")

            # Generate streaming response
            print(f"  🤖 Generating streaming response with {rag.llm_model}...")

            for chunk in rag.generate_response(
                question,
                relevant_chunks,
                temperature=current_app.config['LLM_TEMPERATURE'],
                max_tokens=current_app.config['LLM_MAX_TOKENS'],
                stream=True
            ):
                yield chunk

        except Exception as e:
            import json
            yield f"data: {json.dumps({'error': True, 'text': str(e)})}\n\n"

    return Response(stream_with_context(generate()), mimetype='text/event-stream')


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
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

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
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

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
