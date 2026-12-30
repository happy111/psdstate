
from typing import Any


class FlowError(Exception):
    """Represent an expected workflow error."""

    def __init__(
        self,
        status_code: int,
        message: str,
        missing: list[str] | None = None,
    ) -> None:

        super().__init__(message)

        self.status_code = status_code
        self.message = message
        self.missing = missing

    @property
    def detail(self) -> str | dict[str, Any]:

        if self.missing is not None:

            return {
                "message": self.message,
                "missing": self.missing,
            }

        return self.message
