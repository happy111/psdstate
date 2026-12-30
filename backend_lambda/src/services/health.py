from ..core.config import Settings

from ..repository.health import (
    HealthRepository,
)

from ..schemas.health import (
    AgentHealth,
    AgentsHealth,
    ExtractionHealth,
    StorageHealth,
    ModelsHealth,
    HealthResponse,
)


class HealthService:

    def __init__(
        self,
        settings: Settings,
        repository: HealthRepository,
    ):
        self.settings = settings
        self.repository = repository

    def get_health(
        self,
        deep: bool = False,
    ) -> HealthResponse:

        ok = True
        storage_error = None

        if deep:

            dynamodb_healthy = (
                self.repository.check_dynamodb()
            )

            if not dynamodb_healthy:
                ok = False
                storage_error = (
                    "DynamoDB read check failed."
                )

        return HealthResponse(
            ok=ok,

            agents=AgentsHealth(
                behavior_gap=AgentHealth(),
                five_whys=AgentHealth(),
                red_team=AgentHealth(),
            ),

            extraction=ExtractionHealth(
                reason="Not checked",
            ),

            storage=StorageHealth(
                bucket=self.settings.s3_bucket_name,
                error=storage_error,
            ),

            models=ModelsHealth(),
        )