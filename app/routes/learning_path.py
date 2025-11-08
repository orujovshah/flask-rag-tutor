"""
Learning Path routes for personalized learning experiences.
Handles user level assessment, learning path generation, and progress tracking.
"""
from flask import Blueprint, request, jsonify, current_app
from app.models.database import db, User, Document, DocumentSection
from app.services.learning_path import LearningPathManager

learning_path_bp = Blueprint('learning_path', __name__)

# Global learning path manager instance
_learning_path_manager = None


def get_learning_path_manager():
    """Get or create learning path manager instance"""
    global _learning_path_manager
    if _learning_path_manager is None:
        _learning_path_manager = LearningPathManager(
            pass_threshold=current_app.config.get('QUIZ_PASS_THRESHOLD', 0.7),
            mastery_threshold=current_app.config.get('QUIZ_MASTERY_THRESHOLD', 0.85)
        )
    return _learning_path_manager


@learning_path_bp.route('/assess', methods=['POST'])
def assess_level():
    """
    Assess user's skill level for a document based on quiz performance.

    Expected JSON:
        {
            "user_id": int or "username": str,
            "document_id": int
        }

    Returns:
        JSON with level assessment
    """
    data = request.get_json()

    if not data or 'document_id' not in data:
        return jsonify({'error': 'document_id is required'}), 400

    document_id = data['document_id']

    # Get or identify user
    if 'username' in data:
        user = User.query.filter_by(username=data['username']).first()
        if not user:
            user = User(username=data['username'])
            db.session.add(user)
            db.session.commit()
        user_id = user.id
    elif 'user_id' in data:
        user_id = data['user_id']
    else:
        return jsonify({'error': 'user_id or username is required'}), 400

    # Verify document exists
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

    try:
        manager = get_learning_path_manager()
        assessment = manager.assess_user_level(user_id, document_id)

        return jsonify({
            'user_id': user_id,
            'document_id': document_id,
            'assessment': assessment
        })

    except Exception as e:
        current_app.logger.error(f"Level assessment failed: {str(e)}")
        return jsonify({'error': str(e)}), 500


@learning_path_bp.route('/path', methods=['POST'])
def get_path():
    """
    Get personalized learning path for a user through a document.

    Expected JSON:
        {
            "user_id": int or "username": str,
            "document_id": int
        }

    Returns:
        JSON with complete learning path
    """
    data = request.get_json()

    if not data or 'document_id' not in data:
        return jsonify({'error': 'document_id is required'}), 400

    document_id = data['document_id']

    # Get or identify user
    if 'username' in data:
        user = User.query.filter_by(username=data['username']).first()
        if not user:
            user = User(username=data['username'])
            db.session.add(user)
            db.session.commit()
        user_id = user.id
    elif 'user_id' in data:
        user_id = data['user_id']
    else:
        return jsonify({'error': 'user_id or username is required'}), 400

    # Verify document exists
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

    try:
        manager = get_learning_path_manager()
        learning_path = manager.get_learning_path(user_id, document_id)

        if 'error' in learning_path:
            return jsonify(learning_path), 404

        return jsonify(learning_path)

    except Exception as e:
        current_app.logger.error(f"Learning path generation failed: {str(e)}")
        return jsonify({'error': str(e)}), 500


@learning_path_bp.route('/recommend-difficulty', methods=['POST'])
def recommend_difficulty():
    """
    Get difficulty recommendation based on recent quiz performance.

    Expected JSON:
        {
            "user_id": int or "username": str,
            "section_id": int,
            "recent_score": float
        }

    Returns:
        JSON with difficulty recommendation
    """
    data = request.get_json()

    if not data or 'section_id' not in data or 'recent_score' not in data:
        return jsonify({'error': 'section_id and recent_score are required'}), 400

    section_id = data['section_id']
    recent_score = data['recent_score']

    # Validate score
    try:
        recent_score = float(recent_score)
        if not 0.0 <= recent_score <= 1.0:
            return jsonify({'error': 'recent_score must be between 0.0 and 1.0'}), 400
    except ValueError:
        return jsonify({'error': 'recent_score must be a number'}), 400

    # Get or identify user
    if 'username' in data:
        user = User.query.filter_by(username=data['username']).first()
        if not user:
            user = User(username=data['username'])
            db.session.add(user)
            db.session.commit()
        user_id = user.id
    elif 'user_id' in data:
        user_id = data['user_id']
    else:
        return jsonify({'error': 'user_id or username is required'}), 400

    # Verify section exists
    section = db.session.get(DocumentSection, section_id)
    if not section:
        return jsonify({'error': 'Section not found'}), 404

    try:
        manager = get_learning_path_manager()
        recommendation = manager.recommend_next_difficulty(user_id, section_id, recent_score)

        if 'error' in recommendation:
            return jsonify(recommendation), 404

        return jsonify({
            'user_id': user_id,
            'section_id': section_id,
            'recommendation': recommendation
        })

    except Exception as e:
        current_app.logger.error(f"Difficulty recommendation failed: {str(e)}")
        return jsonify({'error': str(e)}), 500


@learning_path_bp.route('/progress', methods=['POST'])
def get_progress():
    """
    Get comprehensive progress summary for a user on a document.

    Expected JSON:
        {
            "user_id": int or "username": str,
            "document_id": int
        }

    Returns:
        JSON with progress summary
    """
    data = request.get_json()

    if not data or 'document_id' not in data:
        return jsonify({'error': 'document_id is required'}), 400

    document_id = data['document_id']

    # Get or identify user
    if 'username' in data:
        user = User.query.filter_by(username=data['username']).first()
        if not user:
            user = User(username=data['username'])
            db.session.add(user)
            db.session.commit()
        user_id = user.id
    elif 'user_id' in data:
        user_id = data['user_id']
    else:
        return jsonify({'error': 'user_id or username is required'}), 400

    # Verify document exists
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

    try:
        manager = get_learning_path_manager()
        summary = manager.get_progress_summary(user_id, document_id)

        if 'error' in summary:
            return jsonify(summary), 404

        return jsonify(summary)

    except Exception as e:
        current_app.logger.error(f"Progress summary failed: {str(e)}")
        return jsonify({'error': str(e)}), 500


@learning_path_bp.route('/next-section', methods=['POST'])
def get_next_section():
    """
    Get the next recommended section to study.

    Expected JSON:
        {
            "user_id": int or "username": str,
            "document_id": int
        }

    Returns:
        JSON with next section recommendation
    """
    data = request.get_json()

    if not data or 'document_id' not in data:
        return jsonify({'error': 'document_id is required'}), 400

    document_id = data['document_id']

    # Get or identify user
    if 'username' in data:
        user = User.query.filter_by(username=data['username']).first()
        if not user:
            user = User(username=data['username'])
            db.session.add(user)
            db.session.commit()
        user_id = user.id
    elif 'user_id' in data:
        user_id = data['user_id']
    else:
        return jsonify({'error': 'user_id or username is required'}), 400

    # Verify document exists
    document = db.session.get(Document, document_id)
    if not document:
        return jsonify({'error': 'Document not found'}), 404

    try:
        manager = get_learning_path_manager()
        learning_path = manager.get_learning_path(user_id, document_id)

        if 'error' in learning_path:
            return jsonify(learning_path), 404

        next_section = learning_path.get('next_section')

        if next_section:
            return jsonify({
                'user_id': user_id,
                'document_id': document_id,
                'next_section': next_section,
                'progress_percentage': learning_path['progress_percentage']
            })
        else:
            return jsonify({
                'user_id': user_id,
                'document_id': document_id,
                'next_section': None,
                'message': 'All sections completed!',
                'progress_percentage': learning_path['progress_percentage']
            })

    except Exception as e:
        current_app.logger.error(f"Next section lookup failed: {str(e)}")
        return jsonify({'error': str(e)}), 500
