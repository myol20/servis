import uuid

from pydantic import BaseModel


class ChronicFault(BaseModel):
    """A published knowledge base fault already encountered in a past record."""

    fault_id: uuid.UUID
    title: str
    note: str
    is_synthetic: bool
