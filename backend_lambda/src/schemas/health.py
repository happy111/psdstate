from pydantic import BaseModel


class AgentHealth(BaseModel):
    reachable: bool | None = None


class AgentsHealth(BaseModel):
    behavior_gap: AgentHealth
    five_whys: AgentHealth
    red_team: AgentHealth


class ExtractionHealth(BaseModel):
    available: bool | None = None
    mode: str | None = None
    reason: str | None = None
    component: str | None = None
    gateway_url: str | None = None


class StorageHealth(BaseModel):
    bucket: str | None = None
    prefix: str | None = None
    writable: bool | None = None
    error: str | None = None


class ModelsHealth(BaseModel):
    behavior_gap: str | None = None
    five_whys: str | None = None
    red_team: str | None = None


class HealthResponse(BaseModel):
    ok: bool
    agents: AgentsHealth
    extraction: ExtractionHealth
    storage: StorageHealth
    models: ModelsHealth