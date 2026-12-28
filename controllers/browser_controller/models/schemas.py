# Modified by Open Frontiers in 2026. See the top of README.md for what changed.
"""
Pydantic models for browser use request validation and response schemas.
"""

from typing import Annotated, List, Optional, Union

from pydantic import BaseModel, Field, StrictBool, StrictStr


class URLRequest(BaseModel):
    url: str
    session_id: str


class SessionInitiateRequest(BaseModel):
    browser_args: Optional[List[str]] = None


class SessionResponse(BaseModel):
    session_id: str


class ElementRequest(BaseModel):
    session_id: str
    index: int


class ClickRequest(ElementRequest):
    # A button's or link's text is looked up on the page, and only used if it fits one.
    index: Union[int, Annotated[str, Field(min_length=1, max_length=200)]]
    # Refuse a form that was sent before and then opened again.
    send_once: bool = False


class InputTextRequest(BaseModel):
    session_id: str
    index: int
    text: str


class ScrollRequest(BaseModel):
    session_id: str
    x: Optional[int] = 0
    y: Optional[int] = 500


class StateRequest(BaseModel):
    session_id: str


class ScrollToTextRequest(BaseModel):
    session_id: str
    text: str


class DownloadStatusRequest(BaseModel):
    session_id: str
    download_id: str


class SelectDropdownOptionRequest(BaseModel):
    session_id: str
    index: int
    option_index: str


class FormFieldValue(BaseModel):
    # A name is looked up on the page, and only used if it fits one field.
    index: Union[int, Annotated[str, Field(min_length=1, max_length=200)]]
    value: Union[StrictBool, StrictStr, List[StrictStr]]


class FillFormRequest(BaseModel):
    session_id: str
    fields: List[FormFieldValue] = Field(min_length=1, max_length=100)


class NewTabRequest(BaseModel):
    session_id: str
    url: Optional[str] = None


class SwitchTabRequest(BaseModel):
    session_id: str
    target_id: str


class CloseTabRequest(BaseModel):
    session_id: str
    target_id: str


class BrowserOpsResult(BaseModel):
    output: str = ""
    error: Optional[str] = None
    screenshot: Optional[str] = None

    def __str__(self):
        return f"Error: {self.error}" if self.error else self.output
