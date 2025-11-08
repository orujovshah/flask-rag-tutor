"""
Progress routes for tracking user learning progress.
Handles progress updates, retrieval, and statistics.
"""
from datetime import timezone
from flask import Blueprint, request, jsonify, abort
from sqlalchemy import func
from app.models.database import db, User, Document, DocumentSection, UserProgress, QuizAttempt

progress_bp = Blueprint('progress', __name__)


def get_or_404(model, id):
    """Get a model instance by ID or abort with 404"""
    obj = db.session.get(model, id)
    if obj is None:
        abort(404)
    return obj


@progress_bp.route('/update', methods=['POST'])
def update_progress():
    """
    Update user progress for a section.

    Expected JSON:
        {
            "username": str,
            "document_id": int,
            "section_id": int (optional),
            "completed": bool (optional),
            "time_spent_seconds": int (optional),
            "current_chunk_index": int (optional)
        }

    Returns:
        JSON with updated progress
    """
    data = request.get_json()

    if not data or 'username' not in data or 'document_id' not in data:
        return jsonify({'error': 'username and document_id are required'}), 400

    username = data['username']
    document_id = data['document_id']
    section_id = data.get('section_id')
    completed = data.get('completed', False)
    time_spent = data.get('time_spent_seconds', 0)
    chunk_index = data.get('current_chunk_index', 0)

    # Get or create user
    user = User.query.filter_by(username=username).first()
    if not user:
        user = User(username=username)
        db.session.add(user)
        db.session.commit()

    # Verify document exists
    document = get_or_404(Document, document_id)

    try:
        # Find existing progress record
        progress = UserProgress.query.filter_by(
            user_id=user.id,
            document_id=document_id,
            section_id=section_id
        ).first()

        if progress:
            # Update existing progress
            if completed is not None:
                progress.completed = completed
            if time_spent > 0:
                progress.time_spent_seconds += time_spent
            if chunk_index is not None:
                progress.current_chunk_index = chunk_index
        else:
            # Create new progress record
            progress = UserProgress(
                user_id=user.id,
                document_id=document_id,
                section_id=section_id,
                completed=completed,
                time_spent_seconds=time_spent,
                current_chunk_index=chunk_index
            )
            db.session.add(progress)

        db.session.commit()

        return jsonify({
            'message': 'Progress updated successfully',
            'progress': progress.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@progress_bp.route('/user/<username>', methods=['GET'])
def get_user_progress(username):
    """
    Get all progress for a user.

    Query params:
        - document_id: Filter by specific document (optional)

    Returns:
        JSON with user progress across all documents or specific document
    """
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'progress': [], 'quiz_attempts': [], 'message': 'User not found'})

    query = UserProgress.query.filter_by(user_id=user.id)

    document_id = request.args.get('document_id', type=int)
    if document_id:
        query = query.filter_by(document_id=document_id)

    progress_records = query.all()

    # Get quiz attempts
    from app.models.database import Quiz

    if document_id:
        # Filter quiz attempts for quizzes belonging to this specific document
        quiz_attempts = QuizAttempt.query.filter_by(user_id=user.id).join(Quiz).filter(
            Quiz.document_id == document_id
        ).all()
    else:
        # Get all quiz attempts for the user
        quiz_attempts = QuizAttempt.query.filter_by(user_id=user.id).all()

    return jsonify({
        'username': username,
        'progress': [p.to_dict() for p in progress_records],
        'quiz_attempts': [
            {
                'id': qa.id,
                'quiz_id': qa.quiz_id,
                'score': qa.score,
                'score_percentage': f"{qa.score * 100:.1f}%",
                'time_taken_seconds': qa.time_taken_seconds,
                'attempt_date': qa.attempt_date.replace(tzinfo=timezone.utc).isoformat() if qa.attempt_date else None
            }
            for qa in quiz_attempts
        ]
    })


@progress_bp.route('/document/<int:document_id>', methods=['GET'])
def get_document_progress(document_id):
    """
    Get progress statistics for a specific document.

    Query params:
        - username: Specific user (optional)

    Returns:
        JSON with document progress statistics
    """
    document = get_or_404(Document, document_id)

    username = request.args.get('username')
    if username:
        user = User.query.filter_by(username=username).first()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        user_id = user.id
    else:
        return jsonify({'error': 'username is required'}), 400

    # Get progress records
    progress_records = UserProgress.query.filter_by(
        user_id=user_id,
        document_id=document_id
    ).all()

    # Calculate statistics
    total_sections = DocumentSection.query.filter_by(document_id=document_id).count()
    completed_sections = sum(1 for p in progress_records if p.completed)
    total_time_spent = sum(p.time_spent_seconds for p in progress_records)

    completion_percentage = (completed_sections / total_sections * 100) if total_sections > 0 else 0

    return jsonify({
        'document_id': document_id,
        'document_name': document.original_filename,
        'username': username,
        'total_sections': total_sections,
        'completed_sections': completed_sections,
        'completion_percentage': round(completion_percentage, 1),
        'total_time_spent_seconds': total_time_spent,
        'total_time_spent_minutes': round(total_time_spent / 60, 1),
        'progress_records': [p.to_dict() for p in progress_records]
    })


@progress_bp.route('/stats/<username>', methods=['GET'])
def get_user_stats(username):
    """
    Get comprehensive learning statistics for a user.

    Returns:
        JSON with overall learning stats
    """
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404

    # Progress statistics
    total_progress_records = UserProgress.query.filter_by(user_id=user.id).count()
    completed_sections = UserProgress.query.filter_by(
        user_id=user.id,
        completed=True
    ).count()
    total_time_spent = db.session.query(
        func.sum(UserProgress.time_spent_seconds)
    ).filter_by(user_id=user.id).scalar() or 0

    # Quiz statistics
    quiz_attempts = QuizAttempt.query.filter_by(user_id=user.id).all()
    total_quizzes = len(quiz_attempts)
    average_score = (sum(a.score for a in quiz_attempts) / total_quizzes) if total_quizzes > 0 else 0
    passed_quizzes = sum(1 for a in quiz_attempts if a.score >= 0.7)

    # Document statistics
    documents_started = Document.query.join(
        UserProgress,
        Document.id == UserProgress.document_id
    ).filter(UserProgress.user_id == user.id).distinct().count()

    return jsonify({
        'username': username,
        'user_since': user.created_at.replace(tzinfo=timezone.utc).isoformat() if user.created_at else None,
        'learning_stats': {
            'documents_started': documents_started,
            'sections_completed': completed_sections,
            'total_sections_accessed': total_progress_records,
            'total_time_spent_hours': round(total_time_spent / 3600, 2),
            'total_time_spent_minutes': round(total_time_spent / 60, 1)
        },
        'quiz_stats': {
            'total_attempts': total_quizzes,
            'average_score': round(average_score * 100, 1),
            'passed_quizzes': passed_quizzes,
            'pass_rate': round((passed_quizzes / total_quizzes * 100), 1) if total_quizzes > 0 else 0
        }
    })


@progress_bp.route('/clear', methods=['POST'])
def clear_progress():
    """
    Clear all progress and quiz attempts for a user and document.

    Expected JSON:
        {
            "username": str,
            "document_id": int
        }

    Returns:
        JSON with deletion result
    """
    data = request.get_json()

    if not data or 'username' not in data or 'document_id' not in data:
        return jsonify({'error': 'username and document_id are required'}), 400

    username = data['username']
    document_id = data['document_id']

    try:
        # Get user
        user = User.query.filter_by(username=username).first()
        if not user:
            return jsonify({'message': 'No user found'}), 200

        # Delete UserProgress records for this document
        progress_records = UserProgress.query.filter_by(
            user_id=user.id,
            document_id=document_id
        ).all()

        progress_count = len(progress_records)
        for record in progress_records:
            db.session.delete(record)

        # Delete QuizAttempt records for quizzes related to this document
        from app.models.database import Quiz

        # Get all quizzes for this document
        document_quizzes = Quiz.query.filter_by(document_id=document_id).all()
        quiz_ids = [quiz.id for quiz in document_quizzes]

        # Delete quiz attempts for this user and these quizzes
        quiz_attempts = QuizAttempt.query.filter(
            QuizAttempt.user_id == user.id,
            QuizAttempt.quiz_id.in_(quiz_ids)
        ).all() if quiz_ids else []

        quiz_count = len(quiz_attempts)

        for attempt in quiz_attempts:
            db.session.delete(attempt)

        db.session.commit()

        print(f"✓ Cleared progress for user {username}, document {document_id}: {progress_count} progress records, {quiz_count} quiz attempts")

        return jsonify({
            'message': f'Successfully cleared progress',
            'progress_records_deleted': progress_count,
            'quiz_attempts_deleted': quiz_count
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@progress_bp.route('/leaderboard', methods=['GET'])
def get_leaderboard():
    """
    Get leaderboard of top learners.

    Query params:
        - limit: Number of users to return (default: 10)
        - metric: Sort by 'score' or 'time' (default: 'score')

    Returns:
        JSON with ranked users
    """
    limit = request.args.get('limit', 10, type=int)
    metric = request.args.get('metric', 'score')

    users = User.query.all()
    leaderboard = []

    for user in users:
        quiz_attempts = QuizAttempt.query.filter_by(user_id=user.id).all()
        avg_score = (sum(a.score for a in quiz_attempts) / len(quiz_attempts)) if quiz_attempts else 0

        total_time = db.session.query(
            func.sum(UserProgress.time_spent_seconds)
        ).filter_by(user_id=user.id).scalar() or 0

        completed = UserProgress.query.filter_by(
            user_id=user.id,
            completed=True
        ).count()

        leaderboard.append({
            'username': user.username,
            'average_score': round(avg_score * 100, 1),
            'sections_completed': completed,
            'total_time_hours': round(total_time / 3600, 2),
            'quiz_attempts': len(quiz_attempts)
        })

    # Sort based on metric
    if metric == 'time':
        leaderboard.sort(key=lambda x: x['total_time_hours'], reverse=True)
    else:  # score
        leaderboard.sort(key=lambda x: x['average_score'], reverse=True)

    return jsonify({
        'leaderboard': leaderboard[:limit],
        'metric': metric
    })
