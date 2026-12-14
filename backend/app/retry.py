"""Short retries for a database that is waking up."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from typing import TypeVar

log = logging.getLogger(__name__)

T = TypeVar("T")

# A few seconds total. Neon free compute usually answers in under a second.
DB_RETRY_DELAYS: tuple[float, ...] = (0.0, 0.25, 0.5, 1.0, 1.5)


def call_with_retry(
    operation: Callable[[], T],
    *,
    delays: Sequence[float] = DB_RETRY_DELAYS,
    errors: tuple[type[BaseException], ...] = (Exception,),
    on_error: Callable[[], None] | None = None,
) -> T:
    """Run `operation` until it succeeds or the delays run out.

    `CancelledError` is a `BaseException`, so it is not swallowed.
    """
    last: BaseException | None = None
    for index, delay in enumerate(delays):
        if delay:
            time.sleep(delay)
        try:
            return operation()
        except errors as exc:
            last = exc
            if on_error is not None:
                on_error()
            if index == len(delays) - 1:
                raise
            log.warning("attempt %s failed (%s); retrying", index + 1, type(exc).__name__)
    if last is not None:
        raise last
    raise RuntimeError("retry delays were empty")
