"""Editing a web project's planned user flows (Step 9.25, ADR-0070)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.planning.schema import MAX_UI_FLOWS, UiFlow


class FlowsUpdateRequest(BaseModel):
    """A web project's planned user flows, replaced as a whole."""

    model_config = ConfigDict(extra="forbid")

    flows: Annotated[list[UiFlow], Field(max_length=MAX_UI_FLOWS)]
    revision: int = Field(ge=1)
