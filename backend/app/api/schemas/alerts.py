from pydantic import BaseModel

class AcknowledgeAlertSchema(BaseModel):
    acknowledged_by: str = "operator"