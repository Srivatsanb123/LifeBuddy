"""Prompts for LifeBuddy agent."""

from pathlib import Path


def get_rerank_prompt() -> str:
    """Get rerank prompt."""
    prompt_path = Path(__file__).parent / "rerank_prompt.md"
    return prompt_path.read_text(encoding="utf-8")


def get_answer_prompt() -> str:
    """Get answer generation prompt."""
    prompt_path = Path(__file__).parent / "answer_prompt.md"
    return prompt_path.read_text(encoding="utf-8")


def get_validation_prompt() -> str:
    """Get validation prompt."""
    prompt_path = Path(__file__).parent / "validation_prompt.md"
    return prompt_path.read_text(encoding="utf-8")


def get_summarization_prompt() -> str:
    """Get summarization prompt."""
    prompt_path = Path(__file__).parent / "summarization_prompt.md"
    return prompt_path.read_text(encoding="utf-8")


__all__ = ["get_rerank_prompt", "get_answer_prompt", "get_validation_prompt", "get_summarization_prompt"]
