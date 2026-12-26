# -*- coding: utf-8 -*-
"""
Sistema de diseño visual de Control de Inventario MASG.
Replica la paleta azul noche y acentos modernos del video en Flet 1.1.2.
"""

from __future__ import annotations

import flet as ft

# Paleta del video
BG_DARK = "#090E1C"
BG_SIDEBAR = "#0D1529"
CARD_BG = "#131C31"
CARD_BG_ALT = "#18233C"
CARD_BORDER = "#2B3D63"
HEADER_BG = "#16213A"

BLUE = "#3B82F6"
BLUE_EXCEL = "#4472C4"
CYAN = "#38BDF8"
EMERALD = "#22C55E"
AMBER = "#F59E0B"
RED = "#EF4444"
RED_BG = "#2A1420"
GREEN_BG = "#0F2922"
BLUE_BG = "#13284A"

TEXT_WHITE = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
TEXT_DIM = "#64748B"


def logo_mark(size: int = 46) -> ft.Container:
    """Isotipo de 3 barras ascendentes + acento azul #4472C4 igual al video."""
    bw = max(5, int(size * 0.14))
    return ft.Container(
        width=size,
        height=size,
        border_radius=max(10, int(size * 0.25)),
        bgcolor=BLUE_EXCEL,
        border=ft.Border.all(2, CYAN),
        alignment=ft.Alignment.CENTER,
        content=ft.Row(
            spacing=max(2, int(size * 0.06)),
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.END,
            controls=[
                ft.Container(width=bw, height=int(size * 0.24), bgcolor=TEXT_WHITE, border_radius=3),
                ft.Container(width=bw, height=int(size * 0.39), bgcolor="#BAE6FD", border_radius=3),
                ft.Container(width=bw, height=int(size * 0.56), bgcolor=EMERALD, border_radius=3),
            ],
        ),
    )


def badge(text: str, color: str = BLUE, bg: str | None = None) -> ft.Container:
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
        border_radius=20,
        bgcolor=bg or ft.Colors.with_opacity(0.16, color),
        border=ft.Border.all(1, color),
        content=ft.Text(text, size=11, weight=ft.FontWeight.W_600, color=color),
    )


def card(content: ft.Control, border_color: str = CARD_BORDER, bgcolor: str = CARD_BG, padding: int = 16, expand: bool | int | None = None) -> ft.Container:
    return ft.Container(
        bgcolor=bgcolor,
        border_radius=16,
        border=ft.Border.all(1.2, border_color),
        padding=ft.Padding.all(padding),
        expand=expand,
        content=content,
    )


def kpi_card(
    label: str,
    value: str,
    accent: str = BLUE,
    value_color: str = TEXT_WHITE,
    icon: ft.IconData | None = None,
    compact: bool = False,
    expand: bool | int | None = True,
) -> ft.Container:
    header_row = [ft.Text(label, size=12 if compact else 13, color=TEXT_MUTED, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True)]
    if icon is not None:
        header_row.append(ft.Icon(icon, size=18 if compact else 20, color=accent))
    return ft.Container(
        bgcolor=CARD_BG_ALT,
        border_radius=16,
        border=ft.Border.all(1.5, accent),
        padding=ft.Padding.symmetric(horizontal=14 if compact else 18, vertical=12 if compact else 16),
        expand=expand,
        content=ft.Column(
            spacing=6 if compact else 8,
            tight=True,
            controls=[
                ft.Row(controls=header_row, alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Text(
                    value,
                    size=20 if compact else 25,
                    weight=ft.FontWeight.BOLD,
                    color=value_color,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
        ),
    )


def styled_input(
    label: str,
    value: str = "",
    hint: str = "",
    width: int | None = None,
    expand: bool | int | None = None,
    keyboard_type: ft.KeyboardType | None = None,
    prefix_icon: ft.IconData | None = None,
    on_change=None,
    on_submit=None,
    dense: bool = True,
) -> ft.TextField:
    return ft.TextField(
        label=label,
        value=value,
        hint_text=hint,
        width=width,
        expand=expand,
        dense=dense,
        keyboard_type=keyboard_type,
        prefix_icon=prefix_icon,
        bgcolor=BG_DARK,
        color=TEXT_WHITE,
        border_color=CARD_BORDER,
        focused_border_color=CYAN,
        label_style=ft.TextStyle(color=TEXT_MUTED, size=13),
        hint_style=ft.TextStyle(color=TEXT_DIM, size=13),
        border_radius=12,
        on_change=on_change,
        on_submit=on_submit,
    )


def styled_dropdown(
    label: str,
    options: list[tuple[str, str]],
    value: str | None = None,
    width: int | None = None,
    expand: bool | int | None = None,
    on_select=None,
) -> ft.Dropdown:
    return ft.Dropdown(
        label=label,
        value=value,
        width=width,
        expand=expand,
        dense=True,
        bgcolor=CARD_BG_ALT,
        color=TEXT_WHITE,
        fill_color=BG_DARK,
        filled=True,
        label_style=ft.TextStyle(color=TEXT_MUTED, size=13),
        options=[ft.DropdownOption(key=k, text=t) for k, t in options],
        on_select=on_select,
    )


def primary_button(text: str, icon: ft.IconData | None = None, on_click=None, bgcolor: str = BLUE, color: str = TEXT_WHITE, expand: bool | int | None = None) -> ft.Button:
    return ft.Button(
        content=text,
        icon=icon,
        bgcolor=bgcolor,
        color=color,
        expand=expand,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=12),
            padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        ),
        on_click=on_click,
    )


def outline_button(text: str, icon: ft.IconData | None = None, on_click=None, color: str = CYAN, expand: bool | int | None = None) -> ft.OutlinedButton:
    return ft.OutlinedButton(
        content=text,
        icon=icon,
        expand=expand,
        style=ft.ButtonStyle(
            color=color,
            side=ft.BorderSide(1.2, color),
            shape=ft.RoundedRectangleBorder(radius=12),
            padding=ft.Padding.symmetric(horizontal=14, vertical=11),
        ),
        on_click=on_click,
    )


def show_snack(page: ft.Page, message: str, color: str = EMERALD) -> None:
    sb = ft.SnackBar(
        content=ft.Text(message, color=TEXT_WHITE, weight=ft.FontWeight.W_500),
        bgcolor=color,
        show_close_icon=True,
    )
    page.show_dialog(sb)


def setup_page_theme(page: ft.Page) -> None:
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BG_DARK
    page.theme = ft.Theme(
        color_scheme_seed=BLUE,
        scaffold_bgcolor=BG_DARK,
        visual_density=ft.VisualDensity.COMPACT,
    )
