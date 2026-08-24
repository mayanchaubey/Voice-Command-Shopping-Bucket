"""
models.py

Pydantic models defining the API request/response contracts.
Kept separate from main.py so the schema is easy to scan and reuse
across endpoints.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# /command
# ---------------------------------------------------------------------------

class CommandRequest(BaseModel):
    text: str = Field(..., description="Raw recognized speech text, e.g. 'Add 2 bottles of milk'")


class CommandResponse(BaseModel):
    intent: str
    item: Optional[str] = None
    quantity: Optional[int] = None
    unit: Optional[str] = None
    category: Optional[str] = None
    message: str
    success: bool = True
    # Populated only for SEARCH intent.
    results: Optional[list["ProductResult"]] = None
    # Populated only after CLEAR / on list-affecting ops, useful for the
    # frontend to refresh without a second round trip. Optional by design
    # so the contract stays simple for intents that don't need it.


# ---------------------------------------------------------------------------
# /items
# ---------------------------------------------------------------------------

class ShoppingItem(BaseModel):
    id: int
    item: str
    quantity: int
    unit: Optional[str] = None
    category: str
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# /suggestions
# ---------------------------------------------------------------------------

class Suggestion(BaseModel):
    item: str
    reason: str
    purchase_count: int


# ---------------------------------------------------------------------------
# /search
# ---------------------------------------------------------------------------

class ProductResult(BaseModel):
    name: str
    brand: str
    price: float
    category: str


CommandResponse.model_rebuild()