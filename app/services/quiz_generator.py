"""
Quiz Generator Service - Automatically generates quizzes from document content using LLM.
Uses validation-retry mechanism to ensure high-quality questions.
"""
from typing import List, Dict, Any, Optional, Tuple
import json
import requests
import re


class QuestionValidator:
    """Validates quiz questions and provides feedback for regeneration"""

    @staticmethod
    def validate_question(question: Dict[str, Any], allowed_types: Optional[List[str]] = None) -> Tuple[bool, str]:
        """
        Validate a single question.

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check required fields
        if not isinstance(question, dict):
            return False, "Question must be a dictionary"

        if 'question' not in question or not question['question']:
            return False, "Missing or empty 'question' field"

        if 'type' not in question:
            return False, "Missing 'type' field"

        if 'correct_answer' not in question or not question['correct_answer']:
            return False, "Missing or empty 'correct_answer' field"

        q_type = question['type']
        q_text = question['question']

        # Validate type is allowed
        if allowed_types and q_type not in allowed_types:
            return False, f"Question type '{q_type}' not in allowed types: {allowed_types}"

        # Type-specific validation
        if q_type == 'multiple_choice':
            return QuestionValidator._validate_multiple_choice(question)
        elif q_type == 'true_false':
            return QuestionValidator._validate_true_false(question)
        elif q_type == 'short_answer':
            return QuestionValidator._validate_short_answer(question)
        else:
            return False, f"Unknown question type: {q_type}"

    @staticmethod
    def _validate_multiple_choice(question: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate multiple choice question"""
        if 'options' not in question or not question['options']:
            return False, "Multiple choice question missing 'options' array"

        options = question['options']
        if not isinstance(options, list):
            return False, "Options must be a list"

        if len(options) < 2:
            return False, f"Multiple choice needs at least 2 options, got {len(options)}"

        if len(options) > 6:
            return False, f"Too many options ({len(options)}), maximum is 6"

        # Check if correct answer is in options
        correct = question['correct_answer']

        # Special case: if correct answer is "All of the above" but not in options, add it
        if isinstance(correct, str) and correct.lower() in ['all of the above', 'all the above', 'all of these']:
            if correct not in options:
                # Add it as the last option
                question['options'].append(correct)
                options = question['options']

        if correct not in options:
            return False, f"Correct answer '{correct[:30]}...' not found in options"

        # Check for duplicate options
        if len(options) != len(set(options)):
            return False, "Options contain duplicates"

        return True, ""

    @staticmethod
    def _validate_true_false(question: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate true/false question"""
        q_text = question['question'].lower().strip()

        # Check if question is properly phrased for yes/no answer
        valid_starts = ['is ', 'are ', 'does ', 'do ', 'can ', 'will ', 'was ',
                       'were ', 'has ', 'have ', 'should ', 'would ', 'could ']

        has_valid_start = any(q_text.startswith(start) for start in valid_starts)

        # Invalid patterns for true/false
        invalid_patterns = [
            'which of the following',
            'what is the',
            'what are the',
            'how many',
            'name the',
            'list the',
            'select all',
            'choose the',
        ]

        has_invalid_pattern = any(pattern in q_text for pattern in invalid_patterns)

        if has_invalid_pattern:
            return False, f"True/False question contains invalid pattern (like 'which of the following'). This requires multiple choice."

        if not has_valid_start and 'true or false' not in q_text:
            return False, f"True/False question must start with: {', '.join(valid_starts)} or contain 'True or False:'"

        # Check correct answer is True or False
        correct = str(question['correct_answer']).strip()
        if correct not in ['True', 'False', 'true', 'false']:
            return False, f"True/False correct answer must be 'True' or 'False', got '{correct}'"

        return True, ""

    @staticmethod
    def _validate_short_answer(question: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate short answer question"""
        # Short answer just needs a question and answer
        if len(question['correct_answer']) < 2:
            return False, "Short answer correct_answer too short"

        return True, ""


class QuizGenerator:
    """Generate quiz questions from document content using LLM with validation"""

    def __init__(self, ollama_base_url: str = "http://localhost:11434", llm_model: str = "llama2"):
        """
        Initialize quiz generator.

        Args:
            ollama_base_url: Ollama server URL
            llm_model: LLM model name (llama2, mistral, etc.)
        """
        self.ollama_base_url = ollama_base_url.rstrip('/')
        self.llm_model = llm_model
        self.validator = QuestionValidator()
        print(f"✓ Quiz Generator initialized with model: {llm_model}")

    def generate_quiz(self, content: str, num_questions: int = 5,
                     difficulty: str = "intermediate",
                     question_types: Optional[List[str]] = None,
                     max_retries: int = 3) -> List[Dict[str, Any]]:
        """
        Generate quiz questions from content with validation-retry mechanism.

        Args:
            content: Text content to generate questions from
            num_questions: Number of questions to generate
            difficulty: Difficulty level (beginner, intermediate, advanced)
            question_types: List of question types to generate
                          Options: 'multiple_choice', 'true_false', 'short_answer'
            max_retries: Maximum retries for generating valid questions

        Returns:
            List of validated question dictionaries
        """
        if not content or len(content.strip()) < 50:
            raise ValueError("Content too short to generate meaningful questions")

        if question_types is None:
            question_types = ['multiple_choice', 'true_false']

        valid_questions = []
        retry_count = 0

        while len(valid_questions) < num_questions and retry_count < max_retries:
            # How many more questions do we need?
            remaining = num_questions - len(valid_questions)

            # Generate questions
            prompt = self._build_quiz_prompt(content, remaining, difficulty, question_types)
            raw_questions = self._generate_with_llm(prompt)

            # Validate each question
            for q in raw_questions:
                # Normalize first (before validation)
                q = self._normalize_question(q, difficulty)

                is_valid, error_msg = self.validator.validate_question(q, question_types)

                if is_valid:
                    valid_questions.append(q)
                    print(f"✓ Valid question: {q['question'][:50]}... (type: {q['type']})")
                else:
                    print(f"✗ Invalid question: {error_msg}")
                    print(f"  Question: {q.get('question', 'N/A')[:50]}...")
                    # Debug: show the problematic question structure
                    if error_msg.startswith("Missing"):
                        print(f"  DEBUG: Question keys: {list(q.keys())}")
                        print(f"  DEBUG: Question data: {q}")

                # Stop if we have enough
                if len(valid_questions) >= num_questions:
                    break

            retry_count += 1

        if len(valid_questions) < num_questions:
            print(f"⚠️  Generated {len(valid_questions)} valid questions, expected {num_questions}")

        return valid_questions[:num_questions]

    def _build_quiz_prompt(self, content: str, num_questions: int,
                          difficulty: str, question_types: List[str]) -> str:
        """Build the prompt for quiz generation"""

        # Build type descriptions
        type_examples = []

        if 'multiple_choice' in question_types:
            type_examples.append("""Multiple Choice Example:
{
  "question": "What is Python primarily used for?",
  "type": "multiple_choice",
  "options": ["Web development", "Data science", "Game development", "Mobile apps"],
  "correct_answer": "Data science",
  "explanation": "Python is widely used in data science due to its extensive libraries",
  "difficulty": "beginner"
}""")

        if 'true_false' in question_types:
            type_examples.append("""True/False Example (MUST start with: Is, Are, Does, Do, Can, Will, Was, Were, Has, Have):
{
  "question": "Is Python an interpreted programming language?",
  "type": "true_false",
  "options": ["True", "False"],
  "correct_answer": "True",
  "explanation": "Python code is executed line by line by the interpreter",
  "difficulty": "beginner"
}""")

        if 'short_answer' in question_types:
            type_examples.append("""Short Answer Example:
{
  "question": "What keyword is used to define a function in Python?",
  "type": "short_answer",
  "correct_answer": "def",
  "explanation": "The 'def' keyword is used to define functions in Python",
  "difficulty": "beginner"
}""")

        examples_text = '\n\n'.join(type_examples)

        # Build type requirement
        if len(question_types) == 1:
            type_requirement = f"ALL {num_questions} questions MUST be type '{question_types[0]}'"
        else:
            type_requirement = f"Mix these types evenly: {', '.join(question_types)}"

        prompt = f"""Generate {num_questions} quiz questions as a JSON array.

CONTENT:
{content}

RULES:
1. Difficulty: {difficulty}
2. Types: {type_requirement}
3. Multiple choice: options array with 2-6 choices, correct_answer must be in options
4. True/False: question must start with Is/Are/Does/Do/Can/Will/Was/Were/Has/Have
5. Return ONLY the JSON array, no explanatory text before or after

EXAMPLES:
{examples_text}

JSON array with {num_questions} questions:"""

        return prompt

    def _generate_with_llm(self, prompt: str) -> List[Dict[str, Any]]:
        """Generate questions using LLM"""
        try:
            response = requests.post(
                f"{self.ollama_base_url}/api/generate",
                json={
                    "model": self.llm_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.7,
                        "num_predict": 2000
                    }
                },
                timeout=120
            )

            if response.status_code == 200:
                result = response.json()
                generated_text = result['response']
                questions = self._parse_json(generated_text)
                return questions
            else:
                raise Exception(f"Ollama returned status {response.status_code}")

        except requests.exceptions.ConnectionError:
            raise Exception("Could not connect to Ollama. Make sure Ollama is running (ollama serve).")
        except Exception as e:
            raise Exception(f"Error generating quiz: {str(e)}")

    def _parse_json(self, generated_text: str) -> List[Dict[str, Any]]:
        """Parse JSON from LLM response"""
        try:
            # Clean text
            cleaned_text = generated_text.strip()

            # Strategy 1: Try to find a JSON array [...]
            json_match = re.search(r'\[\s*\{.*?\}\s*\]', cleaned_text, re.DOTALL)
            if json_match:
                json_text = json_match.group(0)
                try:
                    questions = json.loads(json_text)
                    if isinstance(questions, list):
                        return questions
                except json.JSONDecodeError:
                    pass

            # Strategy 2: Try to find complete JSON objects more carefully
            # Use a more robust approach: find { matching with }
            brace_count = 0
            start_idx = None
            objects_text = []

            for i, char in enumerate(cleaned_text):
                if char == '{':
                    if brace_count == 0:
                        start_idx = i
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0 and start_idx is not None:
                        objects_text.append(cleaned_text[start_idx:i+1])
                        start_idx = None

            if objects_text:
                parsed_objects = []
                for obj_text in objects_text:
                    try:
                        obj = json.loads(obj_text)
                        if isinstance(obj, dict) and 'question' in obj:
                            parsed_objects.append(obj)
                    except json.JSONDecodeError:
                        continue

                if parsed_objects:
                    return parsed_objects

            # Strategy 3: Clean the text more aggressively and try again
            # Remove common conversational prefixes
            cleaned_text = re.sub(r'^(Sure|Here|Okay|Question|Quiz).*?[\n\r]', '', cleaned_text, flags=re.IGNORECASE)
            cleaned_text = cleaned_text.strip()

            # Try parsing as JSON array
            if cleaned_text.startswith('['):
                questions = json.loads(cleaned_text)
                if isinstance(questions, list):
                    return questions

            return []

        except Exception as e:
            print(f"⚠️  JSON parsing failed: {e}")
            print(f"⚠️  Generated text: {generated_text[:300]}...")
            return []

    def _normalize_question(self, question: Dict[str, Any], difficulty: str) -> Dict[str, Any]:
        """Normalize question format"""
        # Check if question is a dict
        if not isinstance(question, dict):
            return question

        # Normalize type variations
        if 'type' in question:
            if question['type'] == 'true_or_false':
                question['type'] = 'true_false'

        # Set defaults
        question.setdefault('explanation', '')
        question.setdefault('difficulty', difficulty)

        # Normalize true/false (only if correct_answer exists)
        if question.get('type') == 'true_false' and 'correct_answer' in question:
            question['options'] = ['True', 'False']
            # Normalize answer
            answer = str(question['correct_answer']).strip()
            if answer.lower() == 'true':
                question['correct_answer'] = 'True'
            else:
                question['correct_answer'] = 'False'

        return question

    def generate_from_chunks(self, chunks: List[Dict[str, Any]], num_questions: int = 5,
                           difficulty: str = "intermediate",
                           question_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Generate quiz from retrieved chunks (from RAG engine).

        Args:
            chunks: List of chunk dictionaries with 'text' field
            num_questions: Number of questions to generate
            difficulty: Difficulty level
            question_types: List of question types to generate (optional)

        Returns:
            List of quiz questions
        """
        if not chunks:
            raise ValueError("No chunks provided")

        # Combine chunk texts
        content = "\n\n".join([chunk['text'] for chunk in chunks])

        # Limit content length to avoid token limits
        max_chars = 3000
        if len(content) > max_chars:
            content = content[:max_chars] + "..."

        return self.generate_quiz(content, num_questions, difficulty, question_types)
