"""
Quiz routes for generating and managing quizzes.
Handles quiz creation, retrieval, and submission.
"""
from flask import Blueprint, request, jsonify, current_app, abort
from app.models.database import db, DocumentSection, Quiz, QuizAttempt, User, Document
from app.services.quiz_generator import QuizGenerator

quiz_bp = Blueprint('quiz', __name__)

# Global quiz generator instance
_quiz_generator = None


def get_or_404(model, id):
    """Get a model instance by ID or abort with 404"""
    obj = db.session.get(model, id)
    if obj is None:
        abort(404)
    return obj


def get_quiz_generator():
    """Get or create quiz generator instance"""
    global _quiz_generator
    if _quiz_generator is None:
        _quiz_generator = QuizGenerator(
            ollama_base_url=current_app.config.get('OLLAMA_BASE_URL'),
            llm_model=current_app.config.get('LLM_MODEL')
        )
    return _quiz_generator


@quiz_bp.route('/generate', methods=['POST'])
def generate_quiz():
    """
    Generate a quiz for a document section using LLM.

    Expected JSON:
        {
            "section_id": int,
            "difficulty_level": str (optional, default: 'intermediate'),
            "num_questions": int (optional, default: 5),
            "question_types": list (optional, default: ['multiple_choice', 'true_false'])
        }

    Returns:
        JSON with generated quiz
    """
    data = request.get_json()

    if not data or 'section_id' not in data:
        return jsonify({'error': 'section_id is required'}), 400

    section_id = data['section_id']
    difficulty_level = data.get('difficulty_level', 'intermediate')
    num_questions = data.get('num_questions',
                             current_app.config.get('QUIZ_QUESTIONS_PER_SECTION', 5))
    question_types = data.get('question_types', ['multiple_choice', 'true_false'])

    # Verify section exists
    section = get_or_404(DocumentSection, section_id)

    try:
        # Check if quiz already exists for this section
        existing_quiz = Quiz.query.filter_by(
            section_id=section_id,
            difficulty_level=difficulty_level
        ).first()

        if existing_quiz:
            return jsonify({
                'message': 'Quiz already exists',
                'quiz': existing_quiz.to_dict()
            })

        # Get document and retrieve content from vector store
        document = get_or_404(Document, section.document_id)

        if document.processing_status != 'completed':
            return jsonify({'error': 'Document is still processing'}), 400

        # Import RAGEngine here to avoid circular imports
        from app.services.rag_engine import RAGEngine

        # Get RAG engine
        rag = RAGEngine(
            vector_db_path=current_app.config.get('VECTOR_DB_PATH'),
            embedding_model=current_app.config.get('EMBEDDING_MODEL'),
            chunk_size=current_app.config.get('CHUNK_SIZE'),
            chunk_overlap=current_app.config.get('CHUNK_OVERLAP'),
            ollama_base_url=current_app.config.get('OLLAMA_BASE_URL'),
            llm_model=current_app.config.get('LLM_MODEL')
        )

        # Retrieve ALL chunks from the document (no similarity filtering)
        print(f"  📚 Retrieving all chunks from document for quiz generation...")
        all_chunks = rag.retrieve_all(document.vector_collection_id)
        print(f"     ✓ Retrieved {len(all_chunks)} chunks")

        if not all_chunks:
            return jsonify({'error': 'No content found for this section'}), 404

        # Generate quiz using QuizGenerator
        quiz_gen = get_quiz_generator()
        questions = quiz_gen.generate_from_chunks(
            chunks=all_chunks,
            num_questions=num_questions,
            difficulty=difficulty_level,
            question_types=question_types
        )

        if not questions:
            return jsonify({'error': 'Failed to generate quiz questions'}), 500

        # Create new quiz
        quiz = Quiz(
            document_id=section.document_id,
            section_id=section_id,
            questions=questions,
            difficulty_level=difficulty_level
        )
        db.session.add(quiz)
        db.session.commit()

        return jsonify({
            'message': 'Quiz generated successfully',
            'quiz': quiz.to_dict(),
            'chunks_used': len(all_chunks)
        }), 201

    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Quiz generation failed: {str(e)}")
        return jsonify({'error': str(e)}), 500


@quiz_bp.route('/<int:quiz_id>', methods=['GET'])
def get_quiz(quiz_id):
    """
    Get quiz details (without correct answers for taking the quiz).

    Returns:
        JSON with quiz questions (answers hidden)
    """
    quiz = get_or_404(Quiz, quiz_id)

    # Remove correct answers for quiz taking
    questions_hidden = []
    for q in quiz.questions:
        question_copy = q.copy()
        question_copy.pop('correct_answer', None)
        question_copy.pop('explanation', None)
        questions_hidden.append(question_copy)

    return jsonify({
        'id': quiz.id,
        'document_id': quiz.document_id,
        'section_id': quiz.section_id,
        'difficulty_level': quiz.difficulty_level,
        'questions': questions_hidden,
        'total_questions': len(quiz.questions)
    })


@quiz_bp.route('/submit', methods=['POST'])
def submit_quiz():
    """
    Submit quiz answers and get score.

    Expected JSON:
        {
            "quiz_id": int,
            "user_id": int or "username": str,
            "answers": [str, str, ...],
            "time_taken_seconds": int (optional)
        }

    Returns:
        JSON with score, correct answers, and explanations
    """
    data = request.get_json()

    if not data or 'quiz_id' not in data or 'answers' not in data:
        return jsonify({'error': 'quiz_id and answers are required'}), 400

    quiz_id = data['quiz_id']
    answers = data['answers']
    time_taken = data.get('time_taken_seconds', 0)

    # Get or identify user
    if 'username' in data:
        user = User.query.filter_by(username=data['username']).first()
        if not user:
            user = User(username=data['username'])
            db.session.add(user)
            db.session.commit()
        user_id = user.id
    else:
        user_id = data.get('user_id', 1)  # Default user

    # Get quiz
    quiz = get_or_404(Quiz, quiz_id)

    try:
        # Grade the quiz
        total_questions = len(quiz.questions)
        correct_count = 0
        results = []

        for i, (question, user_answer) in enumerate(zip(quiz.questions, answers)):
            correct_answer = question.get('correct_answer')
            is_correct = user_answer == correct_answer

            if is_correct:
                correct_count += 1

            results.append({
                'question_id': i + 1,
                'question': question['question'],
                'user_answer': user_answer,
                'correct_answer': correct_answer,
                'is_correct': is_correct,
                'explanation': question.get('explanation', '')
            })

        # Calculate score
        score = correct_count / total_questions if total_questions > 0 else 0

        # Save attempt
        attempt = QuizAttempt(
            user_id=user_id,
            quiz_id=quiz_id,
            answers=answers,
            score=score,
            time_taken_seconds=time_taken
        )
        db.session.add(attempt)
        db.session.commit()

        # Determine if passed
        pass_threshold = current_app.config.get('QUIZ_PASS_THRESHOLD', 0.7)
        passed = score >= pass_threshold

        return jsonify({
            'attempt_id': attempt.id,
            'score': score,
            'score_percentage': f"{score * 100:.1f}%",
            'correct': correct_count,
            'total': total_questions,
            'passed': passed,
            'pass_threshold': pass_threshold,
            'results': results,
            'time_taken_seconds': time_taken
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@quiz_bp.route('/section/<int:section_id>', methods=['GET'])
def get_section_quizzes(section_id):
    """Get all quizzes for a section"""
    section = get_or_404(DocumentSection, section_id)
    quizzes = Quiz.query.filter_by(section_id=section_id).all()

    return jsonify({
        'section_id': section_id,
        'section_name': section.section_name,
        'quizzes': [q.to_dict() for q in quizzes]
    })


@quiz_bp.route('/generate-from-document', methods=['POST'])
def generate_from_document():
    """
    Generate a quiz directly from a document (no sections needed).

    Expected JSON:
        {
            "document_id": int,
            "num_questions": int (optional, default: 5),
            "difficulty_level": str (optional, default: 'intermediate'),
            "question_types": list (optional, default: ['multiple_choice', 'true_false'])
        }

    Returns:
        JSON with generated quiz
    """
    data = request.get_json()

    if not data or 'document_id' not in data:
        return jsonify({'error': 'document_id is required'}), 400

    document_id = data['document_id']
    num_questions = data.get('num_questions', 5)
    difficulty_level = data.get('difficulty_level', 'intermediate')
    question_types = data.get('question_types', ['multiple_choice', 'true_false'])

    # Verify document exists
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

    if document.processing_status != 'completed':
        return jsonify({'error': 'Document is still processing'}), 400

    try:
        print(f"\n📝 Generating quiz for document {document_id}...")

        # Import RAGEngine here to avoid circular imports
        from app.services.rag_engine import RAGEngine

        # Get RAG engine
        rag = RAGEngine(
            vector_db_path=current_app.config.get('VECTOR_DB_PATH'),
            embedding_model=current_app.config.get('EMBEDDING_MODEL'),
            chunk_size=current_app.config.get('CHUNK_SIZE'),
            chunk_overlap=current_app.config.get('CHUNK_OVERLAP'),
            ollama_base_url=current_app.config.get('OLLAMA_BASE_URL'),
            llm_model=current_app.config.get('LLM_MODEL')
        )

        # Retrieve ALL chunks from document (no similarity filtering)
        print(f"  📚 Retrieving all chunks from document...")
        all_chunks = rag.retrieve_all(document.vector_collection_id)
        print(f"     ✓ Retrieved {len(all_chunks)} chunks")

        if not all_chunks:
            return jsonify({'error': 'No content found in document'}), 404

        # Generate quiz
        quiz_gen = get_quiz_generator()
        questions = quiz_gen.generate_from_chunks(
            chunks=all_chunks,
            num_questions=num_questions,
            difficulty=difficulty_level,
            question_types=question_types
        )

        if not questions:
            return jsonify({'error': 'Failed to generate quiz questions'}), 500

        print(f"  ✓ Generated {len(questions)} questions")

        # Create quiz (without section_id, but with document_id)
        quiz = Quiz(
            document_id=document_id,
            section_id=None,
            questions=questions,
            difficulty_level=difficulty_level
        )
        db.session.add(quiz)
        db.session.commit()

        print(f"✓ Quiz created with ID: {quiz.id}")

        return jsonify({
            'message': 'Quiz generated successfully',
            'quiz_id': quiz.id,
            'num_questions': len(questions),
            'difficulty_level': difficulty_level
        }), 201

    except Exception as e:
        db.session.rollback()
        print(f"✗ Quiz generation failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
