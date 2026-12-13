"""Business rules for playing the quiz game."""

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.game import (
    STATUS_FINISHED,
    STATUS_IN_PROGRESS,
    GameQuestion,
    GameSessionDocument,
)
from app.repositories.game_repo import GameRepository
from app.repositories.question_repo import QuestionRepository
from app.repositories.user_repo import UserRepository
from app.schemas.game import (
    AnswerRequest,
    AnswerResult,
    CategoryRead,
    GameQuestionRead,
    GameSessionRead,
    GameStartRequest,
    GameSummary,
    LeaderboardEntry,
    PlayerStats,
)


class GameError(Exception):
    """Base class for game errors."""


class GameNotFoundError(GameError):
    """Raised when a game session does not exist (or belongs to another user)."""


class GameValidationError(GameError):
    """Raised for invalid input, e.g. unknown option or bad id."""


class GameConflictError(GameError):
    """Raised when the action conflicts with game state (already answered/finished)."""


def _accuracy(correct: int, answered: int) -> float:
    return round(correct * 100 / answered, 2) if answered else 0.0


def _mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    visible = local[:2] if len(local) > 2 else local[:1]
    return f"{visible}***@{domain}"


class GameService:
    """Coordinates game sessions, scoring and leaderboards."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.games = GameRepository(db)
        self.questions = QuestionRepository(db)
        self.users = UserRepository(db)

    # ---------- mapping helpers ----------

    @staticmethod
    def to_session_read(session: GameSessionDocument) -> GameSessionRead:
        """Hide correct answers for questions the player has not answered yet."""
        return GameSessionRead(
            id=session.id,
            category=session.category,
            status=session.status,
            score=session.score,
            answered_count=session.answered_count,
            total_questions=session.total_questions,
            created_at=session.created_at,
            finished_at=session.finished_at,
            questions=[
                GameQuestionRead(
                    question_id=q.question_id,
                    question=q.question,
                    options=q.options,
                    selected_option=q.selected_option,
                    is_correct=q.is_correct,
                    correct_answer=(
                        q.answer
                        if q.selected_option is not None or session.status == STATUS_FINISHED
                        else None
                    ),
                )
                for q in session.questions
            ],
        )

    @staticmethod
    def to_summary(session: GameSessionDocument) -> GameSummary:
        return GameSummary(
            id=session.id,
            category=session.category,
            status=session.status,
            score=session.score,
            answered_count=session.answered_count,
            total_questions=session.total_questions,
            accuracy=_accuracy(session.score, session.answered_count),
            created_at=session.created_at,
            finished_at=session.finished_at,
        )

    # ---------- use cases ----------

    async def list_categories(self) -> List[CategoryRead]:
        rows = await self.questions.list_categories()
        return [CategoryRead(**row) for row in rows]

    async def start_game(self, user_id: str, payload: GameStartRequest) -> GameSessionDocument:
        """Pick random questions and create a new session."""
        category = payload.category.strip() if payload.category else None
        picked = await self.questions.sample_questions(count=payload.count, category=category or None)
        if not picked:
            where = f" in category '{category}'" if category else ""
            raise GameNotFoundError(f"No questions available{where}.")
        snapshot = [
            GameQuestion(
                question_id=q.id,
                question=q.question,
                options=q.options,
                answer=q.answer,
            )
            for q in picked
        ]
        return await self.games.create(user_id=user_id, category=category, questions=snapshot)

    async def get_game(self, user_id: str, game_id: str) -> GameSessionDocument:
        if not ObjectId.is_valid(game_id):
            raise GameValidationError(f"Invalid game id '{game_id}'.")
        session = await self.games.get_for_user(game_id, user_id)
        if session is None:
            raise GameNotFoundError(f"Game with id {game_id} was not found.")
        return session

    async def answer(self, user_id: str, game_id: str, payload: AnswerRequest) -> AnswerResult:
        """Record an answer for one question and update the score."""
        session = await self.get_game(user_id, game_id)
        if session.status != STATUS_IN_PROGRESS:
            raise GameConflictError("This game is already finished.")

        question = next(
            (q for q in session.questions if q.question_id == payload.question_id), None
        )
        if question is None:
            raise GameNotFoundError("This question is not part of the game.")
        if question.selected_option is not None:
            raise GameConflictError("This question has already been answered.")

        selected = payload.selected_option.strip()
        if selected not in question.options:
            raise GameValidationError("Selected option is not one of the question's options.")

        expected_count = session.answered_count
        question.selected_option = selected
        question.is_correct = selected == question.answer
        session.answered_count += 1
        if question.is_correct:
            session.score += 1
        if session.answered_count >= session.total_questions:
            session.status = STATUS_FINISHED
            session.finished_at = datetime.now(timezone.utc)

        saved = await self.games.save_progress(session, expected_answered_count=expected_count)
        if saved is None:
            raise GameConflictError("Game was updated concurrently, please retry.")

        return AnswerResult(
            question_id=question.question_id,
            selected_option=selected,
            is_correct=bool(question.is_correct),
            correct_answer=question.answer,
            score=saved.score,
            answered_count=saved.answered_count,
            total_questions=saved.total_questions,
            game_status=saved.status,
        )

    async def finish(self, user_id: str, game_id: str) -> GameSessionDocument:
        """End a game early; unanswered questions count as wrong."""
        session = await self.get_game(user_id, game_id)
        if session.status == STATUS_FINISHED:
            raise GameConflictError("This game is already finished.")
        expected_count = session.answered_count
        session.status = STATUS_FINISHED
        session.finished_at = datetime.now(timezone.utc)
        saved = await self.games.save_progress(session, expected_answered_count=expected_count)
        if saved is None:
            raise GameConflictError("Game was updated concurrently, please retry.")
        return saved

    async def history(
        self, user_id: str, *, skip: int, limit: int
    ) -> Tuple[List[GameSessionDocument], int]:
        items = await self.games.list_for_user(user_id, skip=skip, limit=limit)
        total = await self.games.count_for_user(user_id)
        return items, total

    async def leaderboard(self, *, limit: int) -> List[LeaderboardEntry]:
        rows = await self.games.leaderboard(limit=limit)
        entries: List[LeaderboardEntry] = []
        for rank, row in enumerate(rows, start=1):
            user = await self.users.get_by_id(row["_id"])
            entries.append(
                LeaderboardEntry(
                    rank=rank,
                    user_id=row["_id"],
                    player=_mask_email(user.email) if user else "deleted user",
                    total_score=row["total_score"],
                    best_score=row["best_score"],
                    games_played=row["games_played"],
                )
            )
        return entries

    async def stats(self, user_id: str) -> PlayerStats:
        row: Optional[dict] = await self.games.stats_for_user(user_id)
        if row is None:
            return PlayerStats(
                games_played=0, total_score=0, best_score=0, total_answered=0, accuracy=0.0
            )
        return PlayerStats(
            games_played=row["games_played"],
            total_score=row["total_score"],
            best_score=row["best_score"],
            total_answered=row["total_answered"],
            accuracy=_accuracy(row["total_score"], row["total_answered"]),
        )
