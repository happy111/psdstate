
import os

from mangum import Mangum

from app import app
from src.core.config import Settings, get_settings


def validate_lambda_settings(
    settings: Settings,
) -> None:

    if (
        settings.environment == "local"
        or settings.auth_mode != "entra"
    ):
        raise RuntimeError(
            "Deployed Lambda requires a non-local "
            "environment and Entra authentication."
        )


settings = get_settings()

if os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
    validate_lambda_settings(settings)


handler = Mangum(
    app,
    lifespan="off",
    api_gateway_base_path=None,
)
