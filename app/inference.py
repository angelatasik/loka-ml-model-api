"""Run the ML model and capture the outcome of each invocation."""

import logging
from datetime import UTC, datetime
from time import perf_counter

from app.ml_model import super_chat_gpt_like_model
from app.models import ModelCall

logger = logging.getLogger(__name__)


def run_model_call(user_id: str, prompt: str) -> ModelCall:
    """Run the model once and return a record ready to save."""
    timestamp = datetime.now(UTC)
    start_time = perf_counter()

    try:
        response = super_chat_gpt_like_model(prompt)
    except Exception:
        duration = perf_counter() - start_time
        logger.exception("ML model execution failed")
        response = None
    else:
        duration = perf_counter() - start_time

    return ModelCall(
        user_id=user_id,
        timestamp=timestamp,
        prompt=prompt,
        response=response,
        duration=duration,
        status="failed" if response is None else "completed",
    )
