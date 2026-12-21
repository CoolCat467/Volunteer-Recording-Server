"""Volunteer Recording Webserver - Webserver to help keep track of volunteer hours.

Copyright (C) 2026  CoolCat467

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

from __future__ import annotations

__title__ = "Volunteer Recording Webserver"
__author__ = "CoolCat467"
__version__ = "1.0.0"
__license__ = "GNU General Public License Version 3"


import argparse
import csv
import datetime as dt
import re
import tomllib
import traceback
from calendar import monthrange
from collections.abc import (
    AsyncIterator,
    Coroutine,
    Generator,
    Iterable,
    Sequence,
)
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from functools import partial, wraps
from io import StringIO
from math import ceil
from os import getenv
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Final,
    TypedDict,
    Unpack,
)
from urllib.parse import urlencode
from uuid import UUID, uuid4

import platformdirs
import trio
from dotenv import load_dotenv
from hypercorn.config import Config
from hypercorn.trio import serve
from quart import Response, request
from quart.templating import stream_template
from quart_auth import (
    AuthUser,
    QuartAuth,
    Unauthorized,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from quart_trio import QuartTrio
from werkzeug.routing import BaseConverter, ValidationError

from volunteer_recording import database_bridge
from volunteer_recording.elapsed import combine_end
from volunteer_recording.serializable import Serializable
from volunteer_recording.server_utils import (
    find_ip,
    get_exception_page,
    pretty_exception,
    pretty_exception_ignore_bases,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from werkzeug import Response as WerkzeugResponse


FILE_TITLE: Final = __title__.lower().replace(" ", "-").replace("-", "_")
CONFIG_PATH: Final = trio.Path(
    platformdirs.user_config_path(FILE_TITLE, __author__),
)
DATA_PATH: Final = trio.Path(
    platformdirs.user_data_path(FILE_TITLE, __author__),
)
CACHE_PATH: Final = trio.Path(
    platformdirs.user_cache_path(FILE_TITLE, __author__),
)
MAIN_CONFIG: Final = CONFIG_PATH / "config.toml"
USER_DATA: Final = DATA_PATH / "user.json"
CALENDAR_DATA: Final = DATA_PATH / "calendar.json"
PASSWORD_DATA: Final = DATA_PATH / "password.json"
CATEGORY_DATA: Final = DATA_PATH / "category.json"

load_dotenv()
PEPPER: Final = getenv("COOKIE_SECRET", "")

PASSWORD_REGEX_STR: Final = r"(?=.*[a-z])(?=.*[A-Z])(?=.*[^A-Za-z0-9\s]).{12,}"  # noqa: S105
PASSWORD_REGEX: Final = re.compile(PASSWORD_REGEX_STR)


class DateConverter(BaseConverter):
    """Converter for datetime.date parameters."""

    __slots__ = ()

    regex = r"\d{4}-\d{2}-\d{2}"

    def to_python(self, value: str) -> dt.date:
        """Convert given value to Python object or raise ValidationError."""
        try:
            return dt.date.fromisoformat(value)
        except ValueError as exc:
            # Invalid calendar dates (such as 2025-02-30) won't match.
            raise ValidationError() from exc

    def to_url(self, value: dt.date) -> str:
        """Return given value as string."""
        return value.isoformat()


def datetime_now_tomorrow() -> dt.datetime:
    """Return datetime of one day from now."""
    return dt.datetime.now() + dt.timedelta(days=1)


@dataclass(slots=True, frozen=True)
class Session:
    """Session data."""

    user_id: int
    expires: dt.datetime = field(default_factory=datetime_now_tomorrow)


@dataclass(slots=True, frozen=True)
class SessionDatabase:
    """Session database."""

    sessions: dict[UUID, Session] = field(default_factory=dict)

    def add_session(self, session: Session) -> UUID:
        """Return UUID of new session after adding it to the database."""
        uuid = uuid4()
        self.sessions[uuid] = session
        return uuid

    def create_session(self, user_id: int) -> UUID:
        """Return UUID of new session for given user id."""
        session = Session(user_id)
        return self.add_session(session)

    def find_session_uuid(self, uuid: UUID) -> Session | None:
        """Return session from uuid or return None on failure."""
        return self.sessions.get(uuid)

    def find_session_user_id(
        self,
        user_id: int,
    ) -> tuple[UUID, Session] | None:
        """Return session from user id or None on failure."""
        for uuid, session in self.sessions.items():
            if session.user_id == user_id:
                return uuid, session
        return None

    def revoke_session(self, uuid: UUID) -> None:
        """Revoke a given session."""
        del self.sessions[uuid]


@dataclass
class UnresolvedStampsCache:
    """Getting all unresolved stamps is potentially computationally expensive, so cache them."""

    events: dict[
        database_bridge.StampType,
        list[tuple[int, dt.date]],
    ] = field(default_factory=dict)

    def add_event(
        self,
        user_id: int,
        event: tuple[dt.date, database_bridge.StampType],
    ) -> None:
        """Add event from adding a timestamp."""
        date, stamp = event
        self.events.setdefault(stamp, []).append((user_id, date))

    def get_unresolved_count(self) -> tuple[int, int]:
        """Return tuple of unresolved check-ins and checkouts."""
        event_counts: dict[database_bridge.StampType, int] = {}
        for event_type, events in self.events.items():
            event_counts[event_type] = len(events)
        return (
            event_counts.get(database_bridge.StampType.AUTO_CHECK_IN, 0),
            event_counts.get(database_bridge.StampType.AUTO_CHECKOUT, 0),
        )

    def get_unresolved_events(
        self,
        stamp_type: database_bridge.StampType,
    ) -> Iterable[tuple[int, dt.date]]:
        """Return a list of unresolved (user_id, date) tuples."""
        return self.events.get(stamp_type, ())

    def resolve_event(
        self,
        stamp_type: database_bridge.StampType,
        user_id: int,
        date: dt.date,
    ) -> None:
        """Resolve an event."""
        events = self.events.get(stamp_type)
        if not events:
            return

        for index, (event_user_id, event_date) in enumerate(events):
            if user_id != event_user_id:
                continue
            if date != event_date:
                continue
            del events[index]
            break


class AppData(TypedDict):
    """Global shared application data."""

    user: database_bridge.UserDatabase
    calendar: database_bridge.CalendarDatabase
    password: database_bridge.PasswordDatabase
    category: database_bridge.CategoryDatabase
    session: SessionDatabase
    unresolved_cache: UnresolvedStampsCache


app: Final = QuartTrio(  # pylint: disable=invalid-name
    __name__,
    static_folder="static",
    template_folder="templates",
)
app.url_map.converters["date"] = DateConverter
QuartAuth(app)
APP_DATA = AppData(
    user=database_bridge.UserDatabase(USER_DATA),
    calendar=database_bridge.CalendarDatabase(CALENDAR_DATA),
    password=database_bridge.PasswordDatabase(PASSWORD_DATA, PEPPER),
    category=database_bridge.CategoryDatabase(CATEGORY_DATA),
    session=SessionDatabase(),
    unresolved_cache=UnresolvedStampsCache(),
)


@app.get("/")
async def root_get() -> AsyncIterator[str]:
    """Handle main page GET request."""
    return await stream_template(
        "root.html.jinja",
    )


@app.get("/about")
async def handle_about_get() -> AsyncIterator[str]:
    """Handle about page GET request."""
    return await stream_template(
        "about.html.jinja",
    )


class SelectUserType(Enum):
    """Select user type."""

    CHECK_IN = "/check-in"
    CHECKOUT = "/checkout"
    ADMIN_LOGIN = "/admin-login"


def get_select_type_from_full_path(
    full_path: str,
) -> SelectUserType:
    """Return select user type from endpoint name."""
    parts = full_path.removeprefix("/").removesuffix("?").split("/", 1)
    return SelectUserType(f"/{parts[0]}")


@app.get(SelectUserType.CHECK_IN.value, endpoint="check_in_get")
@app.get(SelectUserType.CHECKOUT.value, endpoint="checkout_get")
@pretty_exception
async def phone_input_get() -> AsyncIterator[str]:
    """Render the phone input page."""
    return await stream_template("phone_input.html.jinja")


@app.get(SelectUserType.ADMIN_LOGIN.value)
@pretty_exception
async def admin_login_get() -> AsyncIterator[str] | WerkzeugResponse:
    """Handle admin login GET request."""
    # If user session is still valid, jump straight to admin page.
    if get_user_id_from_session_or_none() is not None:
        return app.redirect("/admin")
    return await stream_template("phone_input.html.jinja")


@app.post(SelectUserType.CHECK_IN.value, endpoint="check_in_post")
@app.post(SelectUserType.CHECKOUT.value, endpoint="checkout_post")
@app.post(SelectUserType.ADMIN_LOGIN.value, endpoint="admin_login_post")
@pretty_exception
async def phone_input_post() -> (
    tuple[AsyncIterator[str], int] | WerkzeugResponse
):
    """Handle phone digits POST request."""
    multi_dict = await request.form
    form = multi_dict.to_dict()

    code = form.get("code")

    source_page = request.full_path.removesuffix("?")

    errors = []
    if not code:
        errors.append("Missing <code>code</code> field.")
    if not isinstance(code, str):
        errors.append("<code>code</code> field type must be a string.")
    elif len(code) != 4:
        errors.append(
            "<code>code</code> field must be exactly 4 characters long.",
        )
    elif not code.isdecimal():
        errors.append("<code>code</code> field value must be a decimal.")
    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=source_page,
        )

    assert isinstance(code, str)

    numeric_code = int(code)
    params = urlencode({"code": f"{numeric_code:04}"})
    return app.redirect(f"{source_page}/select-user?{params}")


def iterable_has_values[T](iterable: Iterable[T]) -> tuple[bool, Iterable[T]]:
    """Return tuple of boolean of if iterator has at least one value and the iterator."""
    iterator = iter(iterable)
    try:
        first = next(iterator)
    except StopIteration:
        return False, iterator

    def generator() -> Generator[T]:
        yield first
        yield from iterator

    return True, generator()


@app.get(
    f"{SelectUserType.CHECK_IN.value}/select-user",
    endpoint="check_in_select_user_get",
)
@app.get(
    f"{SelectUserType.CHECKOUT.value}/select-user",
    endpoint="checkout_select_user_get",
)
@app.get(
    f"{SelectUserType.ADMIN_LOGIN.value}/select-user",
    endpoint="admin_login_select_user_get",
)
@pretty_exception
async def select_user_get() -> (
    tuple[AsyncIterator[str], int] | AsyncIterator[str]
):
    """Handle select user GET request."""
    user_db = APP_DATA["user"]

    args = request.args.to_dict()

    code = args.get("code")

    select_type = get_select_type_from_full_path(request.full_path)
    return_link = select_type.value

    errors = []
    if not code:
        errors.append("Missing <code>code</code> argument.")
    elif len(code) != 4:
        errors.append(
            "<code>code</code> argument must be exactly 4 characters long.",
        )
    elif not code.isdecimal():
        errors.append("<code>code</code> argument value must be a decimal.")
    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=return_link,
        )

    assert code is not None

    numeric_code = int(code)

    is_admin = select_type == SelectUserType.ADMIN_LOGIN

    create_new_user_link: str | None = None

    # Get user from code
    if is_admin:
        user_records = user_db.yield_admin_records_from_code(
            code=numeric_code,
        )
    else:
        user_records = user_db.yield_records_from_code(code=numeric_code)

        is_check_in = select_type == SelectUserType.CHECK_IN

        endpoint = (
            "check_in_create_user_get"
            if is_check_in
            else "checkout_create_user_get"
        )
        create_new_user_link = app.url_for(endpoint, code=f"{numeric_code:04}")

    records_exist, records_gen = iterable_has_values(user_records)

    return await stream_template(
        "select_user.html.jinja",
        records_exist=records_exist,
        user_records=records_gen,
        return_link=return_link,
        create_new_user_link=create_new_user_link,
    )


@app.post(
    f"{SelectUserType.CHECK_IN.value}/select-user",
    endpoint="check_in_select_user_post",
)
@app.post(
    f"{SelectUserType.CHECKOUT.value}/select-user",
    endpoint="checkout_select_user_post",
)
@app.post(
    f"{SelectUserType.ADMIN_LOGIN.value}/select-user",
    endpoint="admin_login_select_user_post",
)
@pretty_exception
async def select_user_post() -> (
    tuple[AsyncIterator[str], int] | WerkzeugResponse
):
    """Handle select user POST request."""
    multi_dict = await request.form

    user_id = multi_dict.get("user_id")

    select_type = get_select_type_from_full_path(request.full_path)
    source_page = select_type.value

    errors = []
    if not isinstance(user_id, str):
        errors.append("<code>user_id</code> field type must be a string.")
    elif not user_id.isdecimal():
        errors.append(
            "<code>user_id</code> field value must be a decimal.",
        )
    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    assert user_id is not None
    numeric_user_id = int(user_id)

    return app.redirect(f"{source_page}/user/{numeric_user_id}")


@app.get(
    f"{SelectUserType.CHECK_IN.value}/create-user",
    endpoint="check_in_create_user_get",
)
@app.get(
    f"{SelectUserType.CHECKOUT.value}/create-user",
    endpoint="checkout_create_user_get",
)
@pretty_exception
async def create_user_get() -> (
    tuple[AsyncIterator[str], int] | AsyncIterator[str]
):
    """Handle create user GET request."""
    args = request.args.to_dict()

    code = args.get("code")

    select_type = get_select_type_from_full_path(request.full_path)
    source_page = select_type.value

    errors = []
    if code is not None:
        if len(code) != 4:
            errors.append(
                "<code>code</code> argument must be exactly 4 characters long.",
            )
        elif not code.isdecimal():
            errors.append(
                "<code>code</code> argument value must be a decimal.",
            )
    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=source_page,
        )

    autofill_code: int | None = None
    if code is not None:
        autofill_code = int(code)

    return await stream_template(
        "create_user.html.jinja",
        return_link=f"{source_page}/select-user?code={autofill_code:04}",
        # autofill_firstname=autofill_firstname,
        # autofill_lastname=autofill_lastname,
        # autofill_birthday=autofill_birthday,
        autofill_code=f"{autofill_code:04}",
    )


def parse_iso_date(string: str) -> dt.date | None:
    """Return date object from string or None on error."""
    try:
        return dt.date.fromisoformat(string)
    except ValueError:
        return None


def parse_iso_time(string: str) -> dt.time | None:
    """Return time object from string or None on error."""
    try:
        return dt.time.fromisoformat(string)
    except ValueError:
        return None


def create_new_user(
    firstname: str,
    lastname: str,
    date_of_birth: dt.date,
    code: int,
) -> int:
    """Return new user id from creating user."""
    user_db = APP_DATA["user"]
    calendar_db = APP_DATA["calendar"]

    if len(user_db) != len(calendar_db):
        raise RuntimeError(
            "number of user records does not match number of calendar records",
        )

    user_id = user_db.add(
        database_bridge.User(
            firstname=firstname,
            lastname=lastname,
            date_of_birth=date_of_birth,
            code=code,
        ),
    )

    user_id2 = calendar_db.add(database_bridge.Calendar())
    assert user_id == user_id2

    return user_id


@app.post(
    f"{SelectUserType.CHECK_IN.value}/create-user",
    endpoint="check_in_create_user_post",
)
@app.post(
    f"{SelectUserType.CHECKOUT.value}/create-user",
    endpoint="checkout_create_user_post",
)
@pretty_exception
async def create_user_post() -> (
    tuple[AsyncIterator[str], int] | AsyncIterator[str]
):
    """Handle create user POST request."""
    multi_dict = await request.form
    form = multi_dict.to_dict()

    firstname = form.get("firstname")
    lastname = form.get("lastname")
    date_of_birth = form.get("date_of_birth")
    code = form.get("code")

    select_type = get_select_type_from_full_path(request.full_path)

    errors = []
    if not firstname:
        errors.append("Missing <code>firstname</code> field.")
    elif not isinstance(firstname, str):
        errors.append("<code>firstname</code> field type must be a string.")
    elif len(firstname) < 2:
        errors.append(
            "<code>firstname</code> field must be at least 2 characters long.",
        )
    elif len(firstname) > 100:
        errors.append(
            "<code>firstname</code> field must be at most 100 characters long.",
        )

    if not lastname:
        errors.append("Missing <code>lastname</code> field.")
    elif not isinstance(lastname, str):
        errors.append("<code>lastname</code> field type must be a string.")
    elif len(lastname) < 2:
        errors.append(
            "<code>lastname</code> field must be at least 2 characters long.",
        )
    elif len(lastname) > 100:
        errors.append(
            "<code>lastname</code> field must be at most 100 characters long.",
        )

    if not date_of_birth:
        errors.append("Missing <code>date_of_birth</code> field.")
    elif not isinstance(date_of_birth, str):
        errors.append(
            "<code>date_of_birth</code> field type must be a string.",
        )
    elif parse_iso_date(date_of_birth) is None:
        errors.append(
            "<code>date_of_birth</code> field type must be an ISO date.",
        )

    if not code:
        errors.append("Missing <code>code</code> field.")
    elif not isinstance(code, str):
        errors.append("<code>code</code> field type must be a string.")
    elif len(code) != 4:
        errors.append(
            "<code>code</code> field must be exactly 4 characters long.",
        )
    elif not code.isdecimal():
        errors.append("<code>code</code> field value must be a decimal.")

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    assert isinstance(firstname, str)
    assert isinstance(lastname, str)
    assert isinstance(date_of_birth, str)
    assert isinstance(code, str)

    date_of_birth_date = dt.date.fromisoformat(date_of_birth)
    assert date_of_birth_date is not None
    numeric_code = int(code)

    user_id = create_new_user(
        firstname,
        lastname,
        date_of_birth_date,
        numeric_code,
    )

    if select_type == SelectUserType.CHECK_IN:
        return await check_in_user_get(user_id, created_user=True)
    if select_type == SelectUserType.CHECKOUT:
        return await checkout_user_get(user_id, created_user=True)

    # Should be unreachable
    raise NotImplementedError(f"{request.endpoint = }")


def user_add_timestamp(
    user_id: int,
    type_: database_bridge.StampType = database_bridge.StampType.CHECK_IN,
    category_id: int = 0,
) -> None:
    """Add a timestamp for the given user. User ID must be valid."""
    calendar_db = APP_DATA["calendar"]
    unresolved_cache = APP_DATA["unresolved_cache"]
    user_calendar = calendar_db[user_id]

    event = user_calendar.add_timestamp(
        type_,
        dt.datetime.now(),
        category_id,
    )
    if event is not None:
        unresolved_cache.add_event(user_id, event)


async def check_in_user_get(
    user_id: int,
    created_user: bool = False,
) -> AsyncIterator[str]:
    """Handle user check-in GET request."""
    # User id exists, checked in user_selected_get

    # Add check-in stamp for user
    user_add_timestamp(user_id, database_bridge.StampType.CHECK_IN)

    message = "Successfully checked in!"
    if created_user:
        message = "Successfully created new user and checked in!"

    return await stream_template(
        "success.html.jinja",
        message=message,
        # refreshes_after=10,
    )


async def checkout_user_get(
    user_id: int,
    created_user: bool = False,
) -> AsyncIterator[str]:
    """Handle user checkout GET request."""
    # User id exists, checked in user_selected_get
    category_db = APP_DATA["category"]

    return await stream_template(
        "checkout_select_category.html.jinja",
        category_records=enumerate(category_db),
    )


@app.post(
    f"{SelectUserType.CHECKOUT.value}/user/<int:user_id>",
)
async def checkout_user_post(
    user_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle user checkout POST request."""
    category_db = APP_DATA["category"]

    multi_dict = await request.form

    category_id = multi_dict.get("category_id")

    errors = []
    if not category_id:
        errors.append("Missing <code>category_id</code> field.")
    elif not isinstance(category_id, str):
        errors.append("<code>category_id</code> field type must be a string.")
    elif not category_id.isdecimal():
        errors.append(
            "<code>category_id</code> field value must be a decimal.",
        )

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    assert isinstance(category_id, str)
    parsed_category_id = int(category_id)

    if parsed_category_id < 0 or parsed_category_id > len(category_db):
        errors.append("<code>category_id</code> out of bounds.")
    elif category_db[parsed_category_id].retired:
        errors.append("Specified <code>category_id</code> is retired.")

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    # Add checkout stamp for user
    user_add_timestamp(
        user_id,
        database_bridge.StampType.CHECKOUT,
        parsed_category_id,
    )

    return await stream_template(
        "success.html.jinja",
        message="Successfully checked out!",
        # refreshes_after=10,
    )


async def admin_login_user_get(
    user_id: int,
    is_admin: bool,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle user administrator login GET request."""
    # User id exists, checked in user_selected_get

    if not is_admin:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "User is not an administrator.",
            return_link="/admin-login",
        )

    bad_password = request.args.get("bad_password") is not None

    error_message: str | None = None
    if bad_password:
        error_message = "Provided password was incorrect, please try again."

    return await stream_template(
        "prompt_password.html.jinja",
        error_message=error_message,
    )


@app.get(
    f"{SelectUserType.CHECK_IN.value}/user/<int:user_id>",
    endpoint="check_in_user_get",
)
@app.get(
    f"{SelectUserType.CHECKOUT.value}/user/<int:user_id>",
    endpoint="checkout_user_get",
)
@app.get(
    f"{SelectUserType.ADMIN_LOGIN.value}/user/<int:user_id>",
    endpoint="admin_login_user_get",
)
@pretty_exception
async def user_selected_get(
    user_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle user selected GET request."""
    user = APP_DATA["user"].get(user_id)

    select_type = get_select_type_from_full_path(request.full_path)
    source_url = select_type.value

    if user is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User not found.",
            return_link=source_url,
        )

    if select_type == SelectUserType.CHECK_IN:
        return await check_in_user_get(user_id)
    if select_type == SelectUserType.CHECKOUT:
        return await checkout_user_get(user_id)
    if select_type == SelectUserType.ADMIN_LOGIN:
        return await admin_login_user_get(user_id, user.is_admin)

    # Should be unreachable
    raise NotImplementedError(f"{request.endpoint = }")


async def check_password_correct(user_id: int, password: str) -> bool:
    """Return if given password is correct for given user."""
    password_db = APP_DATA["password"]
    return await password_db.check_password(user_id, password)


def perform_login_user(user_id: int) -> UUID:
    """Return session UUID after performing login user."""
    session_db = APP_DATA["session"]
    uuid = session_db.create_session(user_id)
    login_user(AuthUser(str(uuid)))
    return uuid


@app.post(f"{SelectUserType.ADMIN_LOGIN.value}/user/<int:user_id>")
@pretty_exception
async def admin_login_user_post(
    user_id: int,
) -> tuple[AsyncIterator[str], int] | WerkzeugResponse:
    """Handle user administrator login POST request."""
    user = APP_DATA["user"].get(user_id)

    if user is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User not found.",
            return_link=SelectUserType.ADMIN_LOGIN.value,
        )

    multi_dict = await request.form
    form = multi_dict.to_dict()

    password = form.get("password")

    errors = []
    if not password:
        errors.append("Missing <code>password</code> field.")
    elif not isinstance(password, str):
        errors.append(
            "<code>password</code> field type must be a string.",
        )

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    assert password is not None

    if not await check_password_correct(user_id, password):
        return app.redirect(f"{request.path}?bad_password=1")

    perform_login_user(user_id)

    return app.redirect("/admin")


def get_user_id_from_session_or_none() -> int | None:
    """Return user id from session. If not found, return None."""
    if current_user.auth_id is None:
        return None
    session_db = APP_DATA["session"]
    session = session_db.find_session_uuid(UUID(current_user.auth_id))
    if session is None:
        return None
    return session.user_id


def get_user_id_from_session() -> int:
    """Return user id from session. If not found, logout and raise Unauthorized."""
    # assert current_user.is_authenticated
    user_id = get_user_id_from_session_or_none()
    if user_id is None:
        logout_user()
        raise Unauthorized()
    return user_id


pretty_exception_ignore_unauthorized = pretty_exception_ignore_bases(
    (Unauthorized,),
)


def active_session_required[**PS, T](
    function: Callable[PS, Awaitable[T]],
) -> Callable[PS, Awaitable[T | tuple[AsyncIterator[str], int]]]:
    """Require session is valid decorator."""

    @pretty_exception_ignore_unauthorized
    @login_required
    @wraps(function)
    async def wrapper(*args: PS.args, **kwargs: PS.kwargs) -> T:
        """Try to get user id from session wrapper."""
        get_user_id_from_session()
        return await function(*args, **kwargs)

    return wrapper


@app.get("/admin")
@active_session_required
async def handle_admin_get() -> AsyncIterator[str]:
    """Handle administrator root GET request."""
    return await stream_template("admin_root.html.jinja")


@app.get("/admin/signout")
@active_session_required
async def handle_admin_signout_get() -> AsyncIterator[str]:
    """Handle administrator signout GET request."""
    logout_user()

    message = "Successfully signed out!"

    return await stream_template(
        "success.html.jinja",
        message=message,
        # refreshes_after=10,
    )


def yield_user_category_duration_breakdown(
    start: dt.date,
    end: dt.date,
    undefined_category: database_bridge.Category | int | None = None,
) -> Generator[
    tuple[database_bridge.User, dict[database_bridge.Category, Fraction]]
]:
    """Yield (User, {Category: hours fraction}) tuples for all users for the given date range.

    undefined_category is the Category or category id to use in the event
    of an automatic checkout undefined category.
    Defaults to <automatic checkout undefined category>.
    """
    calendar_db = APP_DATA["calendar"]
    user_db = APP_DATA["user"]
    category_db = APP_DATA["category"]

    if undefined_category is None:
        undefined_category = database_bridge.Category(
            "<automatic checkout undefined category>",
            True,
        )
    elif isinstance(undefined_category, int):
        undefined_category = category_db[undefined_category]

    for user_id, breakdown in calendar_db.yield_category_duration_breakdown(
        start,
        end,
        user_db.yield_user_ids_lastname_alphabetical(),
    ):
        user = user_db[user_id]
        yield (
            user,
            {
                category_db[category_id]
                if category_id is not None
                else undefined_category: Fraction(seconds, 60 * 60)
                for category_id, seconds in breakdown.items()
            },
        )


def get_category_user_duration_breakdown(
    iterable: Iterable[
        tuple[database_bridge.User, dict[database_bridge.Category, Fraction]]
    ],
) -> Iterable[
    tuple[
        database_bridge.Category,
        list[tuple[database_bridge.User, Fraction]],
    ]
]:
    """Return iterable of (Category, [(User, hours fraction)]) tuples for the given iterable."""
    category_entries: dict[
        database_bridge.Category,
        list[tuple[database_bridge.User, Fraction]],
    ] = {}
    for user, breakdown in iterable:
        for category, hours in breakdown.items():
            entries = category_entries.setdefault(category, [])
            entries.append((user, hours))
    return category_entries.items()


def yield_user_duration_breakdown(
    iterable: Iterable[
        tuple[database_bridge.User, dict[database_bridge.Category, Fraction]]
    ],
) -> Generator[tuple[database_bridge.User, Fraction]]:
    """Yield (User, total hours fraction) tuples from the given iterable."""
    for user, breakdown in iterable:
        total_hours = sum(breakdown.values(), start=Fraction())
        yield user, total_hours


@app.get("/admin/view-time-interval")
@active_session_required
async def admin_view_time_interval_get() -> AsyncIterator[str]:
    """Handle administrator view time interval GET request."""
    args = request.args

    raw_start_day = args.get("start_day", "")
    raw_end_day = args.get("end_day", "")

    start_day = parse_iso_date(raw_start_day)
    end_day = parse_iso_date(raw_end_day)

    if start_day is None or end_day is None:
        calendar = dt.date.today().isocalendar()
        start_day = dt.date.fromisocalendar(
            calendar.year,
            calendar.week,
            1,
        )
        end_day = dt.date.fromisocalendar(
            calendar.year,
            calendar.week,
            7,
        )

    user_category_breakdown = tuple(
        yield_user_category_duration_breakdown(
            start_day,
            end_day,
        ),
    )

    category_user_breakdown = get_category_user_duration_breakdown(
        user_category_breakdown,
    )

    time_interval_records = tuple(
        yield_user_duration_breakdown(user_category_breakdown),
    )

    return await stream_template(
        "admin_view_time_interval.html.jinja",
        start_day=start_day,
        end_day=end_day,
        category_user_breakdown=category_user_breakdown,
        time_interval_records=time_interval_records,
        export_link=app.url_for(
            "export_time_interval",
            start_day=start_day,
            end_day=end_day,
        ),
    )


@app.post("/admin/view-time-interval")
@active_session_required
async def admin_view_time_interval_post() -> WerkzeugResponse:
    """Handle administrator view time interval POST request."""
    multi_dict = await request.form

    autofill_range_select = multi_dict.get("autofill_range_select")
    raw_start_day = multi_dict.get("start_day", "")
    raw_end_day = multi_dict.get("end_day", "")

    start_day = parse_iso_date(raw_start_day)
    end_day = parse_iso_date(raw_end_day)

    today = dt.date.today()
    if start_day is None or end_day is None or autofill_range_select == "week":
        calendar = today.isocalendar()
        start_day = dt.date.fromisocalendar(
            calendar.year,
            calendar.week,
            1,
        )
        end_day = dt.date.fromisocalendar(
            calendar.year,
            calendar.week,
            7,
        )
    elif autofill_range_select == "month":
        start_day = today.replace(day=1)
        end_day = today.replace(
            day=monthrange(today.year, today.month)[1],
        )
    elif autofill_range_select == "year":
        start_day = today.replace(month=1, day=1)
        end_day = today.replace(month=12, day=31)

    if end_day < start_day:
        start_day, end_day = (
            end_day,
            start_day,
        )

    return app.redirect(
        app.url_for(
            "admin_view_time_interval_get",
            start_day=start_day,
            end_day=end_day,
        ),
    )


def render_hours_fraction(value: Fraction) -> str:
    """Return hours fraction as a string."""
    return str(ceil(float(value) * 1000) / 1000)


def spreadsheet_safe(value: object) -> str:
    """Reduce formula injection risk when the CSV is opened in spreadsheet software."""
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


@app.get("/admin/view-time-interval/export.csv")
@active_session_required
async def export_time_interval() -> Response:
    """Handle administrator view time interval export CSV GET request."""
    args = request.args

    raw_start_day = args.get("start_day", "")
    raw_end_day = args.get("end_day", "")

    start_day = parse_iso_date(raw_start_day)
    end_day = parse_iso_date(raw_end_day)

    now = dt.datetime.now().replace(microsecond=0)
    today = now.date()
    if start_day is None or end_day is None:
        calendar = today.isocalendar()
        start_day = dt.date.fromisocalendar(
            calendar.year,
            calendar.week,
            1,
        )
        end_day = dt.date.fromisocalendar(
            calendar.year,
            calendar.week,
            7,
        )

    user_category_breakdown = tuple(
        yield_user_category_duration_breakdown(
            start_day,
            end_day,
        ),
    )
    category_user_breakdown = get_category_user_duration_breakdown(
        user_category_breakdown,
    )
    time_interval_records = tuple(
        yield_user_duration_breakdown(user_category_breakdown),
    )

    output = StringIO(newline="")
    writer = csv.writer(output)

    def write_user_table(
        title: str,
        records: Sequence[tuple[database_bridge.User, Fraction]],
    ) -> None:
        writer.writerow([title])
        writer.writerow(["First Name", "Last Name", "Hours"])

        for user, hours in records:
            if hours:
                writer.writerow(
                    [
                        spreadsheet_safe(user.firstname),
                        spreadsheet_safe(user.lastname),
                        render_hours_fraction(hours),
                    ],
                )

        nonzero = [(user, hours) for user, hours in records if hours]
        writer.writerow(
            [
                "Unique Volunteers",
                len(nonzero),
                "Total Hours",
                render_hours_fraction(
                    sum((hours for _, hours in records), start=Fraction()),
                ),
            ],
        )
        writer.writerow([])

    write_user_table("Hours Per User", time_interval_records)

    for category, records in category_user_breakdown:
        write_user_table(
            f"Hours Per User for {category.title}",
            records,
        )

    # BOM helps some spreadsheet apps read UTF-8.
    csv_text = "\ufeff" + output.getvalue()

    filename = f"export_interval_{start_day}_to_{end_day}_at_{now}.csv"

    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/admin/edit-entries")
@active_session_required
async def handle_admin_edit_entries_get() -> AsyncIterator[str]:
    """Handle administrator edit entries GET request."""
    # calendar_db = APP_DATA["calendar"]
    unresolved_cache = APP_DATA["unresolved_cache"]

    unresolved_check_ins, unresolved_checkouts = (
        unresolved_cache.get_unresolved_count()
    )

    return await stream_template(
        "admin_edit_entries.html.jinja",
        unresolved_check_ins=unresolved_check_ins,
        unresolved_checkouts=unresolved_checkouts,
    )


def yield_unresolved_event_data(
    stamp_type: database_bridge.StampType,
) -> Generator[tuple[str, database_bridge.User, dt.datetime]]:
    """Yield unresolved event (user_id/iso date string, User, datetime) records."""
    unresolved_cache = APP_DATA["unresolved_cache"]
    calendar_db = APP_DATA["calendar"]
    user_db = APP_DATA["user"]

    for user_id, date in set(
        unresolved_cache.get_unresolved_events(stamp_type),
    ):
        user_calendar = calendar_db[user_id]
        for interval_index, (start, end) in enumerate(
            user_calendar.yield_interval_data(date),
        ):
            non_automatic_time: dt.time

            if start.type_ == stamp_type:
                non_automatic_time = end.time
            elif end.type_ == stamp_type:
                non_automatic_time = start.time
            else:
                continue

            non_automatic_datetime = dt.datetime.combine(
                date,
                non_automatic_time,
            )

            yield (
                f"{user_id}/{date}/{interval_index}",
                user_db[user_id],
                non_automatic_datetime,
            )


class EditEntryType(Enum):
    """Select user type."""

    CHECK_INS = f"/admin/edit-entries{SelectUserType.CHECK_IN.value}s"
    CHECKOUTS = f"/admin/edit-entries{SelectUserType.CHECKOUT.value}s"


def get_edit_entry_type_from_full_path(
    full_path: str,
    index: int = 0,
) -> EditEntryType:
    """Return select user type from endpoint name."""
    parts = (
        full_path.removeprefix("/admin/edit-entries/")
        .removesuffix("?")
        .split("/", 1)
    )
    return EditEntryType(f"/admin/edit-entries/{parts[0]}")


def get_auto_stamp_type_from_entry_type(
    entry_type: EditEntryType,
) -> database_bridge.StampType:
    """Return auto stamp type from edit entry type."""
    if entry_type == EditEntryType.CHECK_INS:
        return database_bridge.StampType.AUTO_CHECK_IN
    if entry_type == EditEntryType.CHECKOUTS:
        return database_bridge.StampType.AUTO_CHECKOUT
    raise NotImplementedError(f"{entry_type = }")


@app.get(
    EditEntryType.CHECK_INS.value,
    endpoint="admin_edit_entries_check_ins_get",
)
@app.get(
    EditEntryType.CHECKOUTS.value,
    endpoint="admin_edit_entries_checkouts_get",
)
@active_session_required
async def handle_admin_edit_entries_type_get() -> (
    tuple[AsyncIterator[str], int] | AsyncIterator[str]
):
    """Handle administrator edit type entries GET request."""
    entry_type = get_edit_entry_type_from_full_path(request.full_path)
    stamp_type = get_auto_stamp_type_from_entry_type(entry_type)

    unresolved_check_ins = yield_unresolved_event_data(stamp_type)

    records_exist, records_gen = iterable_has_values(unresolved_check_ins)

    if not records_exist:
        stamp_type_name = stamp_type.name.lower().replace("_", "-")
        return await get_exception_page(
            404,  # not found
            "Not Found",
            f"There are no {stamp_type_name} entries at this time.",
            return_link="/admin/edit-entries",
        )

    return await stream_template(
        "admin_edit_entries_select_entry.html.jinja",
        editing_check_ins=entry_type == EditEntryType.CHECK_INS,
        entry_records=records_gen,
    )


@app.post(
    EditEntryType.CHECK_INS.value,
    endpoint="admin_edit_entries_check_ins_post",
)
@app.post(
    EditEntryType.CHECKOUTS.value,
    endpoint="admin_edit_entries_checkouts_post",
)
@active_session_required
async def handle_admin_edit_entries_type_post() -> (
    tuple[AsyncIterator[str], int] | WerkzeugResponse
):
    """Handle administrator edit type entries GET request."""
    multi_dict = await request.form
    form = multi_dict.to_dict()

    select_data = form.get("select_data")

    source_page = request.full_path.removesuffix("?")

    errors = []
    if select_data is None:
        errors.append("Missing <code>select_data</code> field.")
    if not isinstance(select_data, str):
        errors.append("<code>select_data</code> field type must be a string.")
    elif select_data.count("/") != 2:
        errors.append(
            "<code>select_data</code> field value must contain exactly two <code>/</code> symbols.",
        )
    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=source_page,
        )

    assert isinstance(select_data, str)
    user_id, date, interval_index = select_data.split("/", 2)

    if not user_id.isdecimal():
        errors.append(
            "<code>select_data</code> field user id value must be a decimal.",
        )
    elif parse_iso_date(date) is None:
        errors.append(
            "<code>select_data</code> field date value must be an ISO date.",
        )
    if not interval_index.isdecimal():
        errors.append(
            "<code>select_data</code> field interval index value must be a decimal.",
        )

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    parsed_user_id = int(user_id)
    parsed_date = dt.date.fromisoformat(date)
    parsed_interval_index = int(interval_index)

    return app.redirect(
        f"{source_page}/{parsed_user_id}/{parsed_date}/{parsed_interval_index}",
    )


@app.get(
    f"{EditEntryType.CHECK_INS.value}/<int:user_id>/<date:date>/<int:interval_index>",
)
@app.get(
    f"{EditEntryType.CHECKOUTS.value}/<int:user_id>/<date:date>/<int:interval_index>",
)
@active_session_required
async def handle_admin_edit_entries_resolve_entry_get(
    user_id: int,
    date: dt.date,
    interval_index: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle administrator resolve entry GET request."""
    calendar_db = APP_DATA["calendar"]
    user_db = APP_DATA["user"]
    category_db = APP_DATA["category"]

    user_calendar = calendar_db.get(user_id)

    entry_type = get_edit_entry_type_from_full_path(request.full_path)
    stamp_type = get_auto_stamp_type_from_entry_type(entry_type)

    if user_calendar is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User calendar not found.",
            return_link=entry_type.value,
        )

    user = user_db[user_id]

    updating_checkout = entry_type == EditEntryType.CHECKOUTS

    index = user_calendar.interval_index_to_day_index(
        interval_index,
        updating_checkout,
    )

    interval_timestamps = user_calendar.get_interval_data(date, interval_index)
    timestamp = user_calendar.get_timestamp(date, index)

    if interval_timestamps is None or timestamp is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "Entry interval not found.",
            return_link=entry_type.value,
        )

    if timestamp.type_ != stamp_type:
        return await get_exception_page(
            403,  # forbidden
            "Forbidden",
            "Specified timestamp is already resolved.",
            return_link=entry_type.value,
        )

    args = request.args

    too_early = args.get("too_early") is not None
    too_late = args.get("too_late") is not None

    start_timestamp, end_timestamp = interval_timestamps

    prior_time = user_calendar.get_prior_timestamp_time(date, index)
    next_time = user_calendar.get_next_timestamp_time(date, index)

    error_messages = []
    if too_early:
        error_messages.append("Previously entered new time was too early.")
    if too_late:
        error_messages.append("Previously entered new time was too late.")
    error_message = "<br>".join(error_messages)

    return await stream_template(
        "admin_configure_entry.html.jinja",
        error_message=error_message,
        help_message=f"New time should be after {prior_time} and before {next_time}",
        creating=False,
        firstname=user.firstname,
        lastname=user.lastname,
        date=date,
        # date_min=date_min,
        # date_max=date_max,
        date_disabled=True,
        category_id=end_timestamp.category_id,
        category_records=tuple(enumerate(category_db)),
        start_time_disabled=(
            start_timestamp.type_ == database_bridge.StampType.CHECK_IN
        ),
        start_time=start_timestamp.time,
        end_time_disabled=(
            end_timestamp.type_ == database_bridge.StampType.CHECKOUT
        ),
        end_time=end_timestamp.time,
        return_link=entry_type.value,
    )


@app.post(
    f"{EditEntryType.CHECK_INS.value}/<int:user_id>/<date:date>/<int:interval_index>",
)
@app.post(
    f"{EditEntryType.CHECKOUTS.value}/<int:user_id>/<date:date>/<int:interval_index>",
)
@active_session_required
async def handle_admin_edit_entries_resolve_entry_post(
    user_id: int,
    date: dt.date,
    interval_index: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str] | WerkzeugResponse:
    """Handle administrator resolve entry POST request."""
    calendar_db = APP_DATA["calendar"]
    unresolved_cache = APP_DATA["unresolved_cache"]

    user_calendar = calendar_db.get(user_id)

    entry_type = get_edit_entry_type_from_full_path(request.full_path)
    stamp_type = get_auto_stamp_type_from_entry_type(entry_type)

    if user_calendar is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User calendar not found.",
            return_link=entry_type.value,
        )

    updating_checkout = entry_type == EditEntryType.CHECKOUTS

    index = user_calendar.interval_index_to_day_index(
        interval_index,
        updating_checkout,
    )
    timestamp = user_calendar.get_timestamp(date, index)

    if timestamp is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "Specified timestamp not found.",
            return_link=entry_type.value,
        )

    if timestamp.type_ != stamp_type:
        return await get_exception_page(
            403,  # forbidden
            "Forbidden",
            "Specified timestamp is already resolved.",
            return_link=entry_type.value,
        )

    multi_dict = await request.form

    category_id = multi_dict.get("category_id")
    start_time = multi_dict.get("start_time")
    end_time = multi_dict.get("end_time")
    permanently_delete = multi_dict.get("permanently_delete") is not None

    errors = []
    if not permanently_delete:
        if updating_checkout:
            if not end_time:
                errors.append("Missing <code>end_time</code> field.")
            elif not isinstance(end_time, str):
                errors.append(
                    "<code>end_time</code> field type must be a string.",
                )
            elif parse_iso_time(end_time) is None:
                errors.append(
                    "<code>end_time</code> field type must be an ISO time.",
                )

            if category_id is None:
                errors.append("Missing <code>category_id</code> field.")
            elif not isinstance(category_id, str):
                errors.append(
                    "<code>category_id</code> field type must be a string.",
                )
            elif not category_id.isdecimal():
                errors.append(
                    "<code>category_id</code> field value must be a decimal.",
                )
        else:
            if not start_time:
                errors.append("Missing <code>start_time</code> field.")
            elif not isinstance(start_time, str):
                errors.append(
                    "<code>start_time</code> field type must be a string.",
                )
            elif parse_iso_time(start_time) is None:
                errors.append(
                    "<code>start_time</code> field type must be an ISO time.",
                )

    return_link = request.full_path.rsplit("?", 1)[0]

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=return_link,
        )

    if permanently_delete:
        user_calendar.delete_interval(date, interval_index)
        unresolved_cache.resolve_event(stamp_type, user_id, date)

        return await stream_template(
            "success.html.jinja",
            message="Successfully deleted specified interval.",
            return_text="Return to edit entries panel",
            return_link="/admin/edit-entries",
        )

    new_category_id: int | None = None

    if updating_checkout:
        assert isinstance(category_id, str)
        assert isinstance(end_time, str)

        new_category_id = int(category_id)
        new_time = dt.time.fromisoformat(end_time)

        category_db = APP_DATA["category"]

        if category_db.get(new_category_id) is None:
            return await get_exception_page(
                404,  # not found
                "Not Found",
                "Specified <code>category_id</code> not found.",
                return_link=entry_type.value,
            )
    else:
        assert isinstance(start_time, str)
        new_time = dt.time.fromisoformat(start_time)

    prior_time = user_calendar.get_prior_timestamp_time(date, index)
    next_time = user_calendar.get_next_timestamp_time(date, index)

    if new_time <= prior_time:
        return app.redirect(f"{return_link}?too_early=1")
    if new_time >= next_time:
        return app.redirect(f"{return_link}?too_late=1")

    user_calendar.replace_timestamp(date, index, new_time, new_category_id)
    unresolved_cache.resolve_event(stamp_type, user_id, date)

    return await stream_template(
        "success.html.jinja",
        message="Entry resolved successfully!",
        return_text="Return to edit entries panel",
        return_link="/admin/edit-entries",
    )


@app.get("/admin/edit-entries/create-entry/select-user")
@active_session_required
async def handle_admin_edit_entries_new_entry_select_user_get() -> (
    AsyncIterator[str]
):
    """Handle administrator create new entry select user GET request."""
    user_db = APP_DATA["user"]

    return await stream_template(
        "admin_edit_entries_select_user.html.jinja",
        user_records=enumerate(user_db),
    )


@app.post("/admin/edit-entries/create-entry/select-user")
@active_session_required
async def handle_admin_edit_entries_new_entry_select_user_post() -> (
    tuple[AsyncIterator[str], int] | WerkzeugResponse
):
    """Handle administrator edit checkout new entry select user POST request."""
    multi_dict = await request.form
    form = multi_dict.to_dict()

    user_id = form.get("user_id")

    errors = []
    if user_id is None:
        errors.append("Missing <code>user_id</code> field.")
    elif not isinstance(user_id, str):
        errors.append("<code>user_id</code> field type must be a string.")
    elif not user_id.isdecimal():
        errors.append(
            "<code>user_id</code> field value must be a decimal.",
        )
    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    assert user_id is not None
    numeric_user_id = int(user_id)

    return app.redirect(f"/admin/edit-entries/create-entry/{numeric_user_id}")


@app.get("/admin/edit-entries/create-entry/<int:user_id>")
@active_session_required
async def handle_admin_edit_entries_new_entry_user_get(
    user_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle administrator edit entries new entry user GET request."""
    user_db = APP_DATA["user"]
    category_db = APP_DATA["category"]

    user = user_db.get(user_id)

    return_link = "/admin/edit-entries/create-entry/select-user"

    if user is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User not found.",
            return_link=return_link,
        )

    now = dt.datetime.now()
    today = now.date()
    time_now = now.time().replace(second=0, microsecond=0)

    return await stream_template(
        "admin_configure_entry.html.jinja",
        # error_message="Error!",
        # help_message="Help message",
        creating=True,
        firstname=user.firstname,
        lastname=user.lastname,
        date=today,
        # date_min=date_min,
        date_max=today,
        # date_disabled=True,
        # category_id=end_timestamp.category_id,
        category_records=tuple(enumerate(category_db)),
        # start_time_disabled=True,
        # start_time=start_time,
        # end_time_disabled=True,
        end_time=time_now,
        return_link=return_link,
    )


@app.post("/admin/edit-entries/create-entry/<int:user_id>")
@active_session_required
async def handle_admin_edit_entries_new_entry_user_post(
    user_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle administrator edit entries new entry user POST request."""
    user = APP_DATA["user"].get(user_id)
    category_db = APP_DATA["category"]

    if user is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User not found.",
            return_link="/admin/edit-entries/create-entry/select-user",
        )

    multi_dict = await request.form

    date = multi_dict.get("date")
    category_id = multi_dict.get("category_id")
    start_time = multi_dict.get("start_time")
    end_time = multi_dict.get("end_time")

    # permanently_delete = form.get("permanently_delete") is not None

    errors = []
    if not date:
        errors.append("Missing <code>date</code> field.")
    elif not isinstance(date, str):
        errors.append(
            "<code>date</code> field type must be a string.",
        )
    elif parse_iso_date(date) is None:
        errors.append(
            "<code>date</code> field type must be an ISO date.",
        )

    if not start_time:
        errors.append("Missing <code>start_time</code> field.")
    elif not isinstance(start_time, str):
        errors.append(
            "<code>start_time</code> field type must be a string.",
        )
    elif parse_iso_time(start_time) is None:
        errors.append(
            "<code>start_time</code> field type must be an ISO time.",
        )

    if not end_time:
        errors.append("Missing <code>end_time</code> field.")
    elif not isinstance(end_time, str):
        errors.append(
            "<code>end_time</code> field type must be a string.",
        )
    elif parse_iso_time(end_time) is None:
        errors.append(
            "<code>end_time</code> field type must be an ISO time.",
        )

    if category_id is None:
        errors.append("Missing <code>category_id</code> field.")
    elif not isinstance(category_id, str):
        errors.append("<code>category_id</code> field type must be a string.")
    elif not category_id.isdecimal():
        errors.append(
            "<code>category_id</code> field value must be a decimal.",
        )

    source_page = request.full_path.removesuffix("?")

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=source_page,
        )

    assert isinstance(date, str)
    assert isinstance(category_id, str)
    assert isinstance(start_time, str)
    assert isinstance(end_time, str)

    parsed_date = dt.date.fromisoformat(date)
    numeric_category_id = int(category_id)
    parsed_start_time = dt.time.fromisoformat(start_time)
    parsed_end_time = dt.time.fromisoformat(end_time)

    if category_db.get(numeric_category_id) is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "Specified <code>category_id</code> not found.",
            return_link=source_page,
        )

    calendar_db = APP_DATA["calendar"]
    user_calendar = calendar_db[user_id]

    bad_interval_reason = user_calendar.check_entry_collisions(
        parsed_date,
        parsed_start_time,
        parsed_end_time,
    )

    if bad_interval_reason is not None:
        now = dt.datetime.now()
        today = now.date()

        return await stream_template(
            "admin_configure_entry.html.jinja",
            error_message=bad_interval_reason.value,
            # help_message="help message",
            creating=True,
            firstname=user.firstname,
            lastname=user.lastname,
            date=parsed_date,
            # date_min=date_min,
            date_max=today,
            # date_disabled=True,
            category_id=numeric_category_id,
            category_records=tuple(enumerate(category_db)),
            # start_time_disabled=True,
            start_time=parsed_start_time,
            # end_time_disabled=True,
            end_time=parsed_end_time,
            return_link="/admin/edit-entries/create-entry/select-user",
        )

    user_calendar.insert_manual_entry(
        parsed_date,
        parsed_start_time,
        parsed_end_time,
        numeric_category_id,
    )

    return await stream_template(
        "success.html.jinja",
        message="New entry created successfully!",
        return_text="Return to edit entries panel",
        return_link="/admin/edit-entries",
    )


@app.get("/admin/edit-categories")
@active_session_required
async def handle_admin_edit_categories_get() -> AsyncIterator[str]:
    """Handle administrator edit categories GET request."""
    category_db = APP_DATA["category"]

    return await stream_template(
        "admin_edit_categories.html.jinja",
        category_records=enumerate(category_db),
    )


@app.post("/admin/edit-categories")
@active_session_required
async def handle_admin_edit_categories_post() -> (
    tuple[AsyncIterator[str], int] | WerkzeugResponse
):
    """Handle administrator edit categories POST request."""
    multi_dict = await request.form

    category_id = multi_dict.get("category_id")

    errors = []
    if category_id is None:
        errors.append("Missing <code>category_id</code> field.")
    elif not isinstance(category_id, str):
        errors.append("<code>category_id</code> field type must be a string.")
    elif not category_id.isdecimal():
        errors.append(
            "<code>category_id</code> field value must be a decimal.",
        )

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    assert category_id is not None
    numeric_category_id = int(category_id)

    return app.redirect(f"/admin/edit-category/{numeric_category_id}")


@app.get("/admin/create-category")
@active_session_required
async def handle_admin_create_category_get() -> AsyncIterator[str]:
    """Handle administrator create category GET request."""
    return await stream_template(
        "admin_edit_category.html.jinja",
        creating=True,
        # autofill_title=category.title,
        # autofill_retired=category.retired,
        # Always allowed to retire a new record.
        allowed_retire=True,
    )


@app.post("/admin/create-category")
@active_session_required
async def handle_admin_create_category_post() -> (
    tuple[AsyncIterator[str], int] | AsyncIterator[str]
):
    """Handle administrator create category POST request."""
    category_db = APP_DATA["category"]

    multi_dict = await request.form

    title = multi_dict.get("title")
    retired = multi_dict.get("retired") is not None

    errors = []
    if title is None:
        errors.append("Missing <code>title</code> field.")
    elif not isinstance(title, str):
        errors.append("<code>title</code> field type must be a string.")
    elif len(title) < 3:
        errors.append(
            "<code>title</code> field value must be at least three characters in length.",
        )

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    assert isinstance(title, str)

    new_category_record = database_bridge.Category(
        title=title,
        retired=retired,
    )
    category_db.add(new_category_record)

    return await stream_template(
        "success.html.jinja",
        message="New category created successfully!",
        return_text="Return to edit categories panel",
        return_link="/admin/edit-categories",
    )


@app.get("/admin/edit-category/<int:category_id>")
@active_session_required
async def handle_admin_edit_category_get(
    category_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle administrator edit category GET request."""
    category_db = APP_DATA["category"]

    category = category_db.get(category_id)

    if category is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "Specified category not found.",
            return_link="/admin/edit-categories",
        )

    non_retired_records = sum(not category.retired for category in category_db)
    allowed_retire = (non_retired_records - 1) > 0

    return await stream_template(
        "admin_edit_category.html.jinja",
        autofill_title=category.title,
        autofill_retired=category.retired,
        allowed_retire=allowed_retire,
    )


@app.post("/admin/edit-category/<int:category_id>")
@active_session_required
async def handle_admin_edit_category_post(
    category_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle administrator edit category POST request."""
    category_db = APP_DATA["category"]

    category = category_db.get(category_id)

    if category is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "Specified category not found.",
            return_link="/admin/edit-categories",
        )

    multi_dict = await request.form

    title = multi_dict.get("title")
    retired = multi_dict.get("retired") is not None

    non_retired_records = sum(not category.retired for category in category_db)
    new_non_retired_count = non_retired_records - retired

    errors = []
    if title is None:
        errors.append("Missing <code>title</code> field.")
    elif not isinstance(title, str):
        errors.append("<code>title</code> field type must be a string.")
    elif len(title) < 3:
        errors.append(
            "<code>title</code> field value must be at least three characters in length.",
        )

    if not new_non_retired_count:
        errors.append(
            "For system integrity purposes, there must be at least one non-retired category.",
        )

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=request.full_path.removesuffix("?"),
        )

    assert isinstance(title, str)

    new_category_record = database_bridge.Category(
        title=title,
        retired=retired,
    )
    category_db[category_id] = new_category_record

    return await stream_template(
        "success.html.jinja",
        message="Category modified successfully!",
        return_text="Return to edit categories panel",
        return_link="/admin/edit-categories",
    )


@app.get("/admin/edit-user")
@active_session_required
async def handle_admin_edit_user_get() -> AsyncIterator[str]:
    """Handle administrator user GET request."""
    user_db = APP_DATA["user"]

    return await stream_template(
        "admin_select_edit_user.html.jinja",
        user_records=enumerate(user_db),
    )


@app.get("/admin/edit-user/<int:user_id>")
@active_session_required
async def handle_admin_edit_user_view_user_get(
    user_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle administrator edit user GET request."""
    # Check that session is still valid
    logged_in_user_id = get_user_id_from_session()

    user = APP_DATA["user"].get(user_id)

    self_modification = logged_in_user_id == user_id

    if user is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User not found.",
            return_link="/admin/edit-user",
        )

    return await stream_template(
        "admin_edit_user.html.jinja",
        return_link="/admin/edit-user",
        autofill_firstname=user.firstname,
        autofill_lastname=user.lastname,
        autofill_birthday=user.date_of_birth,
        autofill_code=f"{user.code:04}",
        self_modification=self_modification,
        autofill_retired=user.retired,
        is_admin=user.is_admin,
        user_id=user_id,
    )


def modify_user(
    user_id: int,
    **changes: Unpack[database_bridge.UserRecordKwargs],
) -> None:
    """Set various attributes on a given user to new values."""
    user_db = APP_DATA["user"]

    # Apply changes
    user_db[user_id] = user_db[user_id].get_modified_copy(**changes)

    # assert (
    #     "is_admin"
    #     in database_bridge.UserRecordKwargs.__optional_keys__
    #     | database_bridge.UserRecordKwargs.__readonly_keys__
    # )
    new_is_admin = changes.get("is_admin")
    if new_is_admin is None or new_is_admin:
        return

    # Delete password entry if it exists
    password_db = APP_DATA["password"]
    if password_db.get(user_id) is not None:
        del password_db[user_id]

    # Delete session entries if they exist
    session_db = APP_DATA["session"]
    for _ in range(len(session_db.sessions)):
        session_record = session_db.find_session_user_id(user_id)
        if session_record is None:
            break
        uuid = session_record[0]
        session_db.revoke_session(uuid)


SELF_REVOKE_ADMIN_FORBIDDEN_MESSAGE: Final = " ".join(
    """You are not allowed to revoke your own administrator permissions,
because if you were the only administrator left no one would be able to
log in again. Please contact another administrator to revoke your
privileges on your behalf.""".splitlines(),
)


SELF_RETIRE_FORBIDDEN_MESSAGE: Final = " ".join(
    """You are not allowed to retire yourself, because if you do so you
would no longer be able to log in again. Please contact another
administrator to set your retired flag on your behalf.""".splitlines(),
)


@app.post("/admin/edit-user/<int:user_id>")
@active_session_required
async def handle_admin_edit_user_post(
    user_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str] | WerkzeugResponse:
    """Handle administrator edit user POST request."""
    logged_in_user_id = get_user_id_from_session()

    self_modification = logged_in_user_id == user_id

    user = APP_DATA["user"].get(user_id)

    if user is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User not found.",
            return_link="/admin/edit-user",
        )

    multi_dict = await request.form
    form = multi_dict.to_dict()

    firstname = form.get("firstname")
    lastname = form.get("lastname")
    date_of_birth = form.get("date_of_birth")
    code = form.get("code")
    retired = form.get("retired") is not None
    toggle_admin = form.get("toggle_admin") is not None
    change_password = form.get("change_password") is not None

    errors = []
    if not firstname:
        errors.append("Missing <code>firstname</code> field.")
    elif not isinstance(firstname, str):
        errors.append("<code>firstname</code> field type must be a string.")
    elif len(firstname) < 2:
        errors.append(
            "<code>firstname</code> field must be at least 2 characters long.",
        )
    elif len(firstname) > 100:
        errors.append(
            "<code>firstname</code> field must be at most 100 characters long.",
        )

    if not lastname:
        errors.append("Missing <code>lastname</code> field.")
    elif not isinstance(lastname, str):
        errors.append("<code>lastname</code> field type must be a string.")
    elif len(lastname) < 2:
        errors.append(
            "<code>lastname</code> field must be at least 2 characters long.",
        )
    elif len(lastname) > 100:
        errors.append(
            "<code>lastname</code> field must be at most 100 characters long.",
        )

    if not date_of_birth:
        errors.append("Missing <code>date_of_birth</code> field.")
    elif not isinstance(date_of_birth, str):
        errors.append(
            "<code>date_of_birth</code> field type must be a string.",
        )
    elif parse_iso_date(date_of_birth) is None:
        errors.append(
            "<code>date_of_birth</code> field type must be an ISO date.",
        )

    if not code:
        errors.append("Missing <code>code</code> field.")
    elif not isinstance(code, str):
        errors.append("<code>code</code> field type must be a string.")
    elif len(code) != 4:
        errors.append(
            "<code>code</code> field must be exactly 4 characters long.",
        )
    elif not code.isdecimal():
        errors.append("<code>code</code> field value must be a decimal.")

    source_page = request.full_path.removesuffix("?")

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=source_page,
        )

    assert isinstance(firstname, str)
    assert isinstance(lastname, str)
    assert isinstance(date_of_birth, str)
    assert isinstance(code, str)

    date_of_birth_date = dt.date.fromisoformat(date_of_birth)
    assert date_of_birth_date is not None
    numeric_code = int(code)

    grant_admin = toggle_admin and not user.is_admin
    # Do not allow user to revoke their own admin permissions, or we
    # could have some major problems if they are the last admin left.
    wanted_revoke_admin = toggle_admin and user.is_admin
    revoke_admin = wanted_revoke_admin and not self_modification

    if self_modification:
        if wanted_revoke_admin:
            return await get_exception_page(
                403,  # forbidden
                "Forbidden",
                SELF_REVOKE_ADMIN_FORBIDDEN_MESSAGE,
                return_link=source_page,
            )
        if retired:
            return await get_exception_page(
                403,  # forbidden
                "Forbidden",
                SELF_RETIRE_FORBIDDEN_MESSAGE,
                return_link=source_page,
            )

    modify_user(
        user_id,
        firstname=firstname,
        lastname=lastname,
        date_of_birth=date_of_birth_date,
        code=numeric_code,
        retired=retired,
        # If granting admin, will handle setting admin with
        # grant_admin_privileges later, don't change it.
        is_admin=False if revoke_admin else user.is_admin,
    )

    if grant_admin or change_password:
        return app.redirect(f"/admin/edit-user/{user_id}/change-password")

    return await stream_template(
        "success.html.jinja",
        message="Changes to user saved successfully!",
        return_text="Return to edit user panel",
        return_link=source_page,
    )


@app.get("/admin/edit-user/<int:user_id>/change-password")
@active_session_required
async def handle_admin_edit_user_change_password_get(
    user_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle administrator edit user change password GET request."""
    user = APP_DATA["user"].get(user_id)

    if user is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User not found.",
            return_link="/admin/edit-user",
        )

    return await stream_template(
        "prompt_new_password.html.jinja",
        update_password=user.is_admin,
        user_id=user_id,
    )


def admin_reset_password(user_id: int, password: str) -> None:
    """Set the password for given user to given value."""
    password_db = APP_DATA["password"]
    password_db.set_password(user_id, password)


def grant_admin_privileges(user_id: int, password: str) -> None:
    """Grant admin privileges to given user and set their password."""
    user_db = APP_DATA["user"]
    user_db[user_id] = user_db[user_id].get_modified_copy(is_admin=True)

    admin_reset_password(user_id, password)


@app.post("/admin/edit-user/<int:user_id>/change-password")
@active_session_required
async def handle_admin_edit_user_change_password_post(
    user_id: int,
) -> tuple[AsyncIterator[str], int] | AsyncIterator[str]:
    """Handle administrator edit user change password POST request."""
    user = APP_DATA["user"].get(user_id)

    if user is None:
        return await get_exception_page(
            404,  # not found
            "Not Found",
            "User not found.",
            return_link="/admin/edit-user",
        )

    multi_dict = await request.form
    form = multi_dict.to_dict()

    new_password = form.get("new_password")

    errors = []
    if not new_password:
        errors.append("Missing <code>new_password</code> field.")
    elif not isinstance(new_password, str):
        errors.append("<code>new_password</code> field type must be a string.")
    elif len(new_password) < 12:
        errors.append(
            "<code>new_password</code> field must be at least 12 characters long.",
        )
    elif len(new_password) > 128:
        errors.append(
            "<code>new_password</code> field must be at most 128 characters long.",
        )
    elif PASSWORD_REGEX.match(new_password) is None:
        errors.append(
            "<code>new_password</code> field does not match regular expression.",
        )

    source_page = request.full_path.removesuffix("?")

    if errors:
        return await get_exception_page(
            400,  # bad request
            "Bad Request",
            "\n<br>\n".join(errors),
            return_link=source_page,
        )

    assert isinstance(new_password, str)

    grant_admin_privileges(user_id, new_password)

    return await stream_template(
        "success.html.jinja",
        message="Changes to user saved successfully!",
        return_text="Return to edit user panel",
        return_link=f"/admin/edit-user/{user_id}",
    )


def ask_integer(prompt: str | None = None) -> int:
    """Return integer from user input."""
    while True:
        if prompt is not None:
            print(prompt)
        result = input("> ")
        try:
            return int(result)
        except ValueError:
            print("Invalid input, enter an integer.")


def ask_date(select: str = "Current ") -> tuple[int, int, int]:
    """Return year, month, day tuple."""
    if select and not select.endswith(" "):
        select += " "
    year = ask_integer(f"Enter {select}Year")
    month = ask_integer(f"Enter {select}Month")
    day = ask_integer(f"Enter {select}Day")
    return (year, month, day)


def create_user_console() -> int:
    """Return user id from creating a new user from user input."""
    user_id = create_new_user(
        input("Enter firstname: "),
        input("Enter lastname: "),
        dt.date(*ask_date("date of birth ")),
        ask_integer("Enter last 4 digits of phone number"),
    )
    print(f"Created new user ({user_id = })")
    return user_id


def create_new_admin_from_console() -> int:
    """Return user id from creating a new admin user from user input."""
    user_id = create_user_console()
    password = input("Enter password: ")
    grant_admin_privileges(user_id, password)
    return user_id


async def add_unresolved_events_to_cache() -> None:
    """Add all unresolved events to the unresolved cache."""
    calendar_db = APP_DATA["calendar"]
    unresolved_cache = APP_DATA["unresolved_cache"]

    for user_id, event in calendar_db.yield_all_unresolved_events():
        unresolved_cache.add_event(user_id, event)
        await trio.lowlevel.checkpoint()


async def load_databases() -> None:
    """Read all database files into memory.

    Mostly a debug tool, use a with block instead please.
    """
    async with trio.open_nursery() as nursery:
        for _key, value in APP_DATA.items():
            if not isinstance(value, Serializable):
                continue
            nursery.start_soon(value.load)


async def write_databases() -> None:
    """Write all in-memory database contents to file."""
    async with trio.open_nursery() as nursery:
        for _key, value in APP_DATA.items():
            if not isinstance(value, Serializable):
                continue
            nursery.start_soon(value.write_file)


async def background_write_database(
    *,
    task_status: trio.TaskStatus = trio.TASK_STATUS_IGNORED,
) -> None:
    """Every hour, write all in-memory database contents to file."""
    task_status.started()
    while True:
        await trio.sleep(60 * 60)
        print(
            "Writing in-memory database contents to file. Please do not turn off the power...",
        )
        await write_databases()
        print("Save complete.")


def end_of_day_check_missing_stamps(close_date: dt.date) -> int:
    """Check for missing stamps at the end of the given date."""
    calendar_db = APP_DATA["calendar"]
    unresolved_cache = APP_DATA["unresolved_cache"]

    count = 0
    for (
        user_id,
        event,
    ) in calendar_db.yield_end_of_day_check_missing_stamp_events(close_date):
        unresolved_cache.add_event(user_id, event)
        count += 1
    return count


async def background_auto_close_intervals_midnight(
    *,
    task_status: trio.TaskStatus = trio.TASK_STATUS_IGNORED,
) -> None:
    """At midnight, automatically close all currently open intervals."""
    task_status.started()
    while True:
        now = dt.datetime.now()
        tomorrow = now + dt.timedelta(days=1)
        tomorrow_midnight = dt.datetime(
            tomorrow.year,
            tomorrow.month,
            tomorrow.day,
        )

        close_date = now.date()

        until_tomorrow_midnight = tomorrow_midnight - now

        await trio.sleep(until_tomorrow_midnight.total_seconds())

        print("Checking for end of day missing stamps...")
        missing_count = end_of_day_check_missing_stamps(close_date)
        print(f"{missing_count} checkout stamps were missing.")

        await APP_DATA["calendar"].write_file()


async def check_missing_stamps_all_records() -> None:
    """Close all currently open intervals where the server wasn't running for auto close."""
    await add_unresolved_events_to_cache()

    print("Checking for end of day missing stamps for all records...")

    calendar_db = APP_DATA["calendar"]

    today = dt.date.today()

    missing_count = 0
    for day in calendar_db.get_all_recorded_days() - {today}:
        missing_count += end_of_day_check_missing_stamps(day)
        await trio.lowlevel.checkpoint()

    print(f"{missing_count} checkout stamps were missing.")

    if missing_count:
        print(
            "Writing in-memory database contents to file. Please do not turn off the power...",
        )
        await write_databases()
        print("Save complete.")


async def async_run_server(
    serve_partial: partial[Coroutine[Any, Any, None]],
) -> None:
    """Call server partial while managing databases."""
    async with (
        APP_DATA["user"],
        APP_DATA["calendar"],
        APP_DATA["password"],
        APP_DATA["category"],
    ):
        if len(APP_DATA["user"]) != len(APP_DATA["calendar"]):
            raise RuntimeError(
                "number of user records does not match number of calendar records",
            )
        if not APP_DATA["user"]:
            grant_admin_privileges(
                create_new_user("Admin", "N/A", dt.date.today(), 0),
                "admin",
            )
            print("Created admin user with password `admin`")

        async with trio.open_nursery() as nursery:
            nursery.start_soon(serve_partial)
            nursery.start_soon(background_write_database)
            nursery.start_soon(background_auto_close_intervals_midnight)
            nursery.start_soon(check_missing_stamps_all_records)


def run_server(
    secure_bind_port: int | None = None,
    insecure_bind_port: int | None = None,
    ip_addr: str | None = None,
    hypercorn: dict[str, object] | None = None,
) -> None:
    """Asynchronous Entry Point."""
    if secure_bind_port is None and insecure_bind_port is None:
        raise ValueError(
            "Port must be specified with `port` and or `ssl_port`!",
        )

    if not ip_addr:
        ip_addr = find_ip()

    if not hypercorn:
        hypercorn = {}

    ##    logs_path = Path(platformdirs.user_log_path(FILE_TITLE, __author__))
    ##    if not logs_path.exists():
    ##        logs_path.mkdir(parents=True)

    ##    print(f"Logs Path: {str(logs_path)!r}\n")

    try:
        # Hypercorn config setup
        config: dict[str, object] = {
            "accesslog": "-",
            ##"errorlog": logs_path / time.strftime("log_%Y_%m_%d.log"),
        }
        # Load things from user controlled toml file for hypercorn
        config.update(hypercorn)
        # Override a few particularly important details if set by user
        config.update(
            {
                "worker_class": "trio",
            },
        )

        certfile = config.get("certfile")
        if isinstance(certfile, str):
            certfile_path = Path(certfile).absolute()
            if certfile_path.exists():
                certfile_path.chmod(0o666)

        keyfile = config.get("keyfile")
        if isinstance(keyfile, str):
            keyfile_path = Path(keyfile).absolute()
            if keyfile_path.exists():
                keyfile_path.chmod(0o666)

        # Make sure address is in bind
        if insecure_bind_port is not None:
            raw_bound = config.get("insecure_bind", [])
            if not isinstance(raw_bound, Iterable):
                raise ValueError(
                    "main.bind must be an iterable object (set in config file)!",
                )
            bound = set(raw_bound)
            bound |= {f"{ip_addr}:{insecure_bind_port}"}
            config["insecure_bind"] = bound

            # If no secure port, use bind instead
            if secure_bind_port is None:
                config["bind"] = config["insecure_bind"]
                config["insecure_bind"] = []

            insecure_locations = combine_end(
                f"http://{addr}" for addr in sorted(bound)
            )
            print(f"Serving on {insecure_locations} insecurely")

        if secure_bind_port is not None:
            raw_bound = config.get("bind", [])
            if not isinstance(raw_bound, Iterable):
                raise ValueError(
                    "main.bind must be an iterable object (set in config file)!",
                )
            bound = set(raw_bound)
            bound |= {f"{ip_addr}:{secure_bind_port}"}
            config["bind"] = bound

            secure_locations = combine_end(
                f"https://{addr}" for addr in sorted(bound)
            )
            print(f"Serving on {secure_locations} securely")

        app.config["EXPLAIN_TEMPLATE_LOADING"] = False
        app.config["QUART_AUTH_DURATION"] = 24 * 60 * 60  # 1 day

        # We want pretty html, no jank
        app.jinja_options.update(
            {
                "trim_blocks": True,
                "lstrip_blocks": True,
            },
        )

        app.add_url_rule("/<path:filename>", "static", app.send_static_file)
        app.secret_key = PEPPER

        config_obj = Config.from_mapping(config)

        print("(CTRL + C to quit)")

        trio.run(
            async_run_server,
            partial(serve, app, config_obj),
        )
    except BaseExceptionGroup as exc:
        caught = False
        for ex in exc.exceptions:
            if isinstance(ex, KeyboardInterrupt):
                print("Shutting down from keyboard interrupt")
                caught = True
                break
        if not caught:
            traceback.print_exception(exc)
            raise


DEFAULT_CONFIG_TOML: Final = """[main]
# Port server should run on.
# You might want to consider changing this to 80
port = 3004

# Port for SSL secured server to run on
#ssl_port = 443

# Helpful stack exchange website question on how to allow non root processes
# to bind to lower numbered ports
# https://superuser.com/questions/710253/allow-non-root-process-to-bind-to-port-80-and-443
# Answer I used: https://superuser.com/a/1482188/1879931

[hypercorn]
# See https://hypercorn.readthedocs.io/en/latest/how_to_guides/configuring.html#configuration-options
use_reloader = false
# SSL configuration details
#certfile = "/home/<your_username>/letsencrypt/config/live/<your_domain_name>.duckdns.org/fullchain.pem"
#keyfile = "/home/<your_username>/letsencrypt/config/live/<your_domain_name>.duckdns.org/privkey.pem"
"""


def run() -> None:
    """Run character simulator server."""
    parser = argparse.ArgumentParser(
        description="Webserver to help keep track of volunteer hours.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{__title__} v{__version__}",
        help="Show the program version and exit.",
    )
    parser.add_argument(
        "--create-default-config",
        action="store_true",
        help="Create or overwrite the default configuration file.",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Bind to localhost (127.0.0.1) instead of public ip address.",
    )

    args = parser.parse_args()

    main_config = Path(MAIN_CONFIG)
    if args.create_default_config:
        print(
            f"Creating/overwriting configuration file located at {str(MAIN_CONFIG)!r} with default...",
        )
        config_path = Path(CONFIG_PATH)
        if not config_path.exists():
            config_path.mkdir(parents=True)

        main_config.write_text(DEFAULT_CONFIG_TOML, encoding="utf-8")

        print("Action complete.")
        return

    if main_config.exists():
        print(f"Reading configuration file {str(MAIN_CONFIG)!r}...\n")

        with main_config.open("rb") as fp:
            config = tomllib.load(fp)
    else:
        print(
            f"Configuration file {str(main_config)!r} not found, loading default.",
        )
        config = tomllib.loads(DEFAULT_CONFIG_TOML)

    main_section = config.get("main", {})

    insecure_bind_port = main_section.get("port", None)
    secure_bind_port = main_section.get("ssl_port", None)

    hypercorn: dict[str, object] = config.get("hypercorn", {})

    ip_address: str | None = None
    if args.local:
        ip_address = "127.0.0.1"

    run_server(
        secure_bind_port=secure_bind_port,
        insecure_bind_port=insecure_bind_port,
        ip_addr=ip_address,
        hypercorn=hypercorn,
    )


if __name__ == "__main__":
    run()
