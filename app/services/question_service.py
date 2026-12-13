"""Business logic and domain validation for Questions."""

from typing import List, Optional, Tuple

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.question import QuestionDocument
from app.repositories.question_repo import QuestionRepository
from app.schemas.question import QuestionCreate, QuestionUpdate


class DomainError(Exception):
    """Base class for service-layer domain errors."""


class QuestionNotFoundError(DomainError):
    """Raised when a question with the requested ID does not exist."""

    def __init__(self, question_id: str) -> None:
        super().__init__(f"Question with id {question_id} was not found.")
        self.question_id = question_id


class QuestionValidationError(DomainError):
    """Raised when question business validation fails."""


class QuestionService:
    """Coordinates Question domain rules and repository operations."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.repo = QuestionRepository(db)

    @staticmethod
    def _validate_object_id(question_id: str) -> None:
        if not ObjectId.is_valid(question_id):
            raise QuestionValidationError(f"Invalid question id '{question_id}'.")

    @staticmethod
    def _clean_question_text(value: Optional[str]) -> str:
        if value is None or not value.strip():
            raise QuestionValidationError("Question text cannot be blank.")
        return value.strip()

    @staticmethod
    def _clean_options(options: Optional[List[str]]) -> List[str]:
        if options is None:
            raise QuestionValidationError("Options cannot be null.")
        cleaned = [opt.strip() for opt in options if opt.strip()]
        if len(cleaned) < 2:
            raise QuestionValidationError("At least 2 non-empty options are required.")
        return cleaned

    @staticmethod
    def _validate_answer(answer: Optional[str], options: List[str]) -> str:
        if answer is None or not answer.strip():
            raise QuestionValidationError("Answer cannot be blank.")
        cleaned = answer.strip()
        if cleaned not in options:
            raise QuestionValidationError("Answer must match one of the options.")
        return cleaned

    async def create_question(self, payload: QuestionCreate) -> QuestionDocument:
        """Validate question data and persist it to MongoDB."""
        clean_question = self._clean_question_text(payload.question)
        clean_options = self._clean_options(payload.options)
        clean_answer = self._validate_answer(payload.answer, clean_options)
        clean_category = payload.category.strip() if payload.category else None

        return await self.repo.create(
            question=clean_question,
            options=clean_options,
            answer=clean_answer,
            category=clean_category,
        )

    async def get_question(self, question_id: str) -> QuestionDocument:
        """Retrieve a Question by ObjectId string or raise QuestionNotFoundError."""
        self._validate_object_id(question_id)

        question = await self.repo.get_by_id(question_id)
        if question is None:
            raise QuestionNotFoundError(question_id)
        return question

    async def list_questions(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[QuestionDocument], int]:
        """Return paginated questions and total document count."""
        if skip < 0:
            raise QuestionValidationError("skip must be greater than or equal to 0.")
        if limit < 1 or limit > 100:
            raise QuestionValidationError("limit must be between 1 and 100.")

        items = await self.repo.list_questions(skip=skip, limit=limit)
        total = await self.repo.count_questions()
        return items, total

    async def update_question(
        self,
        question_id: str,
        payload: QuestionUpdate,
    ) -> QuestionDocument:
        """Validate partial updates against the existing question and persist them."""
        existing = await self.get_question(question_id)

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            raise QuestionValidationError("At least one field must be provided for update.")

        if "question" in updates:
            updates["question"] = self._clean_question_text(updates["question"])

        if "options" in updates:
            updates["options"] = self._clean_options(updates["options"])

        effective_options = updates.get("options", existing.options)
        if "answer" in updates:
            updates["answer"] = self._validate_answer(updates["answer"], effective_options)
        elif "options" in updates:
            self._validate_answer(existing.answer, effective_options)

        if "category" in updates and updates["category"] is not None:
            updates["category"] = updates["category"].strip() or None

        updated = await self.repo.update(question_id, updates)
        if updated is None:
            raise QuestionNotFoundError(question_id)
        return updated

    async def delete_question(self, question_id: str) -> None:
        """Delete a Question by ObjectId string or raise QuestionNotFoundError."""
        self._validate_object_id(question_id)

        deleted = await self.repo.delete(question_id)
        if not deleted:
            raise QuestionNotFoundError(question_id)


    async def get_question(self, question_id: str) -> QuestionDocument:
        """Retrieve a Question by ObjectId string or raise QuestionNotFoundError."""
        self._validate_object_id(question_id)

        question = await self.repo.get_by_id(question_id)
        if question is None:
            raise QuestionNotFoundError(question_id)
        return question

    async def list_questions(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[QuestionDocument], int]:
        """Return paginated questions and total document count."""
        if skip < 0:
            raise QuestionValidationError("skip must be greater than or equal to 0.")
        if limit < 1 or limit > 100:
            raise QuestionValidationError("limit must be between 1 and 100.")

        items = await self.repo.list_questions(skip=skip, limit=limit)
        total = await self.repo.count_questions()
        return items, total

    async def update_question(
        self,
        question_id: str,
        payload: QuestionUpdate,
    ) -> QuestionDocument:
        """Validate partial updates against the existing question and persist them."""
        existing = await self.get_question(question_id)

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            raise QuestionValidationError("At least one field must be provided for update.")

        if "question" in updates:
            updates["question"] = self._clean_question_text(updates["question"])

        if "options" in updates:
            updates["options"] = self._clean_options(updates["options"])

        effective_options = updates.get("options", existing.options)
        if "answer" in updates:
            updates["answer"] = self._validate_answer(updates["answer"], effective_options)
        elif "options" in updates:
            self._validate_answer(existing.answer, effective_options)

        if "category" in updates and updates["category"] is not None:
            updates["category"] = updates["category"].strip() or None

        updated = await self.repo.update(question_id, updates)
        if updated is None:
            raise QuestionNotFoundError(question_id)
        return updated

    async def delete_question(self, question_id: str) -> None:
        """Delete a Question by ObjectId string or raise QuestionNotFoundError."""
        self._validate_object_id(question_id)

        deleted = await self.repo.delete(question_id)
        if not deleted:
            raise QuestionNotFoundError(question_id)