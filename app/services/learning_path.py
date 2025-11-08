"""
Learning Path Service - Manages adaptive learning paths based on user performance.
Provides difficulty assessment, section sequencing, and personalized recommendations.
"""
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from app.models.database import db, User, Document, DocumentSection, Quiz, QuizAttempt, UserProgress


class LearningPathManager:
    """Manages adaptive learning paths for users"""

    def __init__(self, pass_threshold: float = 0.7, mastery_threshold: float = 0.85):
        """
        Initialize learning path manager.

        Args:
            pass_threshold: Minimum score to pass a section (default: 0.7)
            mastery_threshold: Score indicating mastery (default: 0.85)
        """
        self.pass_threshold = pass_threshold
        self.mastery_threshold = mastery_threshold
        self.difficulty_levels = ['beginner', 'intermediate', 'advanced']

    def assess_user_level(self, user_id: int, document_id: int) -> Dict[str, Any]:
        """
        Assess user's current skill level for a document based on quiz performance.

        Args:
            user_id: User ID
            document_id: Document ID

        Returns:
            Dictionary with assessment results
        """
        # Get all quiz attempts for this user on this document's sections
        document = db.session.get(Document, document_id)
        if not document:
            return {
                'current_level': 'beginner',
                'confidence': 0.0,
                'attempts_analyzed': 0
            }

        section_ids = [s.id for s in document.sections]

        attempts = QuizAttempt.query.join(Quiz).filter(
            QuizAttempt.user_id == user_id,
            Quiz.section_id.in_(section_ids)
        ).order_by(QuizAttempt.attempt_date.desc()).limit(10).all()

        if not attempts:
            return {
                'current_level': 'beginner',
                'confidence': 0.0,
                'attempts_analyzed': 0,
                'recommendation': 'Start with beginner level to establish baseline'
            }

        # Calculate average score by difficulty level
        level_scores = {'beginner': [], 'intermediate': [], 'advanced': []}

        for attempt in attempts:
            quiz = attempt.quiz
            if quiz.difficulty_level in level_scores:
                level_scores[quiz.difficulty_level].append(attempt.score)

        # Determine current level based on performance
        current_level = 'beginner'
        confidence = 0.0

        # Check advanced level
        if level_scores['advanced'] and len(level_scores['advanced']) >= 2:
            avg_score = sum(level_scores['advanced']) / len(level_scores['advanced'])
            if avg_score >= self.pass_threshold:
                current_level = 'advanced'
                confidence = avg_score

        # Check intermediate level
        elif level_scores['intermediate'] and len(level_scores['intermediate']) >= 2:
            avg_score = sum(level_scores['intermediate']) / len(level_scores['intermediate'])
            if avg_score >= self.pass_threshold:
                current_level = 'intermediate'
                confidence = avg_score
            else:
                current_level = 'beginner'
                confidence = 1.0 - avg_score

        # Check beginner level
        elif level_scores['beginner']:
            avg_score = sum(level_scores['beginner']) / len(level_scores['beginner'])
            current_level = 'beginner'
            confidence = avg_score

        return {
            'current_level': current_level,
            'confidence': confidence,
            'attempts_analyzed': len(attempts),
            'level_scores': {
                level: sum(scores) / len(scores) if scores else None
                for level, scores in level_scores.items()
            },
            'recommendation': self._get_level_recommendation(current_level, confidence)
        }

    def _get_level_recommendation(self, level: str, confidence: float) -> str:
        """Get recommendation based on assessed level"""
        if confidence >= self.mastery_threshold:
            if level == 'advanced':
                return f"Excellent mastery of {level} content. Consider teaching or advanced projects."
            else:
                next_level = self.difficulty_levels[self.difficulty_levels.index(level) + 1]
                return f"Strong {level} performance. Ready to advance to {next_level}."
        elif confidence >= self.pass_threshold:
            return f"Good {level} performance. Continue practicing or advance when ready."
        else:
            if level != 'beginner':
                prev_level = self.difficulty_levels[self.difficulty_levels.index(level) - 1]
                return f"Consider reviewing {prev_level} content before continuing {level}."
            return f"Keep practicing {level} content to build confidence."

    def get_learning_path(self, user_id: int, document_id: int) -> Dict[str, Any]:
        """
        Generate a personalized learning path for a user through a document.

        Args:
            user_id: User ID
            document_id: Document ID

        Returns:
            Dictionary with learning path details
        """
        document = db.session.get(Document, document_id)
        if not document:
            return {'error': 'Document not found'}

        # Get user's assessed level
        assessment = self.assess_user_level(user_id, document_id)
        recommended_level = assessment['current_level']

        # Get all sections for this document
        sections = DocumentSection.query.filter_by(
            document_id=document_id
        ).order_by(DocumentSection.section_order).all()

        if not sections:
            return {
                'document_id': document_id,
                'document_name': document.original_filename,
                'assessed_level': recommended_level,
                'assessment_confidence': assessment['confidence'],
                'recommendation': assessment['recommendation'],
                'sections': [],
                'total_sections': 0,
                'completed_sections': 0,
                'progress_percentage': 0.0,
                'next_section': None
            }

        # Get user progress for each section
        progress_records = UserProgress.query.filter_by(
            user_id=user_id,
            document_id=document_id
        ).all()

        progress_map = {p.section_id: p for p in progress_records if p.section_id}

        # Build learning path
        path_sections = []

        for section in sections:
            section_info = self._build_section_info(
                section,
                progress_map.get(section.id),
                user_id,
                recommended_level
            )
            path_sections.append(section_info)

        # Calculate overall progress
        completed_sections = sum(1 for s in path_sections if s['completed'])
        progress_percentage = (completed_sections / len(sections) * 100) if sections else 0

        return {
            'document_id': document_id,
            'document_name': document.original_filename,
            'assessed_level': recommended_level,
            'assessment_confidence': assessment['confidence'],
            'recommendation': assessment['recommendation'],
            'sections': path_sections,
            'total_sections': len(sections),
            'completed_sections': completed_sections,
            'progress_percentage': progress_percentage,
            'next_section': self._find_next_section(path_sections)
        }

    def _build_section_info(self, section: DocumentSection, progress: Optional[UserProgress],
                           user_id: int, recommended_level: str) -> Dict[str, Any]:
        """Build detailed info for a section in the learning path"""

        # Get quiz attempts for this section
        quizzes = Quiz.query.filter_by(section_id=section.id).all()
        quiz_attempts = []
        best_score = None

        for quiz in quizzes:
            attempts = QuizAttempt.query.filter_by(
                user_id=user_id,
                quiz_id=quiz.id
            ).order_by(QuizAttempt.attempt_date.desc()).all()

            quiz_attempts.extend(attempts)

            if attempts:
                quiz_best = max(a.score for a in attempts)
                if best_score is None or quiz_best > best_score:
                    best_score = quiz_best

        # Determine section status
        completed = progress.completed if progress else False
        if not completed and best_score and best_score >= self.pass_threshold:
            completed = True

        # Determine mastery level
        mastery_level = None
        if best_score is not None:
            if best_score >= self.mastery_threshold:
                mastery_level = 'mastered'
            elif best_score >= self.pass_threshold:
                mastery_level = 'proficient'
            else:
                mastery_level = 'learning'

        # Check if section matches recommended difficulty
        difficulty_match = section.difficulty_level == recommended_level if section.difficulty_level else None

        return {
            'section_id': section.id,
            'section_name': section.section_name,
            'section_order': section.section_order,
            'difficulty_level': section.difficulty_level,
            'difficulty_match': difficulty_match,
            'estimated_time_minutes': section.estimated_time_minutes,
            'completed': completed,
            'mastery_level': mastery_level,
            'best_score': best_score,
            'quiz_attempts': len(quiz_attempts),
            'last_accessed': progress.last_accessed.replace(tzinfo=timezone.utc).isoformat() if progress and progress.last_accessed else None,
            'time_spent_seconds': progress.time_spent_seconds if progress else 0
        }

    def _find_next_section(self, sections: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Find the next recommended section to study"""

        # Strategy 1: Find first incomplete section
        for section in sections:
            if not section['completed']:
                return {
                    'section_id': section['section_id'],
                    'section_name': section['section_name'],
                    'reason': 'Next in sequence'
                }

        # Strategy 2: Find sections with low mastery that need review
        for section in sections:
            if section['mastery_level'] == 'learning':
                return {
                    'section_id': section['section_id'],
                    'section_name': section['section_name'],
                    'reason': 'Needs review (low mastery)'
                }

        # All sections completed
        return None

    def recommend_next_difficulty(self, user_id: int, section_id: int,
                                 recent_score: float) -> Dict[str, Any]:
        """
        Recommend next difficulty level based on recent quiz performance.

        Args:
            user_id: User ID
            section_id: Section ID just completed
            recent_score: Score from most recent quiz attempt

        Returns:
            Dictionary with difficulty recommendation
        """
        section = db.session.get(DocumentSection, section_id)
        if not section:
            return {'error': 'Section not found'}

        current_difficulty = section.difficulty_level or 'intermediate'
        current_index = self.difficulty_levels.index(current_difficulty)

        # Get recent performance history
        quizzes = Quiz.query.filter_by(
            section_id=section_id,
            difficulty_level=current_difficulty
        ).all()

        recent_attempts = []
        for quiz in quizzes:
            attempts = QuizAttempt.query.filter_by(
                user_id=user_id,
                quiz_id=quiz.id
            ).order_by(QuizAttempt.attempt_date.desc()).limit(3).all()
            recent_attempts.extend(attempts)

        # Calculate average of recent attempts
        if recent_attempts:
            avg_score = sum(a.score for a in recent_attempts) / len(recent_attempts)
        else:
            avg_score = recent_score

        # Determine recommendation
        if avg_score >= self.mastery_threshold:
            # Excellent performance - recommend moving up
            if current_index < len(self.difficulty_levels) - 1:
                recommended_difficulty = self.difficulty_levels[current_index + 1]
                recommendation = f"Excellent performance! Ready for {recommended_difficulty} content."
                action = 'advance'
            else:
                recommended_difficulty = current_difficulty
                recommendation = "Mastered advanced content. Consider teaching or mentoring."
                action = 'maintain'

        elif avg_score >= self.pass_threshold:
            # Good performance - maintain current level
            recommended_difficulty = current_difficulty
            recommendation = f"Good progress. Continue with {current_difficulty} content."
            action = 'maintain'

        else:
            # Struggling - recommend reviewing or moving down
            if current_index > 0:
                recommended_difficulty = self.difficulty_levels[current_index - 1]
                recommendation = f"Consider reviewing {recommended_difficulty} content first."
                action = 'review'
            else:
                recommended_difficulty = current_difficulty
                recommendation = f"Keep practicing {current_difficulty} content. Review fundamentals."
                action = 'review'

        return {
            'current_difficulty': current_difficulty,
            'recent_score': recent_score,
            'average_score': avg_score,
            'recommended_difficulty': recommended_difficulty,
            'recommendation': recommendation,
            'action': action,
            'attempts_analyzed': len(recent_attempts)
        }

    def get_progress_summary(self, user_id: int, document_id: int) -> Dict[str, Any]:
        """
        Get comprehensive progress summary for a user on a document.

        Args:
            user_id: User ID
            document_id: Document ID

        Returns:
            Dictionary with progress summary
        """
        document = db.session.get(Document, document_id)
        if not document:
            return {'error': 'Document not found'}

        # Get learning path
        learning_path = self.get_learning_path(user_id, document_id)

        # Get all quiz attempts
        section_ids = [s.id for s in document.sections]
        all_attempts = QuizAttempt.query.join(Quiz).filter(
            QuizAttempt.user_id == user_id,
            Quiz.section_id.in_(section_ids)
        ).all()

        # Calculate statistics
        total_attempts = len(all_attempts)
        if total_attempts > 0:
            avg_score = sum(a.score for a in all_attempts) / total_attempts
            best_score = max(a.score for a in all_attempts)
            total_time = sum(a.time_taken_seconds for a in all_attempts if a.time_taken_seconds)
        else:
            avg_score = 0.0
            best_score = 0.0
            total_time = 0

        # Get mastery distribution
        sections = learning_path['sections']
        mastery_distribution = {
            'mastered': sum(1 for s in sections if s['mastery_level'] == 'mastered'),
            'proficient': sum(1 for s in sections if s['mastery_level'] == 'proficient'),
            'learning': sum(1 for s in sections if s['mastery_level'] == 'learning'),
            'not_started': sum(1 for s in sections if s['mastery_level'] is None)
        }

        # Get recent activity
        recent_attempts = sorted(all_attempts, key=lambda a: a.attempt_date, reverse=True)[:5]
        recent_activity = [
            {
                'date': a.attempt_date.replace(tzinfo=timezone.utc).isoformat() if a.attempt_date else None,
                'quiz_id': a.quiz_id,
                'score': a.score,
                'score_percentage': f"{a.score * 100:.1f}%"
            }
            for a in recent_attempts
        ]

        return {
            'user_id': user_id,
            'document_id': document_id,
            'document_name': document.original_filename,
            'assessed_level': learning_path['assessed_level'],
            'progress_percentage': learning_path['progress_percentage'],
            'completed_sections': learning_path['completed_sections'],
            'total_sections': learning_path['total_sections'],
            'total_quiz_attempts': total_attempts,
            'average_score': avg_score,
            'average_score_percentage': f"{avg_score * 100:.1f}%",
            'best_score': best_score,
            'best_score_percentage': f"{best_score * 100:.1f}%",
            'total_time_minutes': total_time // 60,
            'mastery_distribution': mastery_distribution,
            'recent_activity': recent_activity,
            'next_section': learning_path['next_section']
        }
