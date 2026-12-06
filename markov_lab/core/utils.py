from __future__ import annotations

import functools
import logging
import time
from typing import Any, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])


def logged(logger_name: str = "markov_lab") -> Callable[[F], F]:
    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            log = logging.getLogger(logger_name)
            started = time.perf_counter()
            try:
                result = func(*args, **kwargs)
            except Exception:
                log.exception("Ошибка в %s", func.__qualname__)
                raise
            elapsed = (time.perf_counter() - started) * 1000
            log.debug("%s выполнена за %.2f мс", func.__qualname__, elapsed)
            return result

        return wrapper  # type: ignore[return-value]

    return decorator
