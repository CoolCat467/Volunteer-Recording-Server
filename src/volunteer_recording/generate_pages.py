#!/usr/bin/env python3

"""Generate pages for the volunteer recording web server.

Copyright (C) 2022-2026  CoolCat467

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

__title__ = "Generate Pages"
__author__ = "CoolCat467"
__license__ = "GNU General Public License Version 3"


import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from volunteer_recording import htmlgen, server

if TYPE_CHECKING:
    from collections.abc import Callable

REPO_TITLE: Final = "Volunteer-Recording-Server"

MODULE: Final = Path(__file__).absolute().parent
SOURCE_ROOT: Final = MODULE.parent.parent

TEMPLATE_FOLDER: Final = MODULE / "templates"
TEMPLATE_FUNCTIONS: dict[Path, Callable[[], str]] = {}
STATIC_FOLDER: Final = MODULE / "static"
STATIC_FUNCTIONS: dict[Path, Callable[[], str]] = {}


def get_author_link() -> str:
    """Return github author link."""
    return f"https://github.com/{server.__author__}"


def get_repo_link() -> str:
    """Return github repository link."""
    return f"{get_author_link()}/{REPO_TITLE}"


def save_content(path: Path, content: str) -> None:
    """Save content to given path."""
    path.write_text(content + "\n", encoding="utf-8")
    print(f"Saved content to {path}")


def save_template_as(
    filename: str,
) -> Callable[[Callable[[], str]], Callable[[], str]]:
    """Save generated template as filename."""
    path = TEMPLATE_FOLDER / f"{filename}.html.jinja"

    def function_wrapper(function: Callable[[], str]) -> Callable[[], str]:
        if path in TEMPLATE_FUNCTIONS:
            raise NameError(
                f"{filename!r} already exists as template filename",
            )
        TEMPLATE_FUNCTIONS[path] = function
        return function

    return function_wrapper


def save_static_as(
    filename: str,
) -> Callable[[Callable[[], str]], Callable[[], str]]:
    """Save generated static file as filename."""
    path = STATIC_FOLDER / filename

    def function_wrapper(function: Callable[[], str]) -> Callable[[], str]:
        if path in STATIC_FUNCTIONS:
            raise NameError(f"{filename!r} already exists as static filename")
        STATIC_FUNCTIONS[path] = function
        return function

    return function_wrapper


@save_static_as("style.css")
def generate_style_css() -> str:
    """Generate style.css static file."""
    mono = "SFMono-Regular,SF Mono,Menlo,Consolas,Liberation Mono,monospace"
    return "\n".join(
        (
            htmlgen.css(
                ("*", "*::before", "*::after"),
                box_sizing="border-box",
                font_family="Lucida Console",
            ),
            htmlgen.css(("h1", "footer"), text_align="center"),
            htmlgen.css(("html", "body"), height="100%"),
            htmlgen.css(
                "body",
                line_height=1.5,
                _webkit_font_smoothing="antialiased",
                display="flex",
                flex_direction="column",
            ),
            htmlgen.css(".content", flex=(1, 0, "auto")),
            htmlgen.css(
                ".footer",
                flex_shrink=0,
            ),
            htmlgen.css(
                ("img", "picture", "video", "canvas", "svg"),
                display="block",
                max_width="100%",
            ),
            htmlgen.css(
                ("input", "button", "textarea", "select"),
                font="inherit",
            ),
            htmlgen.css(
                ("p", "h1", "h2", "h3", "h4", "h5", "h6"),
                overflow_wrap="break-word",
            ),
            htmlgen.css(
                ("#root", "#__next"),
                isolation="isolate",
            ),
            htmlgen.css(
                "code",
                padding=("0.2em", "0.4em"),
                background_color="rgba(158,167,179,0.4)",
                border_radius="6px",
                font_family=mono,
                line_height=1.5,
            ),
            htmlgen.css(
                "::placeholder",
                font_style="italic",
            ),
            htmlgen.css(
                ".box",
                background="ghostwhite",
                padding="0.5%",
                border_radius="4px",
                border=("2px", "solid", "black"),
                margin="0.5%",
                width="fit-content",
            ),
            htmlgen.css(
                ".center",
                text_align="center",
            ),
            htmlgen.css(
                "#noticeText",
                font_size="10px",
                display="inline-block",
                white_space="nowrap",
            ),
            htmlgen.css(
                ".button_group",
                display="flex",
                flex_wrap="wrap",
                gap="0.5rem",
            ),
            htmlgen.css(
                (
                    'input[type="submit"]',
                    'button[type="submit"]',
                    ".submit_button",
                ),
                border=("1.5px", "solid", "black"),
                border_radius="4px",
                padding="0.5rem",
                margin_left="0.5rem",
                margin_right="0.5rem",
                min_width="min-content",
                text_decoration="none",
                color="inherit",
            ),
            htmlgen.css(
                (
                    "a.submit_button",
                    "a.submit_button:link",
                    "a.submit_button:visited",
                    "a.submit_button:hover",
                    "a.submit_button:active",
                ),
                text_decoration="none",
                color="inherit",
            ),
            htmlgen.css(
                ".user-table",
                border_collapse="collapse",
            ),
            htmlgen.css(
                (
                    ".user-table th",
                    ".user-table td",
                ),
                border=("1px", "solid", "black"),
                padding="8px",
                text_align="left",
            ),
            htmlgen.css(
                ".user-table th",
                background="#eee",
            ),
            htmlgen.css(
                ".user-table .submit_button",
                display="inline-block",
                margin=0,
            ),
            htmlgen.css(
                ".red-text",
                color="red",
            ),
            htmlgen.css(
                ".red-border",
                border=("2px", "solid", "red"),
            ),
            htmlgen.css(
                'button[type="submit"].red-border',
                border=("2px", "solid", "red"),
            ),
            htmlgen.css(
                ".green-border",
                border=("2px", "solid", "limegreen"),
            ),
            htmlgen.css(
                'button[type="submit"].green-border',
                border=("2px", "solid", "limegreen"),
            ),
            htmlgen.css(
                ".plain-link",
                color="inherit",
                text_decoration="none",
            ),
            htmlgen.css(
                "@media (prefers-color-scheme: dark)",
                htmlgen.css(
                    "body",
                    background_color="#181818",
                    color="#e0e0e0",
                ),
                htmlgen.css(
                    "a",
                    color="#8ab4f8",
                ),
                htmlgen.css(
                    "a:visited",
                    color="#c58af9",
                ),
                htmlgen.css(
                    "a:hover",
                    color="#aecbfa",
                    text_decoration="underline",
                ),
                htmlgen.css(
                    "a:focus-visible",
                    outline="2px solid currentColor",
                    outline_offset="3px",
                ),
                htmlgen.css(
                    ".box",
                    background_color="#1e1e1e",
                    border=("2px", "solid", "#444"),
                ),
                htmlgen.css(
                    "code",
                    background_color="rgba(255, 255, 255, 0.1)",
                ),
                htmlgen.css(
                    ("input", "button"),
                    background_color="#1e1e1e",
                    color="#e0e0e0",
                    border=("2px", "solid", "#444"),
                ),
                htmlgen.css(
                    ("input:hover", "button:hover"),
                    background_color="#4a4a4a",
                ),
                htmlgen.css(
                    ".user-table th",
                    background="#333",
                    color="#f5f5f5",
                ),
            ),
        ),
    )


@save_template_as("base")
def base_template() -> str:
    """Generate base HTML Template for application."""
    head_data = "\n".join(
        (
            htmlgen.tag(
                "link",
                rel="stylesheet",
                type_="text/css",
                href="/style.css",
            ),
            htmlgen.jinja_block("head", scoped=True),
        ),
    )

    about_link = htmlgen.create_link("/about", "About this project")

    footer = f"{server.__title__} v{server.__version__} © {server.__author__} - {about_link}"

    body_data = "\n".join(
        (
            htmlgen.wrap_tag(
                "div",
                "\n".join(
                    (
                        htmlgen.wrap_tag(
                            "h1",
                            htmlgen.jinja_expression("self.title()"),
                            False,
                        ),
                        htmlgen.jinja_block(
                            "body",
                            scoped=True,
                            required=True,
                        ),
                    ),
                ),
                class_="content",
            ),
            htmlgen.wrap_tag(
                "footer",
                "\n".join(
                    (
                        htmlgen.create_link(
                            "https://xkcd.com/1493/",
                            htmlgen.wrap_tag(
                                "i",
                                "If you're reading this, the web server was installed correctly.™",
                                block=False,
                            ),
                            class_="plain-link",
                        ),
                        htmlgen.tag("hr"),
                        htmlgen.wrap_tag(
                            "p",
                            footer,
                            block=False,
                        ),
                    ),
                ),
            ),
        ),
    )

    return htmlgen.template(
        htmlgen.jinja_block(
            "title",
            scoped=True,
            required=True,
            block=False,
        ),
        body_data,
        head=head_data,
        lang=htmlgen.jinja_block(
            "lang",
            "en",
            scoped=True,
            block=False,
        ),
    )


def template(
    body: str | None = None,
    *,
    title: str | None = None,
    head: str | None = None,
    lang: str = "en",
    extends: str = "base",
) -> str:
    """Use base HTML Template for application."""
    sections = [
        htmlgen.jinja_extends(f"{extends}.html.jinja"),
    ]

    if title is not None:
        sections.append(
            htmlgen.jinja_block("title", title, block=False, scoped=True),
        )

    if head is not None:
        sections.append(htmlgen.jinja_block("head", head, scoped=True))

    if lang != "en":
        sections.append(
            htmlgen.jinja_block("lang", lang, scoped=True, block=False),
        )

    if body is not None:
        sections.append(htmlgen.jinja_block("body", body, scoped=True))

    return "\n".join(sections)


@save_template_as("error_page")
def generate_error_page() -> str:
    """Generate error response page."""
    error_text = htmlgen.wrap_tag("p", htmlgen.jinja_expression("error_body"))
    content = "\n".join(
        (
            error_text,
            htmlgen.tag("br"),
            htmlgen.jinja_if_block(
                {
                    "return_link": "\n".join(
                        (
                            htmlgen.create_link(
                                htmlgen.jinja_expression("return_link"),
                                "Return to previous page",
                            ),
                            htmlgen.tag("br"),
                        ),
                    ),
                },
            ),
            htmlgen.create_link("/", "Return to main page"),
        ),
    )
    body = htmlgen.contain_in_box(content)
    return template(
        body,
        title=htmlgen.jinja_expression("page_title | escape"),
    )


@save_template_as("root")
def generate_root() -> str:
    """Generate / (root) GET page."""
    head = htmlgen.wrap_tag(
        "style",
        "\n".join(
            (
                htmlgen.css(
                    ".giga_button",
                    width="97vw",
                    min_height="50vh",
                    font_size="clamp(2rem,10vw,8rem)",
                    margin="0.5%",
                ),
                htmlgen.css(
                    ".text_right",
                    text_align="right",
                ),
            ),
        ),
    )

    html = "<br>\n".join(
        (
            htmlgen.create_link(
                server.SelectUserType.CHECK_IN.value,
                htmlgen.create_button(
                    "Check-in",
                    class_="giga_button submit_button",
                ),
            ),
            htmlgen.create_link(
                server.SelectUserType.CHECKOUT.value,
                htmlgen.create_button(
                    "Checkout",
                    class_="giga_button submit_button center",
                ),
            ),
            htmlgen.wrap_tag(
                "div",
                htmlgen.create_link(
                    server.SelectUserType.ADMIN_LOGIN.value,
                    "Administration login",
                ),
                class_="text_right",
            ),
        ),
    )

    return template(html, title="Volunteer Recording", head=head)


@save_template_as("return_footer")
def return_footer_page() -> str:
    """Generate return footer page."""
    return_button = htmlgen.create_link(
        htmlgen.jinja_block(
            "return_link",
            "/",
            scoped=True,
            block=False,
        ),
        htmlgen.jinja_block(
            "return_text",
            "Return to main page",
            scoped=True,
            block=False,
        ),
        class_="submit_button",
    )

    return template(return_button)


def template_return_footer(
    body: str | None = None,
    *,
    title: str | None = None,
    head: str | None = None,
    lang: str = "en",
    return_text: str | None = None,
    return_link: str | None = None,
    extends: str = "return_footer",
) -> str:
    """Use admin signout footer HTML Template for application."""
    sections = [
        template(body, title=title, head=head, lang=lang, extends=extends),
    ]

    if return_text is not None:
        sections.append(
            htmlgen.jinja_block(
                "return_text",
                return_text,
                scoped=True,
                block=False,
            ),
        )

    if return_link is not None:
        sections.append(
            htmlgen.jinja_block(
                "return_link",
                return_link,
                scoped=True,
                block=False,
            ),
        )

    return "\n".join(sections)


@save_template_as("about")
def generate_about() -> str:
    """Generate /about GET page."""
    author_sponsor_link_address = (
        f"https://github.com/sponsors/{server.__author__}"
    )

    author_link = htmlgen.create_link(get_author_link(), "link")

    project_link = htmlgen.create_link(get_repo_link(), "link")

    project_issue_link = htmlgen.create_link(
        f"{get_repo_link()}/issues",
        "link",
    )

    author_sponsor_link = htmlgen.create_link(
        author_sponsor_link_address,
        "link",
    )

    html = "\n".join(
        (
            htmlgen.wrap_tag(
                "p",
                f"This is {server.__title__} v{server.__version__}, created by {server.__author__}. This project is licensed under the {server.__license__} license.",
            ),
            htmlgen.wrap_tag(
                "p",
                f"Author's GitHub account: {author_link}",
            ),
            htmlgen.wrap_tag(
                "p",
                f"This project on GitHub: {project_link}",
            ),
            htmlgen.wrap_tag(
                "p",
                f"Submit an issue: {project_issue_link}",
            ),
            htmlgen.wrap_tag(
                "p",
                f"Sponsor {server.__author__}'s work: {author_sponsor_link}",
            ),
            htmlgen.tag("br"),
            htmlgen.jinja_super_block(),
        ),
    )

    return template_return_footer(html, title="About this Project")


@save_template_as("phone_input")
def generate_phone_input() -> str:
    """Generate phone digits input GET page."""
    head = htmlgen.wrap_tag(
        "style",
        "\n".join(
            (
                htmlgen.css(
                    (
                        ".giga_input",
                        'input[type="submit"]',
                    ),
                    width="50vw",
                    min_height="50vh",
                    font_size="clamp(2rem,10vw,8rem)",
                    margin="0.5%",
                    text_align="center",
                ),
                htmlgen.css(
                    "button",
                    display="block",
                ),
            ),
        ),
    )

    body = htmlgen.wrap_tag(
        "div",
        htmlgen.form(
            "phone_digits",
            htmlgen.input_field(
                "code",
                None,
                attrs={
                    "inputmode": "numeric",
                    "pattern": "[0-9]{4}",
                    "maxlength": "4",
                    "minlength": "4",
                    "min": 0,
                    "max": 9999,
                    "autocomplete": "off",
                    "required": True,
                    "autofocus": True,
                    "class": "giga_input",
                },
            ),
            "Submit",
        ),
        class_="center",
    )

    html = "\n".join(
        (
            body,
            htmlgen.tag("br"),
            htmlgen.jinja_super_block(),
        ),
    )

    return template_return_footer(
        html,
        title="Enter the last 4 digits of your phone number",
        head=head,
    )


@save_template_as("select_user_table")
def generate_select_user_table() -> str:
    """Generate select user table."""
    select_user_button = htmlgen.create_button(
        "Select",
        type_="submit",
        name="user_id",
        value=htmlgen.jinja_expression("user_id"),
    )

    return htmlgen.jinja_table(
        None,
        ("First Name", "Last Name", "Select"),
        htmlgen.jinja_table_row(
            ("user_id", "user"),
            "user_records",
            "\n".join(
                (
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.firstname|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.lastname|escape"),
                    ),
                    htmlgen.table_cell(
                        select_user_button,
                    ),
                ),
            ),
        ),
        class_="user-table center",
    )


@save_template_as("select_user")
def generate_select_user_get() -> str:
    """Generate select user from list GET page."""
    return_link = htmlgen.jinja_expression("return_link")

    select_user_table = htmlgen.jinja_include("select_user_table.html.jinja")

    user_list_or_message = htmlgen.jinja_if_block(
        {
            "records_exist": select_user_table,
            "create_new_user_link": htmlgen.wrap_tag(
                "p",
                "No users currently exist with the provided code. Press the button below to create one.",
                block=False,
            ),
            "": htmlgen.wrap_tag(
                "p",
                "No users currently exist with this code.",
                block=False,
            ),
        },
    )

    back_link = htmlgen.create_link(
        return_link,
        "Enter a different code",
        class_="submit_button",
    )

    create_new_user_link_endpoint = htmlgen.jinja_expression(
        "create_new_user_link",
    )

    create_new_user_link = htmlgen.create_link(
        create_new_user_link_endpoint,
        "Create a new user",
        class_="submit_button",
    )

    create_new_user_section = htmlgen.jinja_if_block(
        {"create_new_user_link": create_new_user_link},
    )

    form_content = "\n".join(
        (
            user_list_or_message,
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                f"{htmlgen.jinja_super_block()}\n{back_link}\n{create_new_user_section}",
                class_="button_group",
            ),
        ),
    )

    html = htmlgen.form("select_user", form_content)

    title_extra = htmlgen.jinja_if_block(
        {
            "create_new_user_link": " or create a new one",
        },
        block=False,
    )

    return template_return_footer(
        html,
        title=f"Select your user{title_extra}",
    )


@save_template_as("input_user_data")
def input_user_data_table() -> str:
    """Generate return footer page."""
    rows = (
        (
            htmlgen.input_field(
                "firstname",
                "First name",
                attrs={
                    "required": True,
                    "autocomplete": "off",
                    "minlength": 2,
                    "maxlength": 100,
                    "size": 30,
                    "value": htmlgen.jinja_expression(
                        "autofill_firstname|default('')",
                    ),
                },
            ),
            htmlgen.input_field(
                "lastname",
                "Last name",
                attrs={
                    "required": True,
                    "autocomplete": "off",
                    "minlength": 2,
                    "maxlength": 100,
                    "size": 30,
                    "value": htmlgen.jinja_expression(
                        "autofill_lastname|default('')",
                    ),
                },
            ),
        ),
        (
            htmlgen.input_field(
                "date_of_birth",
                "Date of birth",
                field_type="date",
                attrs={
                    "required": True,
                    "autocomplete": "off",
                    "minlength": 2,
                    "maxlength": 100,
                    "size": 30,
                    "value": htmlgen.jinja_expression(
                        "autofill_birthday|default('')",
                    ),
                },
            ),
            htmlgen.input_field(
                "code",
                "Last 4 digits of phone number",
                attrs={
                    "required": True,
                    "autocomplete": "off",
                    "inputmode": "numeric",
                    "pattern": "[0-9]{4}",
                    "maxlength": "4",
                    "minlength": "4",
                    "min": 0,
                    "max": 9999,
                    "size": 4,
                    "value": htmlgen.jinja_expression(
                        "autofill_code|default('')",
                    ),
                },
            ),
        ),
    )

    return htmlgen.render_table_rows(
        rows,
        first_is_header=False,
        cell_block=True,
    )


@save_template_as("create_user")
def generate_create_user_get() -> str:
    """Generate select user from list GET page."""
    return_link = htmlgen.jinja_expression("return_link")

    back_link = htmlgen.create_link(
        return_link,
        "Back to select user",
        class_="submit_button",
    )

    submit_button = htmlgen.create_button(
        "Create user",
        type_="submit",
    )

    input_fields_rows = htmlgen.jinja_include("input_user_data.html.jinja")

    form_content = "\n".join(
        (
            htmlgen.wrap_tag("table", input_fields_rows),
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                f"{htmlgen.jinja_super_block()}\n{back_link}\n{submit_button}",
                class_="button_group",
            ),
        ),
    )

    html = htmlgen.form("create_user", form_content)

    return template_return_footer(
        html,
        title="Create a new user",
    )


@save_template_as("checkout_select_category")
def generate_checkout_select_category() -> str:
    """Generate checkout select category GET page."""
    back_link = htmlgen.create_link(
        "/checkout",
        "Back to select user",
        class_="submit_button",
    )

    html = htmlgen.form(
        "select_category",
        "\n".join(
            (
                htmlgen.wrap_tag(
                    "p",
                    "Select the category your contributions fall under.",
                    block=False,
                ),
                htmlgen.jinja_bullet_list(
                    ("category_id", "category"),
                    "category_records",
                    htmlgen.create_button(
                        htmlgen.jinja_expression("category.title|escape"),
                        type_="submit",
                        name="category_id",
                        value=htmlgen.jinja_expression("category_id"),
                    ),
                    "not category.retired",
                ),
                htmlgen.tag("br"),
                htmlgen.wrap_tag(
                    "div",
                    f"{htmlgen.jinja_super_block()}\n{back_link}",
                    class_="button_group",
                ),
            ),
        ),
    )

    return template_return_footer(
        html,
        title="Select a Category",
    )


@save_template_as("success")
def generate_success_page() -> str:
    """Generate success response page."""
    refreshes_after = htmlgen.jinja_expression("refreshes_after|default(10)")
    return_text = htmlgen.jinja_expression(
        "return_text|default('Return to main page')",
    )
    return_link = htmlgen.jinja_expression("return_link|default('/')")
    return_link_block = htmlgen.jinja_expression("self.return_link()")
    refresh_content = f"{refreshes_after};url={return_link_block}"

    custom_css = htmlgen.css(
        ".success_check",
        display="block",
        color="#198754",
        font_size="5rem",
        line_height=1,
        margin=("1rem", "0"),
    )

    head = "\n".join(
        (
            htmlgen.tag("meta", http_equiv="refresh", content=refresh_content),
            htmlgen.wrap_tag("style", custom_css),
        ),
    )

    refresh_time_plural = htmlgen.jinja_number_plural(
        "refreshes_after|default(10)",
        "second",
    )
    refresh_time_display = f"{refreshes_after} {refresh_time_plural}"

    message_content = htmlgen.wrap_tag(
        "p",
        htmlgen.jinja_expression("message"),
        block=False,
    )
    content = "\n".join(
        (
            message_content,
            htmlgen.wrap_tag(
                "span",
                "✓",
                block=False,
                class_="success_check center",
                aria_label="Success",
            ),
            htmlgen.tag("br"),
            htmlgen.jinja_super_block(),
            htmlgen.tag("hr"),
            htmlgen.wrap_tag(
                "i",
                f"This page will automatically refresh after {refresh_time_display}.",
                block=False,
            ),
        ),
    )
    body = htmlgen.contain_in_box(content, class_="box green-border")
    return template_return_footer(
        body,
        title="Success",
        head=head,
        return_text=return_text,
        return_link=return_link,
    )


@save_template_as("prompt_password")
def generate_prompt_password_get() -> str:
    """Generate prompt password page."""
    error_message_content = htmlgen.wrap_tag(
        "i",
        htmlgen.jinja_expression("error_message"),
        block=False,
        class_="red-text",
    )

    error_message = htmlgen.jinja_if_block(
        {
            "error_message": error_message_content,
        },
    )

    back_link = htmlgen.create_link(
        "/admin-login",
        "Back to select user",
        class_="submit_button",
    )

    submit_button = htmlgen.create_button(
        "Submit",
        type_="submit",
    )

    password_field_block = htmlgen.jinja_block(
        "password_field",
        htmlgen.input_field(
            "password",
            "Password",
            field_type="password",
            attrs={
                "required": True,
                "autofocus": True,
            },
        ),
        scoped=True,
    )

    contents = "\n".join(
        (
            password_field_block,
            htmlgen.tag("br"),
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                f"{htmlgen.jinja_super_block()}\n{back_link}\n{submit_button}",
                class_="button_group",
            ),
        ),
    )

    body = "\n".join(
        (
            error_message,
            htmlgen.form(
                "password_prompt",
                contents,
            ),
        ),
    )

    return template_return_footer(
        body,
        title="Enter Password",
    )


def template_admin_signout_footer(
    body: str | None = None,
    *,
    title: str | None = None,
    head: str | None = None,
    lang: str = "en",
    sign_out_text: str = "Sign out",
    sign_out_link: str = "/admin/signout",
    extends: str = "return_footer",
) -> str:
    """Use admin signout footer HTML Template for application."""
    return template_return_footer(
        body,
        title=title,
        head=head,
        lang=lang,
        return_text=sign_out_text,
        return_link=sign_out_link,
        extends=extends,
    )


@save_template_as("admin_root")
def admin_root_get() -> str:
    """Generate admin root GET page."""
    link_list = htmlgen.contain_in_box(
        htmlgen.link_list(
            {
                "/admin/view-time-interval": "View Time Interval",
                "/admin/edit-entries": "Edit Entries",
                "/admin/edit-categories": "Edit Categories",
                "/admin/edit-user": "Edit Users",
            },
        ),
        "Actions",
    )

    body = "\n".join(
        (
            link_list,
            htmlgen.tag("br"),
            htmlgen.jinja_super_block(),
        ),
    )

    return template_admin_signout_footer(body, title="Administration Panel")


@save_template_as("admin_return_signout")
def admin_return_signout_page() -> str:
    """Generate admin return signout page."""
    return_root = htmlgen.create_link(
        "/admin",
        htmlgen.jinja_block(
            "return_admin_panel_text",
            "Return to admin panel",
            scoped=True,
            block=False,
        ),
        class_="submit_button",
    )

    body = f"{htmlgen.jinja_super_block()}\n{return_root}"

    return template_admin_signout_footer(body)


def template_admin_return_signout_footer(
    body: str | None = None,
    *,
    title: str | None = None,
    head: str | None = None,
    lang: str = "en",
    sign_out_text: str = "Sign out",
    sign_out_link: str = "/admin/signout",
    return_admin_panel_text: str | None = None,
    extends: str = "admin_return_signout",
) -> str:
    """Use admin return signout footer HTML Template for application."""
    sections = [
        template_admin_signout_footer(
            body,
            title=title,
            head=head,
            lang=lang,
            sign_out_text=sign_out_text,
            sign_out_link=sign_out_link,
            extends=extends,
        ),
    ]

    if return_admin_panel_text is not None:
        sections.append(
            htmlgen.jinja_block(
                "return_admin_panel_text",
                return_admin_panel_text,
                scoped=True,
                block=False,
            ),
        )

    return "\n".join(sections)


@save_template_as("admin_view_time_interval")
def admin_view_time_interval_get() -> str:
    """Generate admin view time interval GET page."""
    range_text = htmlgen.jinja_expression("range_text")

    autofill_range = htmlgen.jinja_for_loop(
        ("range_text",),
        (
            "week",
            "month",
            "year",
        ),
        htmlgen.create_button(
            f"This {range_text}",
            type_="submit",
            name="autofill_range_select",
            value=range_text,
        ),
    )

    autofill_range_content = "\n".join(
        (
            htmlgen.wrap_tag("p", "Autofill Range", block=False),
            autofill_range,
        ),
    )

    export_link = htmlgen.jinja_expression("export_link")

    export_csv_link = htmlgen.create_link(
        export_link,
        "Export as CSV",
        class_="submit_button",
    )

    range_selection_row = htmlgen.table_row_elements(
        (
            htmlgen.input_field(
                "start_field",
                "Start Day",
                field_name="start_day",
                field_type="date",
                attrs={
                    "autocomplete": "off",
                    "size": 30,
                    "value": htmlgen.jinja_expression("start_day"),
                },
            ),
            htmlgen.input_field(
                "end_field",
                "End Day",
                field_name="end_day",
                field_type="date",
                attrs={
                    "autocomplete": "off",
                    "size": 30,
                    "value": htmlgen.jinja_expression("end_day"),
                },
            ),
            htmlgen.create_button(
                "Submit",
                type_="submit",
            ),
            export_csv_link,
        ),
        cell_block=True,
    )

    range_selection_content = htmlgen.table(
        range_selection_row,
    )

    hours_per_user_table = htmlgen.jinja_table(
        "Hours Per User",
        ("First Name", "Last Name", "Hours"),
        htmlgen.jinja_table_row(
            ("user", "hours_fraction"),
            "time_interval_records",
            "\n".join(
                (
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.firstname|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.lastname|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression(
                            "hours_fraction|float|round(3, 'ceil')",
                        ),
                    ),
                ),
            ),
            "hours_fraction",
        ),
        class_="user-table center",
    )

    total_hours_table = htmlgen.jinja_table(
        "Total",
        ("Unique Volunteers", "Total Hours"),
        htmlgen.jinja_table_row_elements(
            ("value",),
            "(time_interval_records|map(attribute=1)|select|list|length, time_interval_records|sum(attribute=1)|float|round(3, 'ceil'))",
            htmlgen.jinja_expression("value"),
        ),
        class_="user-table center",
    )

    time_interval_records_section = htmlgen.contain_in_box(
        "\n".join(
            (
                hours_per_user_table,
                htmlgen.tag("br"),
                total_hours_table,
            ),
        ),
    )

    category_title = htmlgen.wrap_tag(
        "code",
        htmlgen.jinja_expression("category.title|escape"),
        block=False,
    )

    category_table = htmlgen.jinja_table(
        f"Hours Per User for {category_title}",
        ("First Name", "Last Name", "Hours"),
        htmlgen.jinja_table_row(
            ("user", "hours_fraction"),
            "time_interval_records",
            "\n".join(
                (
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.firstname|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.lastname|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression(
                            "hours_fraction|float|round(3, 'ceil')",
                        ),
                    ),
                ),
            ),
            "hours_fraction",
        ),
        class_="user-table center",
    )

    category_total_hours_table = htmlgen.jinja_table(
        f"Total for {category_title}",
        ("Unique Volunteers", "Total Hours"),
        htmlgen.jinja_table_row_elements(
            ("value",),
            "(time_interval_records|map(attribute=1)|select|list|length, time_interval_records|sum(attribute=1)|float|round(3, 'ceil'))",
            htmlgen.jinja_expression("value"),
        ),
        class_="user-table center",
    )

    category_table_section = "\n".join(
        (
            category_table,
            htmlgen.tag("br"),
            category_total_hours_table,
        ),
    )

    hours_per_user_categories_tables = htmlgen.jinja_for_loop(
        ("category", "time_interval_records"),
        "category_user_breakdown",
        "\n".join(
            (
                htmlgen.contain_in_box(
                    category_table_section,
                ),
                htmlgen.tag("br"),
            ),
        ),
    )

    form_content = f"{autofill_range_content}\n{range_selection_content}"

    form = htmlgen.form(
        "view_time_interval",
        form_content,
    )

    body = "\n".join(
        (
            form,
            time_interval_records_section,
            htmlgen.tag("br"),
            hours_per_user_categories_tables,
            htmlgen.wrap_tag(
                "div",
                f"{htmlgen.jinja_super_block()}\n{export_csv_link}",
                class_="button_group",
            ),
        ),
    )

    return template_admin_return_signout_footer(
        body,
        title="Administration View Time Interval Panel",
    )


@save_template_as("admin_edit_entries")
def admin_edit_entries_get() -> str:
    """Generate admin edit entries GET page."""
    unresolved_check_ins = htmlgen.jinja_expression("unresolved_check_ins")
    correct_check_ins = htmlgen.jinja_if_block(
        {
            "unresolved_check_ins": htmlgen.wrap_tag(
                "li",
                "\n".join(
                    (
                        htmlgen.create_link(
                            server.EditEntryType.CHECK_INS.value,
                            "User forgot to check in",
                            # class_="submit_button",
                        ),
                        htmlgen.tag("br"),
                        htmlgen.wrap_tag(
                            "p",
                            f"{unresolved_check_ins} entries to correct",
                        ),
                    ),
                ),
            ),
        },
    )
    unresolved_checkouts = htmlgen.jinja_expression("unresolved_checkouts")
    correct_checkouts = htmlgen.jinja_if_block(
        {
            "unresolved_checkouts": htmlgen.wrap_tag(
                "li",
                "\n".join(
                    (
                        htmlgen.create_link(
                            server.EditEntryType.CHECKOUTS.value,
                            "User forgot to checkout",
                            # class_="submit_button",
                        ),
                        htmlgen.tag("br"),
                        htmlgen.wrap_tag(
                            "p",
                            f"{unresolved_checkouts} entries to correct",
                        ),
                    ),
                ),
            ),
        },
    )
    create_new_entry = htmlgen.wrap_tag(
        "li",
        htmlgen.create_link(
            "/admin/edit-entries/create-entry/select-user",
            "Create entirely new entry",
            # class_="submit_button",
        ),
    )

    link_list = htmlgen.contain_in_box(
        htmlgen.wrap_tag(
            "ul",
            "\n".join(  # noqa: FLY002
                (
                    correct_check_ins,
                    correct_checkouts,
                    create_new_entry,
                ),
            ),
        ),
        "Actions",
    )

    body = "\n".join(
        (
            link_list,
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                htmlgen.jinja_super_block(),
                class_="button_group",
            ),
        ),
    )

    return template_admin_return_signout_footer(
        body,
        title="Administration Edit Entries Panel",
    )


@save_template_as("admin_edit_entries_select_user")
def generate_admin_edit_entries_select_user_get() -> str:
    """Generate admin edit entries select user from list GET page."""
    select_user_table = htmlgen.jinja_include("select_user_table.html.jinja")

    back_link = htmlgen.create_link(
        "/admin/edit-entries",
        "Return to edit entries panel",
        class_="submit_button",
    )

    form_content = "\n".join(
        (
            select_user_table,
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                f"{htmlgen.jinja_super_block()}\n{back_link}",
                class_="button_group",
            ),
        ),
    )

    html = htmlgen.form("select_user", form_content)

    return template_admin_return_signout_footer(
        html,
        title="Select User to Create Entry For",
    )


@save_template_as("admin_edit_entries_select_entry")
def generate_admin_edit_entries_select_entry_get() -> str:
    """Generate admin edit entries select entry from list GET page."""
    select_entry_button = htmlgen.create_button(
        "Select",
        type_="submit",
        name="select_data",
        value=htmlgen.jinja_expression("select_data"),
    )

    ##time_type = htmlgen.jinja_if_block(
    ##    {
    ##        "editing_check_ins": "Checkout",
    ##        "": "Check-in",
    ##    },
    ##    block=False,
    ##)
    ##datetime_header = f"{time_type} "

    select_entry_table = htmlgen.jinja_table(
        None,
        ("First Name", "Last Name", "Date/Time", "Select"),
        htmlgen.jinja_table_row(
            ("select_data", "user", "datetime"),
            "entry_records",
            "\n".join(
                (
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.firstname|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.lastname|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("datetime"),
                    ),
                    htmlgen.table_cell(
                        select_entry_button,
                    ),
                ),
            ),
        ),
        class_="user-table center",
    )

    back_link = htmlgen.create_link(
        "/admin/edit-entries",
        "Return to edit entries panel",
        class_="submit_button",
    )

    form_content = "\n".join(
        (
            select_entry_table,
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                f"{htmlgen.jinja_super_block()}\n{back_link}",
                class_="button_group",
            ),
        ),
    )

    html = htmlgen.form("select_entry", form_content)

    stamp_type = htmlgen.jinja_if_block(
        {
            "editing_check_ins": "Check-in",
            "": "Checkout",
        },
        block=False,
    )

    return template_admin_return_signout_footer(
        html,
        title=f"Select Unresolved {stamp_type} Entry",
    )


@save_template_as("admin_configure_entry")
def generate_admin_configure_entry_get() -> str:
    """Generate admin configure entry GET page."""
    error_message_content = htmlgen.wrap_tag(
        "i",
        htmlgen.jinja_expression("error_message"),
        block=False,
        class_="red-text",
    )

    error_message = htmlgen.jinja_if_block(
        {
            "error_message": error_message_content,
        },
    )

    help_message_content = htmlgen.wrap_tag(
        "p",
        htmlgen.jinja_expression("help_message"),
        block=False,
    )

    help_message = htmlgen.jinja_if_block(
        {
            "help_message": help_message_content,
        },
    )

    firstname = htmlgen.jinja_expression("firstname")
    lastname = htmlgen.jinja_expression("lastname")

    non_retired_select_category_options = htmlgen.jinja_for_loop(
        ("current_category_id", "category"),
        "category_records",
        htmlgen.jinja_option_tag(
            htmlgen.jinja_expression("current_category_id"),
            htmlgen.jinja_expression("category.title|escape"),
            jinja_properties=htmlgen.jinja_if_block(
                {
                    "current_category_id == category_id": 'selected="true" ',
                },
                block=False,
            ),
        ),
        "not category.retired",
    )

    retired_select_category_options = htmlgen.jinja_for_loop(
        ("current_category_id", "category"),
        "retired_category_records",
        htmlgen.jinja_option_tag(
            htmlgen.jinja_expression("current_category_id"),
            htmlgen.jinja_expression("category.title|escape"),
            jinja_properties=htmlgen.jinja_if_block(
                {
                    "current_category_id == category_id": 'selected="true" ',
                },
                block=False,
            ),
        ),
    )

    retired_categories_group = htmlgen.wrap_optgroup(
        "Retired Categories",
        retired_select_category_options,
    )

    select_category_options = "\n".join(
        (
            non_retired_select_category_options,
            htmlgen.jinja_with_block(
                htmlgen.jinja_if_block(
                    {
                        "retired_category_records": retired_categories_group,
                    },
                ),
                {
                    "retired_category_records": "category_records | selectattr('1.retired') | list",
                },
            ),
        ),
    )

    rows = (
        (
            htmlgen.wrap_tag(
                "p",
                f"First name: <code>{firstname}</code>",
                block=False,
            ),
            htmlgen.wrap_tag(
                "p",
                f"Last name: <code>{lastname}</code>",
                block=False,
            ),
            ##htmlgen.input_field(
            ##    "firstname_field",
            ##    "First name",
            ##    attrs={
            ##        "disabled": True,
            ##        "size": 30,
            ##        "value": htmlgen.jinja_expression("firstname"),
            ##    },
            ##),
            ##htmlgen.input_field(
            ##    "lastname_field",
            ##    "Last name",
            ##    attrs={
            ##        "disabled": True,
            ##        "size": 30,
            ##        "value": htmlgen.jinja_expression("lastname"),
            ##    },
            ##),
        ),
        (
            "\n".join(
                (
                    htmlgen.wrap_tag(
                        "label",
                        "Day",
                        False,
                        for_="day_field",
                    ),
                    htmlgen.jinja_arg_tag(
                        "input",
                        (
                            htmlgen.jinja_if_block(
                                {
                                    "date_disabled": 'disabled="true" ',
                                    "": 'required="true" ',
                                },
                                block=False,
                            ),
                            htmlgen.jinja_if_block(
                                {
                                    "date_min": 'min="{{ date_min }}" ',
                                },
                                block=False,
                            ),
                            htmlgen.jinja_if_block(
                                {
                                    "date_max": 'max="{{ date_max }}" ',
                                },
                                block=False,
                            ),
                        ),
                        id_="day_field",
                        type_="date",
                        name="date",
                        autocomplete="off",
                        minlength=2,
                        maxlength=20,
                        size=30,
                        value=htmlgen.jinja_expression("date"),
                    ),
                ),
            ),
            "\n".join(
                (
                    htmlgen.wrap_tag(
                        "label",
                        "Category",
                        False,
                        for_="category_field",
                    ),
                    htmlgen.jinja_wrap_tag_arg(
                        "select",
                        (
                            htmlgen.jinja_if_block(
                                {
                                    "not creating and category_id is not none": 'disabled="true" ',
                                    "": 'required="true" ',
                                },
                                block=False,
                            ),
                        ),
                        select_category_options,
                        id_="category_field",
                        name="category_id",
                    ),
                ),
            ),
        ),
        (
            "\n".join(
                (
                    htmlgen.wrap_tag(
                        "label",
                        "Check-in Time",
                        False,
                        for_="start_time_field",
                    ),
                    htmlgen.jinja_arg_tag(
                        "input",
                        (
                            htmlgen.jinja_if_block(
                                {
                                    "start_time_disabled": 'disabled="true" ',
                                    "": 'required="true" ',
                                },
                                block=False,
                            ),
                        ),
                        id_="start_time_field",
                        type_="time",
                        name="start_time",
                        autocomplete="off",
                        step=1,
                        value=htmlgen.jinja_expression("start_time"),
                    ),
                ),
            ),
            "\n".join(
                (
                    htmlgen.wrap_tag(
                        "label",
                        "Checkout Time",
                        False,
                        for_="end_time_field",
                    ),
                    htmlgen.jinja_arg_tag(
                        "input",
                        (
                            htmlgen.jinja_if_block(
                                {
                                    "end_time_disabled": 'disabled="true" ',
                                    "": 'required="true" ',
                                },
                                block=False,
                            ),
                        ),
                        id_="end_time_field",
                        type_="time",
                        name="end_time",
                        autocomplete="off",
                        step=1,
                        value=htmlgen.jinja_expression("end_time"),
                    ),
                ),
            ),
        ),
    )

    entry_table_rows = htmlgen.render_table_rows(
        rows,
        first_is_header=False,
        cell_block=True,
    )

    entry_information_table = htmlgen.table(entry_table_rows)

    creat_resolv = htmlgen.jinja_if_block(
        {
            "creating": "creat",
            "": "resolv",
        },
        block=False,
    )

    create_resolve = f"{creat_resolv}e"

    return_button = htmlgen.create_link(
        htmlgen.jinja_expression("return_link"),
        f"Return to {create_resolve} entry panel without saving",
        class_="submit_button",
    )

    permanently_delete_button = htmlgen.jinja_if_block(
        {
            "not creating": htmlgen.create_button(
                "<b>Permanently</b> delete entry",
                type_="submit",
                name="permanently_delete",
                class_="red-border",
            ),
        },
    )

    update_create = htmlgen.jinja_if_block(
        {
            "creating": "Create entry",
            "": "Update entry and resolve",
        },
        block=False,
    )

    submit_button = htmlgen.create_button(
        update_create,
        type_="submit",
    )

    form = htmlgen.form(
        "entry_information",
        "\n".join(
            (
                entry_information_table,
                help_message,
                htmlgen.tag("br"),
                htmlgen.wrap_tag(
                    "div",
                    f"{htmlgen.jinja_super_block()}\n{return_button}\n{permanently_delete_button}\n{submit_button}",
                    class_="button_group",
                ),
            ),
        ),
    )

    html = f"{error_message}\n{form}"

    return template_admin_return_signout_footer(
        html,
        title="Entry Information",
    )


@save_template_as("admin_edit_categories")
def generate_admin_edit_categories_get() -> str:
    """Generate admin list categories GET page."""
    select_entry_button = htmlgen.create_button(
        "Select",
        type_="submit",
        name="category_id",
        value=htmlgen.jinja_expression("category_id"),
    )

    categories_table = htmlgen.jinja_table(
        None,
        ("Category Title", "Retired", "Select"),
        htmlgen.jinja_table_row(
            ("category_id", "category"),
            "category_records",
            "\n".join(
                (
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("category.title|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.wrap_tag(
                            "code",
                            htmlgen.jinja_expression("category.retired"),
                            block=False,
                        ),
                    ),
                    htmlgen.table_cell(
                        select_entry_button,
                    ),
                ),
            ),
        ),
        class_="user-table center",
    )

    create_new_category_link = htmlgen.create_link(
        "/admin/create-category",
        "Create new category",
        class_="submit_button",
    )

    html = htmlgen.form(
        "select_category",
        "\n".join(
            (
                categories_table,
                htmlgen.tag("br"),
                htmlgen.wrap_tag(
                    "div",
                    f"{htmlgen.jinja_super_block()}\n{create_new_category_link}",
                    class_="button_group",
                ),
            ),
        ),
    )

    return template_admin_return_signout_footer(
        html,
        title="Select a Category to Modify",
    )


@save_template_as("admin_edit_category")
def generate_admin_edit_category_get() -> str:
    """Generate admin edit category GET page."""
    retired_checkbox = "\n".join(
        (
            htmlgen.wrap_tag(
                "label",
                "Retired",
                False,
                for_="retired_checkbox",
            ),
            htmlgen.jinja_checkbox(
                "autofill_retired",
                id_="retired_checkbox",
                name="retired",
            ),
        ),
    )

    retired_section = htmlgen.jinja_if_block(
        {
            "allowed_retire or autofill_retired": retired_checkbox,
            "": htmlgen.wrap_tag(
                "p",
                "Not allowed to retire the sole non-retired category.",
                block=False,
            ),
        },
    )

    title_text_input = htmlgen.input_field(
        "title",
        "Title",
        attrs={
            "value": htmlgen.jinja_expression("autofill_title|escape"),
            "required": True,
            "minlength": 3,
            "size": 30,
        },
    )

    back_link = htmlgen.create_link(
        "/admin/edit-categories",
        "Return to category list without saving",
        class_="submit_button",
    )

    save_title = htmlgen.jinja_if_block(
        {
            "creating": "Create new category",
            "": "Save changes",
        },
    )

    submit_button = htmlgen.create_button(
        save_title,
        type_="submit",
    )

    form_content = "\n".join(
        (
            title_text_input,
            htmlgen.tag("br"),
            retired_section,
            htmlgen.tag("br"),
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                f"{htmlgen.jinja_super_block()}\n{back_link}\n{submit_button}",
                class_="button_group",
            ),
        ),
    )

    html = htmlgen.form("modify_category", form_content)

    return template_admin_return_signout_footer(
        html,
        title="Edit Category",
        sign_out_text="Sign out without saving",
        return_admin_panel_text="Return to admin panel without saving",
    )


@save_template_as("admin_select_edit_user")
def generate_admin_edit_user_get() -> str:
    """Generate admin select edit user from list GET page."""
    user_id = htmlgen.jinja_expression("user_id")

    select_user_button = htmlgen.create_link(
        f"/admin/edit-user/{user_id}",
        "Edit",
        class_="submit_button",
    )

    user_table = htmlgen.jinja_table(
        None,  # htmlgen.wrap_tag("h2", "User List", block=False),
        (
            "First Name",
            "Last Name",
            "Date of Birth",
            "Code",
            "Retired",
            "Admin",
            "Select",
        ),
        htmlgen.jinja_table_row(
            ("user_id", "user"),
            "user_records",
            "\n".join(
                (
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.firstname|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression("user.lastname|escape"),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression(
                            "user.date_of_birth.isoformat()",
                        ),
                    ),
                    htmlgen.table_cell(
                        htmlgen.jinja_expression('"%04d"|format(user.code)'),
                    ),
                    htmlgen.table_cell(
                        htmlgen.wrap_tag(
                            "code",
                            htmlgen.jinja_expression("user.retired"),
                            block=False,
                        ),
                    ),
                    htmlgen.table_cell(
                        htmlgen.wrap_tag(
                            "code",
                            htmlgen.jinja_expression("user.is_admin"),
                            block=False,
                        ),
                    ),
                    htmlgen.table_cell(
                        select_user_button,
                    ),
                ),
            ),
        ),
        class_="user-table center",
    )

    html = "\n".join(
        (
            user_table,
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                htmlgen.jinja_super_block(),
                class_="button_group",
            ),
        ),
    )

    return template_admin_return_signout_footer(
        html,
        title="Edit Users",
    )


@save_template_as("admin_edit_user")
def generate_admin_edit_user_modify_user_get() -> str:
    """Generate admin edit user GET page."""
    retired_checkbox = "\n".join(
        (
            htmlgen.wrap_tag(
                "label",
                "Retired",
                False,
                for_="retired_checkbox",
            ),
            htmlgen.jinja_checkbox(
                "autofill_retired|default(false)",
                jinja_properties=(
                    htmlgen.jinja_if_block(
                        {
                            "self_modification": 'disabled="true" ',
                        },
                        block=False,
                    ),
                ),
                id_="retired_checkbox",
                name="retired",
            ),
        ),
    )

    is_admin = htmlgen.wrap_tag(
        "code",
        htmlgen.jinja_expression("is_admin"),
        block=False,
    )

    current_admin_status_message = htmlgen.wrap_tag(
        "p",
        f"Is Admin: {is_admin}",
        block=False,
    )

    change_password_button = htmlgen.jinja_if_block(
        {
            "is_admin": htmlgen.create_button(
                "Change Password",
                type_="submit",
                name="change_password",
            ),
        },
    )

    toggle_admin_button = htmlgen.jinja_if_block(
        {
            "self_modification": htmlgen.wrap_tag(
                "p",
                "Changing your own privileges is forbidden.",
            ),
            "is_admin": htmlgen.create_button(
                "Revoke Administrator Privileges",
                type_="submit",
                name="toggle_admin",
            ),
            "": htmlgen.create_button(
                "Grant Administrator Privileges",
                type_="submit",
                name="toggle_admin",
                class_="red-border",
            ),
        },
    )

    row1_elements = (
        retired_checkbox,
        current_admin_status_message,
    )
    row2 = htmlgen.table_row(
        "\n".join(
            (
                htmlgen.table_cell(change_password_button),
                htmlgen.table_cell(toggle_admin_button, block=True),
            ),
        ),
    )

    input_fields_rows = "\n".join(
        (
            htmlgen.jinja_include("input_user_data.html.jinja"),
            htmlgen.table_row_elements(
                row1_elements,
                cell_block=True,
            ),
            row2,
        ),
    )

    return_link = htmlgen.jinja_expression("return_link")

    back_link = htmlgen.create_link(
        return_link,
        "Return to user list without saving",
        class_="submit_button",
    )

    submit_button = htmlgen.create_button(
        "Save Changes",
        type_="submit",
    )

    form_content = "\n".join(
        (
            htmlgen.wrap_tag("table", input_fields_rows),
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                f"{htmlgen.jinja_super_block()}\n{back_link}\n{submit_button}",
                class_="button_group",
            ),
        ),
    )

    self_modification_warning = htmlgen.jinja_if_block(
        {
            "self_modification": htmlgen.wrap_tag(
                "p",
                " ".join(
                    """Some options are forbidden from being changed for
the currently logged in user for system integrity purposes. Have another
administrator change them on your behalf.""".splitlines(),
                ),
                block=False,
            ),
        },
    )

    html = "\n".join(
        (
            self_modification_warning,
            htmlgen.form("modify_user", form_content),
        ),
    )

    return template_admin_return_signout_footer(
        html,
        title="Edit User",
        sign_out_text="Sign out without saving",
        return_admin_panel_text="Return to admin panel without saving",
    )


@save_template_as("prompt_new_password")
def generate_admin_edit_user_new_password_get() -> str:
    """Generate prompt new password page."""
    user_id = htmlgen.jinja_expression("user_id")

    back_link = htmlgen.create_link(
        f"/admin/edit-user/{user_id}",
        "Back to edit user without saving",
        class_="submit_button",
    )

    submit_button = htmlgen.wrap_tag(
        "button",
        "Submit",
        block=False,
        type_="submit",
    )

    password_field_block = htmlgen.jinja_block(
        "password_field",
        htmlgen.input_field(
            "new_password",
            "Password",
            attrs={
                "required": True,
                "autofocus": True,
                "minlength": 5,
                "maxlength": 128,
                "autocomplete": "new-password",
                "pattern": server.PASSWORD_REGEX_STR,
                "title": "Use at least 12 characters, including an uppercase letter, a lowercase letter, and a special character.",
            },
        ),
        scoped=True,
    )

    contents = "\n".join(
        (
            password_field_block,
            htmlgen.tag("br"),
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "i",
                "Passwords must be at least twelve characters long and include an uppercase letter, a lowercase letter, and a special character.",
                block=False,
            ),
            htmlgen.tag("br"),
            htmlgen.tag("br"),
            htmlgen.wrap_tag(
                "div",
                f"{htmlgen.jinja_super_block()}\n{back_link}\n{submit_button}",
                class_="button_group",
            ),
        ),
    )

    change_type = htmlgen.jinja_if_block(
        {
            "update_password": "enter a new",
            "": "set a",
        },
        block=False,
    )

    extra = htmlgen.jinja_if_block(
        {
            "not update_password": " Leaving this page will abort granting administrator privileges.",
        },
        block=False,
    )

    body = htmlgen.contain_in_box(
        "\n".join(
            (
                htmlgen.wrap_tag(
                    "p",
                    f"Changes from the prior screen have been saved. Please {change_type} password for this user.{extra}",
                    block=False,
                ),
                htmlgen.form(
                    "new_password_prompt",
                    contents,
                ),
            ),
        ),
    )

    change_title = htmlgen.jinja_if_block(
        {
            "update_password": "Change",
            "": "Set",
        },
        block=False,
    )

    return template_admin_return_signout_footer(
        body,
        title=f"{change_title} Password",
    )


def matches_disk_files(new_files: dict[Path, str]) -> bool:
    """Return if all new file contents match old file contents.

    Copied from src/trio/_tools/gen_exports.py, dual licensed under
    MIT and APACHE2.
    """
    for path, new_source in new_files.items():
        if not path.exists():
            return False
        # Strip trailing newline `save_content` adds.
        old_source = path.read_text(encoding="utf-8")[:-1]
        if old_source != new_source:
            return False
    return True


def process(do_test: bool) -> int:
    """Generate all page templates and static files. Return exit code."""
    new_files: dict[Path, str] = {}
    for filename, function in TEMPLATE_FUNCTIONS.items():
        new_files[filename] = function()
    for filename, function in STATIC_FUNCTIONS.items():
        new_files[filename] = function()

    matches_disk = matches_disk_files(new_files)

    if do_test:
        if not matches_disk:
            print("Generated sources are outdated. Please regenerate.")
            return 1
    elif not matches_disk:
        for path, new_source in new_files.items():
            save_content(path, new_source)
        print("\nRegenerated sources successfully.")
        # With pre-commit integration, show that we edited files.
        return 1
    print("Generated sources are up to date.")
    return 0


def run() -> int:
    """Regenerate all generated files."""
    parser = argparse.ArgumentParser(
        description="Generate static and template files",
    )
    parser.add_argument(
        "--test",
        "-t",
        action="store_true",
        help="test if code is still up to date",
    )
    parsed_args = parser.parse_args()

    # Double-check we found the right directory
    assert (SOURCE_ROOT / "LICENSE").exists()

    return process(do_test=parsed_args.test)


if __name__ == "__main__":
    print(f"{__title__}\nProgrammed by {__author__}.\n")
    sys.exit(run())
