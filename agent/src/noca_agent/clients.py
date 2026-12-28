# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
# Modified by Open Frontiers in 2026. See the top of README.md for what changed.

"""Concrete clients for the existing target services; no provisioning or retries."""

from __future__ import annotations

from pathlib import Path
import re
import ssl
from typing import Annotated, Any, Literal, TypedDict
from urllib.parse import quote, urlsplit

import httpx2
from pydantic import BeforeValidator, WithJsonSchema
from pydantic_ai import ModelRetry

from .config import Settings


def operation_finished(state: dict) -> bool:
    """A cancel acknowledgement is not a command-exit observation."""
    result = state.get("result")
    return (state.get("status") in {"completed", "failed"}
            and isinstance(result, dict) and type(result.get("return_code")) is int)


def tls_context(ca_file: Path | None) -> ssl.SSLContext:
    return ssl.create_default_context(cafile=str(ca_file) if ca_file else None)


def model_headers(url: str, model: str) -> dict[str, str]:
    host = urlsplit(url).hostname or ""
    return {"X-Model-Id": model} if host.rstrip(".").lower() == "inference.local" else {}


class ServiceError(Exception):
    def __init__(self, code: str, *, uncertain: bool = False):
        super().__init__(code)
        self.code = code
        self.uncertain = uncertain


def required(**values: Any) -> dict[str, Any]:
    missing = [
        key
        for key, value in values.items()
        if value is None or value == [] or (value == "" and key not in ("text", "content"))
    ]
    if missing:
        raise ModelRetry("Required arguments: " + ", ".join(missing))
    return values


def plain_value(value):
    """Take 5 as "5". A form field holds text, and models often send a number as a number."""
    if isinstance(value, list):
        return [plain_value(item) for item in value]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return value
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)


class FormField(TypedDict):
    # Models are told to give the number. A field's name is also taken, and the browser service looks it up.
    index: Annotated[int | str, WithJsonSchema({"type": "integer"})]
    value: Annotated[str | bool | list[str], BeforeValidator(plain_value)]


def plain_index(index):
    """Accept "[86]" and "86". Text that names no element counts as no index, and commands that need one say so."""
    if isinstance(index, str):
        number = index.replace('<|"|>', "").strip("'\"[] ")
        return int(number) if number.isdecimal() else None
    return index


def _plain_names(value):
    """Take the quotation marks out of names: {"'text'": "Ada"} is {"text": "Ada"}. <|"|> is one some models write as a token."""
    if isinstance(value, list):
        return [_plain_names(item) for item in value]
    if not isinstance(value, dict):
        return value
    plain = {str(name).replace('<|"|>', "").strip("'\"[] "): _plain_names(item) for name, item in value.items()}
    return plain if len(plain) == len(value) else value


def plain_fields(fields):
    """Accept the other ways small models write fields: {"5": "Ada"}, {"5": {"text": "Ada"}} and {"index": 5, "text": "Ada"}.

    Only when there is one way to read them. Anything else goes on to normal validation.
    """
    given, fields = fields, _plain_names(fields)
    if isinstance(fields, dict) and len(fields) == 1 and isinstance(inner := next(iter(fields.values())), list) and all(
            isinstance(field, dict) and "index" in field for field in inner):
        fields = inner  # {"text": [{"index": 5, "text": "Ada"}]}
    if isinstance(fields, dict) and set(fields) in ({"index", "value"}, {"index", "text"}):
        fields = [fields]  # One field, without the list around it.
    if isinstance(fields, dict) and set(fields) in ({"target_id", "text"}, {"target_id", "value"}) and plain_index(fields["target_id"]) is not None:
        return [{"index": plain_index(fields["target_id"]), "value": fields["text"] if "text" in fields else fields["value"]}]
    if isinstance(fields, dict) and len(fields) == 2 and len(called := set(fields) & {"id", "name"}) == 1 and set(fields) & {"text", "value"}:
        return [{"index": fields[called.pop()], "value": fields["text"] if "text" in fields else fields["value"]}]
    if isinstance(fields, dict) and fields:
        names = [str(name) for name in fields]
        if not any(re.fullmatch(r"\W*\d+\W*", name) and not name.isdecimal() or name in ("", "index", "id", "name", "text", "value") for name in names):
            # {"text": "Ada"} and {"value": "Ada"} hold one thing, so there is one way to read them.
            return [{"index": int(name) if name.isdecimal() else name, "value": next(iter(value.values())) if isinstance(value, dict) and set(value) in ({"text"}, {"value"}) else value}
                    for name, value in zip(names, fields.values())]
    if isinstance(fields, list):
        return [{"index": field["index"], "value": field["text"]} if isinstance(field, dict) and set(field) == {"index", "text"} else field
                for field in fields]
    return given


# One value that runs on into the next field: Wood'},'9':{'text':'5
_RUNS_ON = re.compile(r"""['"]\s*\}*\s*,\s*\{?\s*['"]?[\w\[\] -]{1,40}['"]\s*:\s*[\[{'"\d]""")


def whole_fields(fields):
    """Refuse a badly quoted answer, where one value has swallowed the fields after it. It would be typed into the form."""
    for field in fields or []:
        value = field["value"].replace('<|"|>', '"') if isinstance(field["value"], str) else ""
        if _RUNS_ON.search(value):
            raise ModelRetry(f"Nothing was filled: the value for field {field['index']} contains other fields. "
                             'Send fields as a list, each with its own index and value: [{"index": 5, "value": "Ada"}, {"index": 6, "value": "Bea"}].')
    return fields


class ServiceClients:
    """Caller owns lifetime across steps; close sessions explicitly at task end.

    Closing HTTP transports does not erase target sessions or cancel operations.
    This permits interruption and later revalidation without silent environment loss.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx2.AsyncBaseTransport | None = None,
        browser_session_id: str | None = None,
    ):
        self.settings = settings
        self.browser_session_id = browser_session_id
        self.operation_ids: set[str] = set()
        from .interaction import ComputerInteraction
        self.interaction = ComputerInteraction(self)
        headers = {}
        if settings.services.auth_token:
            headers[settings.services.auth_header] = (
                "Bearer " + settings.services.auth_token.get_secret_value()
            )
        self.http = httpx2.AsyncClient(
            headers=headers,
            verify=tls_context(settings.services.ca_file),
            timeout=settings.limits.request_timeout_seconds,
            follow_redirects=False,
            transport=transport,
        )
        self.parser_http = httpx2.AsyncClient(
            verify=tls_context(settings.parser.ca_file),
            timeout=settings.parser.timeout_seconds,
            follow_redirects=False,
            transport=transport,
        )

    async def __aenter__(self) -> ServiceClients:
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        try:
            await self.http.aclose()
        finally:
            await self.parser_http.aclose()

    async def request(
        self,
        service: str,
        method: str,
        route: str,
        *,
        data: dict | None = None,
        params: dict | None = None,
        mutating: bool = False,
        read_timeout: float | None = None,
        terminal_result: bool = False,
        interaction_errors: bool = False,
    ) -> dict:
        urls = {
            "computer": self.settings.services.computer_use_url,
            "browser": self.settings.services.browser_url,
            "terminal": self.settings.services.terminal_use_url,
        }
        url = urls[service]
        if not url:
            raise ServiceError("missing_service_url")
        try:
            options = {}
            if read_timeout is not None:
                options["timeout"] = httpx2.Timeout(
                    self.settings.limits.request_timeout_seconds, read=read_timeout
                )
            response = await self.http.request(
                method, url + route, json=data, params=params, **options
            )
        except httpx2.TimeoutException:
            raise ServiceError("service_timeout", uncertain=mutating) from None
        except httpx2.RequestError:
            raise ServiceError("service_transport_error", uncertain=mutating) from None
        if interaction_errors and 400 <= response.status_code < 500:
            try:
                rejected = response.json()
            except ValueError:
                rejected = None
            error = rejected.get("error") if isinstance(rejected, dict) else None
            if (isinstance(rejected, dict) and rejected.get("ok") is False
                    and isinstance(error, dict) and isinstance(error.get("code"), str)):
                # Canonical 4xx envelopes reject admission before dispatch. Auth,
                # policy and capacity failures are definite, but model retries
                # cannot repair them. Unknown rejections also fail without replay.
                code = error["code"]
                refresh = {
                    "state_not_found", "state_stale", "state_expired",
                    "wrong_service_instance", "root_not_found", "root_gone",
                    "target_gone", "visual_target_stale", "visual_geometry_changed",
                    "native_look_stale", "visual_target_occluded",
                    "visual_focus_precondition_failed", "target_ambiguous",
                }
                correct = {
                    "invalid_request", "invalid_target", "validation_error",
                    "mixed_expectation_placement", "continuation_mismatch",
                    "unsupported_capability",
                }
                if code in refresh | correct:
                    guidance = ("Obtain a fresh observation and reassess the target before acting."
                                if code in refresh else
                                "Correct the action arguments using the tool schema and service capabilities.")
                    raise ModelRetry(f"Computer Interaction rejected the request: {code}. {guidance}")
                raise ServiceError(f"service_http_{response.status_code}", uncertain=False)
        if not 200 <= response.status_code < 300:
            # A failed server response is not proof that a submitted action did not happen.
            raise ServiceError(f"service_http_{response.status_code}", uncertain=mutating) from None
        try:
            result = response.json()
        except ValueError:
            raise ServiceError("invalid_service_response", uncertain=mutating) from None
        if not isinstance(result, dict):
            raise ServiceError("invalid_service_response", uncertain=mutating)
        # A completed process can fail while the service request itself succeeded.
        # Keep stdout/stderr, exit code and timeout evidence for the executor.
        command_result = (terminal_result and type(result.get("success")) is bool
                          and "return_code" in result and "output" in result)
        if result.get("ok") is False or (not command_result and (
                result.get("success") is False or result.get("error") or result.get("status") == "error")):
            raise ServiceError("service_reported_failure", uncertain=mutating)
        return result

    async def observe_computer(self) -> dict:
        try:
            result = await self.interaction.computer("screenshot")
        except ModelRetry:
            # Background target checks have no model to receive a retry prompt.
            raise ServiceError("computer_observation_unavailable") from None
        return result["data"].get("state", {})

    async def parse_screenshot(self, image: str) -> dict:
        settings = self.settings.parser
        if not settings.enabled or not settings.base_url:
            raise ServiceError("parser_not_configured")
        headers = model_headers(settings.base_url, settings.model) or {
            "X-Model-Id": settings.model
        }
        if settings.api_key:
            headers["Authorization"] = "Bearer " + settings.api_key.get_secret_value()
        try:
            response = await self.parser_http.post(
                settings.base_url, json={"image": image}, headers=headers
            )
            response.raise_for_status()
            result = response.json()
        except (httpx2.HTTPError, ValueError):
            raise ServiceError("parser_failed") from None
        if not isinstance(result, dict):
            raise ServiceError("invalid_parser_response")
        return result

    async def browser(
        self,
        command: Literal[
            "init",
            "cleanup",
            "navigate",
            "back",
            "refresh",
            "content",
            "state",
            "click",
            "input",
            "fill_form",
            "scroll",
            "scroll_to_text",
            "dropdown_options",
            "select_dropdown",
            "new_tab",
            "switch_tab",
            "close_tab",
            "download_status",
            "download_progress",
            "downloads",
            "copy_text",
            "paste",
            "clipboard_read",
            "clipboard_clear",
        ],
        url: str | None = None,
        index: Annotated[int | None, BeforeValidator(plain_index)] = None,
        text: str | None = None,
        x: int = 0,
        y: int = 500,
        option_index: Annotated[str | None, BeforeValidator(lambda choice: str(choice) if type(choice) is int else choice)] = None,
        target_id: str | None = None,
        download_id: str | None = None,
        fields: Annotated[list[FormField] | None, BeforeValidator(plain_fields)] = None,
    ) -> dict:
        """Use the task's browser session. Retain download IDs and verify completion and paths.

        For a form with several fields use fill_form once, not input or select_dropdown per field. Give
        fields the index of each one from state and its value: text, an option's text, or true/false for
        a checkbox or radio button. It answers with what every field then holds and which fields of the form
        are still empty, with all their options. It does not press the form's button: when the task is to
        send the form, check the answer, then click that button once. A click answered with
        already_sent means the form went out earlier with the same details: never send it again.

        A download being started is not completion. State/content provide fresh page observations.
        """
        routes = {
            "navigate": (
                "/navigation/go_to_url",
                required(url=url) if command == "navigate" else {},
            ),
            "back": ("/navigation/go_back", {}),
            "refresh": ("/navigation/refresh", {}),
            "content": ("/state/get_page_content", {}),
            "state": ("/state/get_current_state", {}),
            "click": ("/interaction/click_element", {}),
            "input": ("/interaction/input_text", {}),
            "fill_form": ("/interaction/fill_form", {}),
            "scroll": ("/interaction/scroll", {"x": x, "y": y}),
            "scroll_to_text": ("/navigation/scroll_to_text", {}),
            "dropdown_options": ("/interaction/get_dropdown_options", {}),
            "select_dropdown": ("/interaction/select_dropdown_option", {}),
            "new_tab": ("/navigation/create_new_tab", {"url": url}),
            "switch_tab": ("/navigation/switch_tab", {}),
            "close_tab": ("/navigation/close_tab", {}),
            "download_status": ("/download/get_status", {}),
            "download_progress": ("/download/get_progress", {}),
            "downloads": ("/download/get_all", {}),
            "copy_text": ("/interaction/copy_element_text", {}),
            "paste": ("/interaction/paste_text", {}),
            "cleanup": ("/session/cleanup", {}),
        }
        if command not in routes and command not in ("init", "clipboard_read", "clipboard_clear"):
            raise ModelRetry("Unknown browser command")
        data = routes.get(command, ("", {}))[1].copy()
        if index is None and target_id and command in ("click", "input", "dropdown_options", "select_dropdown", "copy_text", "paste"):
            # state writes an element as [182], and small models also write "182". A tab's target_id has four characters,
            # so a bare number of that length stays a tab.
            if element := re.fullmatch(r"\[(\d+)\]|(\d{1,3}|\d{5,})", target_id.strip()):
                index, target_id = int(element[1] or element[2]), None
        if command in (
            "click",
            "input",
            "dropdown_options",
            "select_dropdown",
            "copy_text",
            "paste",
        ):
            if command == "click" and index is None:
                # Small models name the button: click with text or target_id "Submit". Tab and observation ids are no names.
                index = next((name.strip() for name in (text, target_id) if name and name.strip()
                              and not re.fullmatch(r"[0-9A-F]{4}|obs-\w+|\W*\d+\W*", name.strip())), None)
            data.update(required(index=index))
        if command == "click" and self.settings.forms.send_once:
            data["send_once"] = True
        if command == "fill_form":
            data.update(required(fields=whole_fields(fields) or None))
        if command in ("input", "scroll_to_text"):
            data.update(required(text=text))
        if command == "select_dropdown":
            data.update(required(option_index=option_index))
        if command in ("switch_tab", "close_tab"):
            data.update(required(target_id=target_id))
        if command in ("download_status", "download_progress"):
            data.update(required(download_id=download_id))
        if self.browser_session_id is None:
            if command == "cleanup":
                return {"session_id": None, "closed": True}
            result = await self.request(
                "browser",
                "POST",
                "/session/initiate",
                data={"browser_args": ["--enable-clipboard-read", "--enable-clipboard-write"]},
                mutating=True,
            )
            session = result.get("session_id")
            if not isinstance(session, str) or not session:
                raise ServiceError("missing_browser_session", uncertain=True)
            self.browser_session_id = session
        session = self.browser_session_id
        if command == "init":
            return {"session_id": session}
        if command in ("clipboard_read", "clipboard_clear"):
            result = await self.request(
                "browser",
                "GET" if command == "clipboard_read" else "DELETE",
                "/interaction/clipboard/" + quote(session, safe=""),
                mutating=command == "clipboard_clear",
            )
        else:
            data["session_id"] = session
            readonly = command in (
                "content",
                "state",
                "dropdown_options",
                "download_status",
                "download_progress",
                "downloads",
            )
            try:
                result = await self.request(
                    "browser", "POST", routes[command][0], data=data, mutating=not readonly
                )
            except ServiceError as error:
                # For commands on an element, the controller answers 404 or 422 before it acts.
                # A text search that finds nothing answers 500 and changes nothing either.
                refused = (error.code in ("service_http_404", "service_http_422")
                           and command in ("click", "input", "fill_form", "select_dropdown", "dropdown_options", "copy_text", "paste"))
                if refused or (command == "scroll_to_text" and error.code == "service_http_500"):
                    hint = {
                        "copy_text": "The element is missing or has no text. Use state to read a field's value.",
                        "select_dropdown": ("Either that is not one of its choices, or the element is not a dropdown menu. fill_form works for menus and "
                                            "radio buttons alike: give it the element's index and the text of the choice."),
                        "dropdown_options": ("The element is not a dropdown menu, or its index is old. For radio buttons use fill_form: "
                                             "give it the index and the text of the choice."),
                        "scroll_to_text": "The text was not found on the page.",
                    }.get(command, "The element is missing. Use state to get current indices.")
                    raise ModelRetry(f"{command} did nothing. {hint}") from None
                raise
        if command == "cleanup":
            self.browser_session_id = None
        return {"session_id": session, **result}

    async def terminal(
        self,
        command: Literal[
            "run",
            "run_async",
            "operation",
            "operations",
            "cancel",
            "output",
            "state",
            "get_cwd",
            "set_cwd",
            "read_file",
            "write_file",
            "exists",
            "is_directory",
        ],
        shell_command: str | None = None,
        timeout: float = 300,
        working_directory: str | None = None,
        operation_id: str | None = None,
        path: str | None = None,
        content: str | None = None,
        encoding: str = "utf-8",
    ) -> dict:
        """Operate the target terminal. Preserve return_code, operation_id, and working_directory.

        Poll asynchronous operations to completion. Output/state are service-wide observations,
        not proof that a particular operation succeeded. Paths belong to the target OS.
        """
        if command in ("run", "run_async"):
            if timeout <= 0:
                raise ModelRetry("timeout must be positive")
            data = required(command=shell_command)
            data.update(timeout=timeout, working_directory=working_directory)
            result = await self.request(
                "terminal",
                "POST",
                "/command/" + ("execute" if command == "run" else "execute-async"),
                data=data,
                mutating=True,
                terminal_result=command == "run",
                read_timeout=(
                    timeout + self.settings.limits.request_timeout_seconds
                    if command == "run"
                    else None
                ),
            )
            if command == "run_async":
                op = result.get("operation_id")
                if not isinstance(op, str) or not op:
                    raise ServiceError("missing_operation_id", uncertain=True)
                self.operation_ids.add(op)
            return result
        if command in ("operation", "cancel"):
            required(operation_id=operation_id)
            result = await self.request(
                "terminal",
                "GET" if command == "operation" else "DELETE",
                "/operation/" + quote(operation_id, safe=""),
                mutating=command == "cancel",
            )
            if command == "operation" and operation_finished(result):
                self.operation_ids.discard(operation_id)
            return result
        if command == "operations":
            return await self.request("terminal", "GET", "/operation/")
        if command in ("output", "state"):
            return await self.request("terminal", "POST", "/operation/" + command)
        if command in ("get_cwd", "set_cwd"):
            return await self.request(
                "terminal",
                "GET" if command == "get_cwd" else "POST",
                "/command/working-directory",
                params=required(path=working_directory) if command == "set_cwd" else None,
                mutating=command == "set_cwd",
            )
        if command in ("read_file", "write_file", "exists", "is_directory"):
            data = required(path=path)
            if command in ("read_file", "write_file"):
                data["encoding"] = encoding
            if command == "write_file":
                if content is None:
                    raise ModelRetry("content is required")
                data["content"] = content
            route = {
                "read_file": "read",
                "write_file": "write",
                "exists": "exists",
                "is_directory": "is-directory",
            }[command]
            return await self.request(
                "terminal", "POST", "/file/" + route, data=data, mutating=command == "write_file"
            )
        raise ModelRetry("Unknown terminal command")
