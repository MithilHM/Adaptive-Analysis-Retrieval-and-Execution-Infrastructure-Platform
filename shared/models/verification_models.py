from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict

class VerificationResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    
    query_id: UUID
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    source_agreement: float = Field(..., ge=0.0, le=1.0)
    contradiction_detected: bool = False
    retry_triggered: bool = False
    citations: list[str] = Field(default_factory=list)
