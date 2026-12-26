# -*- coding: utf-8 -*-
"""
Control de Inventario MASG — Versión Android (Flet 1.1.2)
Diseño táctil vertical 9:16 con la estética azul noche del video.
Misma lógica SQLite multi-empresa y 12 monedas, sin pantalla de licencia.
"""

from __future__ import annotations

import os
import flet as ft

from core import MONEDAS, InventoryCore
from theme import (
    AMBER,
    BG_DARK,
    BG_SIDEBAR,
    BLUE,
    BLUE_BG,
    BLUE_EXCEL,
    CARD_BG,
    CARD_BG_ALT,
    CARD_BORDER,
    CYAN,
    EMERALD,
    GREEN_BG,
    HEADER_BG,
    RED,
    RED_BG,
    TEXT_DIM,
    TEXT_MUTED,
    TEXT_WHITE,
    badge,
    card,
    kpi_card,
    logo_mark,
    outline_button,
    primary_button,
    setup_page_theme,
    show_snack,
    styled_dropdown,
    styled_input,
)

TAB_TITLES = {
    "panel": "Panel",
    "productos": "Productos",
    "entradas": "Entradas",
    "ventas": "Ventas",
    "movimientos": "Movimientos",
    "proveedores": "Proveedores",
    "sin_movimiento": "Sin movimiento",
    "kardex": "Kardex",
}

BOTTOM_TABS = ["panel", "productos", "entradas", "ventas"]


class AndroidApp:
    def __init__(self, page: ft.Page):
        self.page = page
        self.core = InventoryCore()
        self.current_tab = "panel"
        self.file_picker = ft.FilePicker()
        self.page.services.append(self.file_picker)

        setup_page_theme(page)
        page.title = "Inventario MASG — Android"
        page.padding = 0
        page.spacing = 0
        # Vista vertical tipo teléfono al probar en PC; en Android ocupa toda la pantalla
        page.window.width = 430
        page.window.height = 880
        page.window.min_width = 340
        page.window.min_height = 640

        self.show_company_selector()

    # ------------------------------------------------------------------
    # Exportar Excel / Importar CSV
    # ------------------------------------------------------------------

    async def export_excel_async(self, nombre_base: str, titulo: str, headers: list[str], rows: list[tuple]):
        data = self.core.generar_excel_bytes(titulo, headers, rows)
        try:
            saved = await self.file_picker.save_file(
                dialog_title="Guardar Excel",
                file_name=f"{nombre_base}.xlsx",
                allowed_extensions=["xlsx"],
                src_bytes=data,
            )
            if saved:
                show_snack(self.page, f"Excel guardado: {os.path.basename(saved)}", BLUE_EXCEL)
        except Exception:
            path = self.core.guardar_excel_local(nombre_base, titulo, headers, rows)
            show_snack(self.page, f"Guardado en: {path}", BLUE_EXCEL)

    async def import_csv_async(self, on_done):
        try:
            files = await self.file_picker.pick_files(
                dialog_title="Importar CSV",
                allowed_extensions=["csv", "txt"],
                allow_multiple=False,
            )
            if not files:
                return
            f = files[0]
            if not f.path:
                show_snack(self.page, "No se pudo leer el archivo.", RED)
                return
            ins, omi, errs = self.core.importar_productos_archivo(f.path)
            show_snack(self.page, f"Importados: {ins}  •  Omitidos: {omi}", EMERALD if not errs else AMBER)
            on_done()
        except Exception as e:
            show_snack(self.page, f"Error: {e}", RED)

    # ------------------------------------------------------------------
    # Selector de empresa móvil
    # ------------------------------------------------------------------

    def show_company_selector(self):
        self.page.controls.clear()
        self.page.navigation_bar = None
        empresas = self.core.listar_empresas()

        def open_emp(eid: str):
            self.core.seleccionar_empresa(eid)
            self.show_workspace()

        def create_demo(_):
            self.core.crear_empresa_demo()
            show_snack(self.page, "Empresa demo lista", EMERALD)
            self.show_workspace()

        def open_new_dialog(_):
            f_nom = styled_input("Nombre de empresa *", expand=True)
            f_raz = styled_input("Razón social", expand=True)
            f_mon = styled_dropdown(
                "Moneda",
                options=[(k, f"{k} ({v})") for k, v in MONEDAS.items()],
                value="USD",
                expand=True,
            )

            def crear(_):
                try:
                    self.core.crear_empresa(f_nom.value or "", f_raz.value or "", "", "", f_mon.value or "USD")
                    self.page.pop_dialog()
                    show_snack(self.page, "Empresa creada", EMERALD)
                    self.show_workspace()
                except Exception as ex:
                    show_snack(self.page, str(ex), RED)

            self.page.show_dialog(
                ft.AlertDialog(
                    modal=True,
                    bgcolor=CARD_BG,
                    title=ft.Text("Nueva empresa", weight=ft.FontWeight.BOLD, color=TEXT_WHITE),
                    content=ft.Column(tight=True, spacing=12, controls=[f_nom, f_raz, f_mon]),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=lambda _: self.page.pop_dialog()),
                        primary_button("Crear", ft.Icons.ADD_ROUNDED, on_click=crear, bgcolor=EMERALD, color=BG_DARK),
                    ],
                )
            )

        emp_cards: list[ft.Control] = []
        if not empresas:
            emp_cards.append(
                card(
                    ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=8,
                        controls=[
                            ft.Icon(ft.Icons.STOREFRONT_OUTLINED, size=40, color=TEXT_DIM),
                            ft.Text("Sin empresas todavía", size=14, color=TEXT_MUTED),
                            ft.Text("Crea una nueva o carga la demo.", size=12, color=TEXT_DIM),
                        ],
                    ),
                    padding=20,
                )
            )
        for emp in empresas:
            sim = MONEDAS.get(emp["moneda"], "$")
            emp_cards.append(
                ft.Container(
                    bgcolor=CARD_BG_ALT,
                    border_radius=14,
                    border=ft.Border.all(1.2, CARD_BORDER),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=14),
                    ink=True,
                    on_click=lambda _, eid=emp["id"]: open_emp(eid),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Row(
                                spacing=12,
                                expand=True,
                                controls=[
                                    ft.Icon(ft.Icons.STORAGE_ROUNDED, color=CYAN, size=24),
                                    ft.Column(
                                        spacing=2,
                                        tight=True,
                                        expand=True,
                                        controls=[
                                            ft.Text(emp["nombre"], size=15, weight=ft.FontWeight.W_600, color=TEXT_WHITE, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                                            ft.Text("SQLite local", size=11, color=TEXT_MUTED),
                                        ],
                                    ),
                                ],
                            ),
                            ft.Row(spacing=6, controls=[badge(f"{emp['moneda']} {sim}", EMERALD), ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color=TEXT_MUTED, size=20)]),
                        ],
                    ),
                )
            )

        self.page.add(
            ft.SafeArea(
                expand=True,
                content=ft.Column(
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=16,
                    controls=[
                        ft.Container(height=28),
                        logo_mark(76),
                        ft.Text("Control de Inventario", size=24, weight=ft.FontWeight.BOLD, color=TEXT_WHITE),
                        ft.Text("MASG  •  ANDROID", size=13, weight=ft.FontWeight.BOLD, color=CYAN),
                        badge("100% Offline  •  12 monedas", EMERALD),
                        ft.Container(
                            padding=ft.Padding.symmetric(horizontal=18),
                            content=ft.Column(
                                spacing=12,
                                controls=[
                                    ft.Text("Selecciona una empresa", size=14, color=TEXT_MUTED),
                                    *emp_cards,
                                    ft.Container(height=6),
                                    primary_button("Nueva empresa", ft.Icons.ADD_BUSINESS_ROUNDED, on_click=open_new_dialog, bgcolor=EMERALD, color=BG_DARK, expand=True),
                                    outline_button("Crear empresa demo", ft.Icons.AUTO_AWESOME_ROUNDED, on_click=create_demo, color=CYAN, expand=True),
                                ],
                            ),
                        ),
                        ft.Container(height=24),
                    ],
                ),
            )
        )
        self.page.update()

    # ------------------------------------------------------------------
    # Workspace móvil (Header + Scroll + Bottom NavigationBar)
    # ------------------------------------------------------------------

    def show_workspace(self):
        self.page.controls.clear()
        emp = self.core.empresa_actual or {"nombre": "Empresa", "moneda": "USD"}
        self.header_title = ft.Text(TAB_TITLES[self.current_tab], size=17, weight=ft.FontWeight.BOLD, color=TEXT_WHITE)
        self.body_area = ft.Container(expand=True, padding=ft.Padding.symmetric(horizontal=14, vertical=12))

        header = ft.Container(
            bgcolor=HEADER_BG,
            border=ft.Border.only(bottom=ft.BorderSide(1, CARD_BORDER)),
            padding=ft.Padding.symmetric(horizontal=14, vertical=10),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Row(
                        spacing=10,
                        expand=True,
                        controls=[
                            logo_mark(34),
                            ft.Column(
                                spacing=0,
                                tight=True,
                                expand=True,
                                controls=[
                                    self.header_title,
                                    ft.Text(f"{emp['nombre']} ({emp['moneda']})", size=11, color=CYAN, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                                ],
                            ),
                        ],
                    ),
                    ft.Row(
                        spacing=0,
                        controls=[
                            ft.IconButton(icon=ft.Icons.BACKUP_ROUNDED, icon_size=20, icon_color=TEXT_MUTED, tooltip="Respaldar", on_click=lambda _: self._manual_backup()),
                            ft.IconButton(icon=ft.Icons.REFRESH_ROUNDED, icon_size=20, icon_color=CYAN, tooltip="Actualizar", on_click=lambda _: self.switch_tab(self.current_tab)),
                        ],
                    ),
                ],
            ),
        )

        def on_nav_change(e):
            idx = e.control.selected_index
            if idx < 4:
                self.switch_tab(BOTTOM_TABS[idx])
            else:
                self._open_more_menu()

        self.nav_bar = ft.NavigationBar(
            bgcolor=BG_SIDEBAR,
            indicator_color=BLUE_BG,
            selected_index=BOTTOM_TABS.index(self.current_tab) if self.current_tab in BOTTOM_TABS else 4,
            on_change=on_nav_change,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.DASHBOARD_OUTLINED, selected_icon=ft.Icons.DASHBOARD_ROUNDED, label="Panel"),
                ft.NavigationBarDestination(icon=ft.Icons.INVENTORY_2_OUTLINED, selected_icon=ft.Icons.INVENTORY_2_ROUNDED, label="Productos"),
                ft.NavigationBarDestination(icon=ft.Icons.ADD_BOX_OUTLINED, selected_icon=ft.Icons.ADD_BOX_ROUNDED, label="Entradas"),
                ft.NavigationBarDestination(icon=ft.Icons.POINT_OF_SALE_OUTLINED, selected_icon=ft.Icons.POINT_OF_SALE_ROUNDED, label="Ventas"),
                ft.NavigationBarDestination(icon=ft.Icons.APPS_ROUNDED, selected_icon=ft.Icons.APPS_ROUNDED, label="Más"),
            ],
        )
        self.page.navigation_bar = self.nav_bar
        self.page.add(ft.SafeArea(expand=True, content=ft.Column(expand=True, spacing=0, controls=[header, self.body_area])))
        self.switch_tab(self.current_tab)

    def _manual_backup(self):
        dest = self.core.respaldar_db()
        show_snack(self.page, f"Respaldo listo ({self.core.contar_respaldos()}/10)" if dest else "Error al respaldar", EMERALD if dest else RED)

    def _open_more_menu(self):
        def go(tab_id: str):
            self.page.pop_dialog()
            self.switch_tab(tab_id)

        def switch_emp(_):
            self.page.pop_dialog()
            self.show_company_selector()

        def menu_item(title: str, sub: str, icon: ft.IconData, color: str, on_click):
            return ft.Container(
                bgcolor=CARD_BG_ALT,
                border_radius=12,
                border=ft.Border.all(1, CARD_BORDER),
                padding=ft.Padding.symmetric(horizontal=14, vertical=11),
                ink=True,
                on_click=on_click,
                content=ft.Row(
                    spacing=12,
                    controls=[
                        ft.Icon(icon, color=color, size=22),
                        ft.Column(spacing=1, tight=True, expand=True, controls=[ft.Text(title, size=14, weight=ft.FontWeight.W_600, color=TEXT_WHITE), ft.Text(sub, size=11, color=TEXT_MUTED)]),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color=TEXT_DIM, size=18),
                    ],
                ),
            )

        self.page.show_dialog(
            ft.AlertDialog(
                bgcolor=CARD_BG,
                title=ft.Text("Más módulos", weight=ft.FontWeight.BOLD, color=TEXT_WHITE),
                content=ft.Column(
                    tight=True,
                    spacing=8,
                    controls=[
                        menu_item("Movimientos", "Historial de entradas y salidas", ft.Icons.SWAP_HORIZ_ROUNDED, BLUE, lambda _: go("movimientos")),
                        menu_item("Proveedores", "Directorio de contactos", ft.Icons.LOCAL_SHIPPING_ROUNDED, CYAN, lambda _: go("proveedores")),
                        menu_item("Sin movimiento", "Detecta capital detenido (30d)", ft.Icons.HOURGLASS_BOTTOM_ROUNDED, AMBER, lambda _: go("sin_movimiento")),
                        menu_item("Kardex", "Trazabilidad por producto", ft.Icons.RECEIPT_LONG_ROUNDED, EMERALD, lambda _: go("kardex")),
                        ft.Divider(height=6, color=CARD_BORDER),
                        menu_item("Cambiar empresa", f"Respaldos: {self.core.contar_respaldos()}/10", ft.Icons.SWITCH_ACCOUNT_ROUNDED, TEXT_MUTED, switch_emp),
                    ],
                ),
                actions=[ft.TextButton(content="Cerrar", on_click=lambda _: self.page.pop_dialog())],
            )
        )

    def switch_tab(self, tab_id: str):
        self.current_tab = tab_id
        self.header_title.value = TAB_TITLES[tab_id]
        self.nav_bar.selected_index = BOTTOM_TABS.index(tab_id) if tab_id in BOTTOM_TABS else 4
        builders = {
            "panel": self.build_panel,
            "productos": self.build_productos,
            "entradas": self.build_entradas,
            "ventas": self.build_ventas,
            "movimientos": self.build_movimientos,
            "proveedores": self.build_proveedores,
            "sin_movimiento": self.build_sin_movimiento,
            "kardex": self.build_kardex,
        }
        self.body_area.content = builders[tab_id]()
        self.page.update()

    # ------------------------------------------------------------------
    # 1. Panel (cuadrícula 2×2 + alerta en rojo + rentabilidad móvil)
    # ------------------------------------------------------------------

    def build_panel(self) -> ft.Control:
        stats = self.core.resumen_dashboard()
        alertas = stats["alertas"]
        search = styled_input("Buscar producto", prefix_icon=ft.Icons.SEARCH_ROUNDED, expand=True)
        rent_list = ft.Column(spacing=8)

        def render_rent():
            rent_list.controls.clear()
            for r in self.core.rentabilidad_por_producto(search.value or ""):
                al = r["alerta_margen"]
                col = RED if al else (EMERALD if r["margen"] > 0 else TEXT_MUTED)
                rent_list.controls.append(
                    ft.Container(
                        bgcolor=RED_BG if al else CARD_BG_ALT,
                        border_radius=14,
                        border=ft.Border.all(1.2, RED if al else CARD_BORDER),
                        padding=ft.Padding.all(12),
                        content=ft.Column(
                            spacing=6,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Text(r["nombre"], size=14, weight=ft.FontWeight.W_600, color=TEXT_WHITE, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                                        badge(f"{r['margen_pct']:.1f}%", col),
                                    ],
                                ),
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Text(f"{r['codigo']}  •  Vend: {r['unidades_vendidas']:g}", size=11, color=TEXT_MUTED),
                                        ft.Text(f"Margen: {self.core.fmt_money(r['margen'])}", size=12, weight=ft.FontWeight.BOLD, color=col),
                                    ],
                                ),
                            ],
                        ),
                    )
                )

        search.on_change = lambda _: (render_rent(), self.page.update())
        render_rent()

        async def do_export(_):
            t, h, rows = self.core.datos_excel_rentabilidad()
            await self.export_excel_async("rentabilidad", t, h, rows)

        alert_banner = ft.Container(
            bgcolor=RED_BG if alertas else GREEN_BG,
            border_radius=14,
            border=ft.Border.all(1.3, RED if alertas else EMERALD),
            padding=ft.Padding.symmetric(horizontal=14, vertical=11),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Row(
                        spacing=10,
                        controls=[
                            ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED if alertas else ft.Icons.CHECK_CIRCLE_ROUNDED, color=RED if alertas else EMERALD, size=22),
                            ft.Text("Alertas de stock bajo" if alertas else "Stock saludable", size=14, weight=ft.FontWeight.W_600, color="#FECACA" if alertas else EMERALD),
                        ],
                    ),
                    ft.Text(str(len(alertas)), size=20, weight=ft.FontWeight.BOLD, color=RED if alertas else EMERALD),
                ],
            ),
        )

        alert_items = [
            ft.Container(
                bgcolor=RED_BG,
                border_radius=12,
                border=ft.Border.all(1, RED),
                padding=ft.Padding.symmetric(horizontal=12, vertical=9),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(f"{p['codigo']}  {p['nombre']}", size=13, color=TEXT_WHITE, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        ft.Text(f"{p['stock']:g} / {p['stock_min']:g}", size=13, weight=ft.FontWeight.BOLD, color=RED),
                    ],
                ),
            )
            for p in alertas[:6]
        ]

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            spacing=12,
            controls=[
                ft.Row(spacing=10, controls=[
                    kpi_card("Inventario", self.core.fmt_money(stats["valor_inventario"]), BLUE, TEXT_WHITE, ft.Icons.INVENTORY_ROUNDED, compact=True),
                    kpi_card("Ventas", self.core.fmt_money(stats["ventas"]), CYAN, TEXT_WHITE, ft.Icons.TRENDING_UP_ROUNDED, compact=True),
                ]),
                ft.Row(spacing=10, controls=[
                    kpi_card("Margen bruto", self.core.fmt_money(stats["margen"]), EMERALD, EMERALD if stats["margen"] >= 0 else RED, ft.Icons.SAVINGS_ROUNDED, compact=True),
                    kpi_card("Margen %", f"{stats['margen_pct']:.1f}%", BLUE, "#60A5FA", ft.Icons.PERCENT_ROUNDED, compact=True),
                ]),
                alert_banner,
                *alert_items,
                ft.Row(spacing=8, controls=[search, ft.IconButton(icon=ft.Icons.TABLE_VIEW_ROUNDED, icon_color=TEXT_WHITE, bgcolor=BLUE_EXCEL, tooltip="Exportar Excel", on_click=do_export)]),
                ft.Text("Rentabilidad por producto", size=14, weight=ft.FontWeight.BOLD, color=TEXT_WHITE),
                rent_list,
                ft.Container(height=10),
            ],
        )

    # ------------------------------------------------------------------
    # 2. Productos móvil (tarjetas + diálogo modal)
    # ------------------------------------------------------------------

    def build_productos(self) -> ft.Control:
        search = styled_input("Buscar producto", prefix_icon=ft.Icons.SEARCH_ROUNDED, expand=True)
        lista = ft.Column(spacing=8)

        def open_form(p: dict | None = None):
            f_cod = styled_input("Código *", value=p["codigo"] if p else "", expand=True)
            f_nom = styled_input("Nombre *", value=p["nombre"] if p else "", expand=True)
            f_cat = styled_input("Categoría", value=(p["categoria"] or "") if p else "", expand=True)
            f_smin = styled_input("Stock mín.", value=f"{p['stock_min']:g}" if p else "0", keyboard_type=ft.KeyboardType.NUMBER, expand=True)
            f_pre = styled_input("Precio venta", value=f"{p['precio_venta']:.2f}" if p else "0", keyboard_type=ft.KeyboardType.NUMBER, expand=True)

            def save(_):
                try:
                    self.core.guardar_producto(
                        p["id"] if p else None,
                        f_cod.value or "",
                        f_nom.value or "",
                        f_cat.value or "",
                        float((f_smin.value or "0").replace(",", ".")),
                        float((f_pre.value or "0").replace(",", ".")),
                    )
                    self.page.pop_dialog()
                    show_snack(self.page, "Producto guardado", EMERALD)
                    render_lista()
                    self.page.update()
                except ValueError as ex:
                    show_snack(self.page, str(ex), RED)

            self.page.show_dialog(
                ft.AlertDialog(
                    modal=True,
                    bgcolor=CARD_BG,
                    title=ft.Text("Editar producto" if p else "Nuevo producto", weight=ft.FontWeight.BOLD, color=TEXT_WHITE),
                    content=ft.Column(tight=True, spacing=10, controls=[f_cod, f_nom, f_cat, ft.Row(spacing=8, controls=[f_smin, f_pre])]),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=lambda _: self.page.pop_dialog()),
                        primary_button("Guardar", ft.Icons.SAVE_ROUNDED, on_click=save, bgcolor=EMERALD, color=BG_DARK),
                    ],
                )
            )

        def render_lista():
            lista.controls.clear()
            for p in self.core.listar_productos(search.value or ""):
                bajo = p["stock"] <= p["stock_min"]
                lista.controls.append(
                    ft.Container(
                        bgcolor=RED_BG if bajo else CARD_BG_ALT,
                        border_radius=14,
                        border=ft.Border.all(1.2, RED if bajo else CARD_BORDER),
                        padding=ft.Padding.all(12),
                        ink=True,
                        on_click=lambda _, prod=p: open_form(prod),
                        content=ft.Column(
                            spacing=6,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Text(p["nombre"], size=14, weight=ft.FontWeight.W_600, color=TEXT_WHITE, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                                        badge(f"Stock: {p['stock']:g}", RED if bajo else EMERALD),
                                    ],
                                ),
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Text(f"{p['codigo']}  •  {p['categoria'] or 'Sin cat.'}", size=11, color=TEXT_MUTED),
                                        ft.Text(self.core.fmt_money(p["precio_venta"]), size=13, weight=ft.FontWeight.BOLD, color=CYAN),
                                    ],
                                ),
                            ],
                        ),
                    )
                )

        search.on_change = lambda _: (render_lista(), self.page.update())
        render_lista()

        async def do_export(_):
            t, h, rows = self.core.datos_excel_productos()
            await self.export_excel_async("productos", t, h, rows)

        async def do_import(_):
            await self.import_csv_async(lambda: (render_lista(), self.page.update()))

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            spacing=10,
            controls=[
                ft.Row(spacing=8, controls=[
                    primary_button("Nuevo", ft.Icons.ADD_ROUNDED, on_click=lambda _: open_form(None), bgcolor=EMERALD, color=BG_DARK, expand=True),
                    outline_button("CSV", ft.Icons.UPLOAD_FILE_ROUNDED, on_click=do_import, color=CYAN),
                    outline_button("Excel", ft.Icons.TABLE_VIEW_ROUNDED, on_click=do_export, color=BLUE_EXCEL),
                ]),
                search,
                lista,
                ft.Container(height=10),
            ],
        )

    # ------------------------------------------------------------------
    # 3. Entradas móvil
    # ------------------------------------------------------------------

    def build_entradas(self) -> ft.Control:
        productos = self.core.listar_productos()
        proveedores = self.core.listar_proveedores()
        dd_prod = styled_dropdown("Producto *", [(str(p["id"]), f"{p['codigo']} — {p['nombre']}") for p in productos], expand=True)
        dd_prov = styled_dropdown("Proveedor", [("", "Sin proveedor")] + [(str(pr["id"]), pr["nombre"]) for pr in proveedores], value="", expand=True)
        f_cant = styled_input("Cantidad *", keyboard_type=ft.KeyboardType.NUMBER, expand=True)
        f_costo = styled_input("Costo unit. *", keyboard_type=ft.KeyboardType.NUMBER, expand=True)
        f_nota = styled_input("Nota (opcional)", expand=True)
        info = ft.Text("Costo promedio ponderado automático.", size=12, color=TEXT_MUTED)

        def on_sel(_):
            p = next((x for x in productos if str(x["id"]) == dd_prod.value), None)
            if p:
                info.value = f"Stock: {p['stock']:g}  •  Costo prom: {self.core.fmt_money(p['costo_promedio'])}"
                self.page.update()

        dd_prod.on_select = on_sel

        def registrar(_):
            if not dd_prod.value:
                show_snack(self.page, "Selecciona un producto", RED)
                return
            try:
                self.core.registrar_entrada(
                    int(dd_prod.value),
                    float((f_cant.value or "").replace(",", ".")),
                    float((f_costo.value or "").replace(",", ".")),
                    f_nota.value or "",
                    int(dd_prov.value) if dd_prov.value else None,
                )
                show_snack(self.page, "Entrada registrada", EMERALD)
                self.switch_tab("entradas")
            except ValueError as ex:
                show_snack(self.page, str(ex), RED)

        recientes = [
            ft.Container(
                bgcolor=GREEN_BG,
                border_radius=12,
                border=ft.Border.all(1, EMERALD),
                padding=ft.Padding.all(11),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Column(spacing=2, tight=True, expand=True, controls=[ft.Text(m["nombre"], size=13, weight=ft.FontWeight.W_600, color=TEXT_WHITE), ft.Text(m["fecha"], size=11, color=TEXT_MUTED)]),
                        ft.Column(spacing=2, tight=True, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[ft.Text(f"+{m['cantidad']:g}", size=13, weight=ft.FontWeight.BOLD, color=EMERALD), ft.Text(self.core.fmt_money(m["costo_unitario"]), size=11, color=TEXT_MUTED)]),
                    ],
                ),
            )
            for m in self.core.listar_movimientos("Entradas", "", limit=10)
        ]

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            spacing=12,
            controls=[
                card(
                    ft.Column(
                        spacing=10,
                        controls=[
                            dd_prod,
                            ft.Row(spacing=8, controls=[f_cant, f_costo]),
                            dd_prov,
                            f_nota,
                            info,
                            primary_button("Registrar entrada", ft.Icons.ADD_BOX_ROUNDED, on_click=registrar, bgcolor=EMERALD, color=BG_DARK, expand=True),
                        ],
                    )
                ),
                ft.Text("Últimas entradas", size=14, weight=ft.FontWeight.BOLD, color=TEXT_WHITE),
                *recientes,
            ],
        )

    # ------------------------------------------------------------------
    # 4. Ventas móvil
    # ------------------------------------------------------------------

    def build_ventas(self) -> ft.Control:
        productos = self.core.listar_productos()
        dd_prod = styled_dropdown("Producto *", [(str(p["id"]), f"{p['codigo']} — {p['nombre']}") for p in productos], expand=True)
        f_cant = styled_input("Cantidad *", keyboard_type=ft.KeyboardType.NUMBER, expand=True)
        f_precio = styled_input("Precio unit.", keyboard_type=ft.KeyboardType.NUMBER, expand=True)
        f_nota = styled_input("Nota / cliente", expand=True)
        info = ft.Text("Selecciona un producto para ver stock y margen.", size=12, color=TEXT_MUTED)

        def on_sel(_):
            p = next((x for x in productos if str(x["id"]) == dd_prod.value), None)
            if p:
                f_precio.value = f"{p['precio_venta']:.2f}"
                mu = p["precio_venta"] - p["costo_promedio"]
                pct = (mu / p["precio_venta"] * 100) if p["precio_venta"] > 0 else 0
                info.value = f"Disp: {p['stock']:g}  •  Margen: {self.core.fmt_money(mu)} ({pct:.1f}%)"
                info.color = RED if pct < 15 else CYAN
                self.page.update()

        dd_prod.on_select = on_sel

        def registrar(_):
            if not dd_prod.value:
                show_snack(self.page, "Selecciona un producto", RED)
                return
            try:
                ptxt = (f_precio.value or "").strip()
                self.core.registrar_salida(
                    int(dd_prod.value),
                    float((f_cant.value or "").replace(",", ".")),
                    float(ptxt.replace(",", ".")) if ptxt else None,
                    f_nota.value or "",
                )
                show_snack(self.page, "Venta registrada", EMERALD)
                self.switch_tab("ventas")
            except ValueError as ex:
                show_snack(self.page, str(ex), RED)

        recientes = [
            ft.Container(
                bgcolor=CARD_BG_ALT,
                border_radius=12,
                border=ft.Border.all(1, CARD_BORDER),
                padding=ft.Padding.all(11),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Column(spacing=2, tight=True, expand=True, controls=[ft.Text(m["nombre"], size=13, weight=ft.FontWeight.W_600, color=TEXT_WHITE), ft.Text(m["fecha"], size=11, color=TEXT_MUTED)]),
                        ft.Column(spacing=2, tight=True, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[ft.Text(self.core.fmt_money(m["cantidad"] * m["precio_unitario"]), size=13, weight=ft.FontWeight.BOLD, color=EMERALD), ft.Text(f"-{m['cantidad']:g} unid.", size=11, color=RED)]),
                    ],
                ),
            )
            for m in self.core.listar_movimientos("Salidas", "", limit=10)
        ]

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            spacing=12,
            controls=[
                card(
                    ft.Column(
                        spacing=10,
                        controls=[
                            dd_prod,
                            ft.Row(spacing=8, controls=[f_cant, f_precio]),
                            f_nota,
                            info,
                            primary_button("Registrar venta", ft.Icons.POINT_OF_SALE_ROUNDED, on_click=registrar, bgcolor=BLUE, expand=True),
                        ],
                    )
                ),
                ft.Text("Últimas ventas", size=14, weight=ft.FontWeight.BOLD, color=TEXT_WHITE),
                *recientes,
            ],
        )

    # ------------------------------------------------------------------
    # 5. Movimientos móvil
    # ------------------------------------------------------------------

    def build_movimientos(self) -> ft.Control:
        dd_tipo = styled_dropdown("Tipo", [("Todos", "Todos"), ("Entradas", "Entradas"), ("Salidas", "Salidas")], value="Todos", expand=True)
        lista = ft.Column(spacing=8)

        def render():
            lista.controls.clear()
            for m in self.core.listar_movimientos(dd_tipo.value or "Todos", "", limit=80):
                es_ent = m["tipo"] == "entrada"
                col = EMERALD if es_ent else RED
                total = m["cantidad"] * (m["costo_unitario"] if es_ent else m["precio_unitario"])
                lista.controls.append(
                    ft.Container(
                        bgcolor=GREEN_BG if es_ent else RED_BG,
                        border_radius=12,
                        border=ft.Border.all(1, col),
                        padding=ft.Padding.all(11),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Column(spacing=2, tight=True, expand=True, controls=[ft.Text(f"{m['codigo']} — {m['nombre']}", size=13, weight=ft.FontWeight.W_600, color=TEXT_WHITE, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS), ft.Text(f"{m['fecha']}  •  {'Entrada' if es_ent else 'Salida'}", size=11, color=TEXT_MUTED)]),
                                ft.Column(spacing=2, tight=True, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[ft.Text(f"{'+' if es_ent else '-'}{m['cantidad']:g}", size=13, weight=ft.FontWeight.BOLD, color=col), ft.Text(self.core.fmt_money(total), size=11, color=TEXT_WHITE)]),
                            ],
                        ),
                    )
                )

        dd_tipo.on_select = lambda _: (render(), self.page.update())
        render()

        async def do_export(_):
            t, h, rows = self.core.datos_excel_movimientos()
            await self.export_excel_async("movimientos", t, h, rows)

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            spacing=10,
            controls=[
                ft.Row(spacing=8, controls=[dd_tipo, ft.IconButton(icon=ft.Icons.TABLE_VIEW_ROUNDED, icon_color=TEXT_WHITE, bgcolor=BLUE_EXCEL, on_click=do_export)]),
                lista,
            ],
        )

    # ------------------------------------------------------------------
    # 6. Proveedores móvil
    # ------------------------------------------------------------------

    def build_proveedores(self) -> ft.Control:
        lista = ft.Column(spacing=8)

        def open_form(pr: dict | None = None):
            f_nom = styled_input("Nombre *", value=pr["nombre"] if pr else "", expand=True)
            f_con = styled_input("Contacto", value=(pr["contacto"] or "") if pr else "", expand=True)
            f_tel = styled_input("Teléfono", value=(pr["telefono"] or "") if pr else "", expand=True)
            f_ema = styled_input("Email", value=(pr["email"] or "") if pr else "", expand=True)

            def save(_):
                try:
                    self.core.guardar_proveedor(pr["id"] if pr else None, f_nom.value or "", f_con.value or "", f_tel.value or "", f_ema.value or "")
                    self.page.pop_dialog()
                    show_snack(self.page, "Proveedor guardado", EMERALD)
                    render()
                    self.page.update()
                except ValueError as ex:
                    show_snack(self.page, str(ex), RED)

            self.page.show_dialog(
                ft.AlertDialog(
                    modal=True,
                    bgcolor=CARD_BG,
                    title=ft.Text("Editar proveedor" if pr else "Nuevo proveedor", weight=ft.FontWeight.BOLD, color=TEXT_WHITE),
                    content=ft.Column(tight=True, spacing=10, controls=[f_nom, f_con, f_tel, f_ema]),
                    actions=[
                        ft.TextButton(content="Cancelar", on_click=lambda _: self.page.pop_dialog()),
                        primary_button("Guardar", ft.Icons.SAVE_ROUNDED, on_click=save, bgcolor=EMERALD, color=BG_DARK),
                    ],
                )
            )

        def render():
            lista.controls.clear()
            for pr in self.core.listar_proveedores():
                lista.controls.append(
                    ft.Container(
                        bgcolor=CARD_BG_ALT,
                        border_radius=14,
                        border=ft.Border.all(1, CARD_BORDER),
                        padding=ft.Padding.all(12),
                        ink=True,
                        on_click=lambda _, p=pr: open_form(p),
                        content=ft.Row(
                            spacing=12,
                            controls=[
                                ft.Icon(ft.Icons.LOCAL_SHIPPING_ROUNDED, color=CYAN, size=22),
                                ft.Column(spacing=2, tight=True, expand=True, controls=[ft.Text(pr["nombre"], size=14, weight=ft.FontWeight.W_600, color=TEXT_WHITE), ft.Text(" • ".join(x for x in (pr["contacto"], pr["telefono"], pr["email"]) if x) or "Sin contacto", size=11, color=TEXT_MUTED)]),
                            ],
                        ),
                    )
                )

        render()
        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            spacing=10,
            controls=[
                primary_button("Nuevo proveedor", ft.Icons.ADD_ROUNDED, on_click=lambda _: open_form(None), bgcolor=CYAN, color=BG_DARK, expand=True),
                lista,
            ],
        )

    # ------------------------------------------------------------------
    # 7. Sin movimiento móvil
    # ------------------------------------------------------------------

    def build_sin_movimiento(self) -> ft.Control:
        f_dias = styled_input("Días sin venta", value="30", keyboard_type=ft.KeyboardType.NUMBER, expand=True)
        cap_txt = ft.Text("", size=20, weight=ft.FontWeight.BOLD, color=RED)
        lista = ft.Column(spacing=8)

        def get_dias():
            try:
                return max(1, int(f_dias.value or "30"))
            except ValueError:
                return 30

        def render():
            rows = self.core.productos_sin_movimiento(get_dias())
            cap = sum(p["stock"] * p["costo_promedio"] for p in rows)
            cap_txt.value = self.core.fmt_money(cap)
            lista.controls.clear()
            for p in rows:
                nunca = p["ultima_venta"] is None
                col = RED if nunca else AMBER
                lista.controls.append(
                    ft.Container(
                        bgcolor=RED_BG if nunca else "#2A2013",
                        border_radius=12,
                        border=ft.Border.all(1, col),
                        padding=ft.Padding.all(12),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Column(spacing=2, tight=True, expand=True, controls=[ft.Text(p["nombre"], size=13, weight=ft.FontWeight.W_600, color=TEXT_WHITE), ft.Text(f"{p['codigo']}  •  Stock: {p['stock']:g}", size=11, color=TEXT_MUTED)]),
                                badge("Nunca" if nunca else p["ultima_venta"], col),
                            ],
                        ),
                    )
                )

        render()

        async def do_export(_):
            d = get_dias()
            t, h, rows = self.core.datos_excel_sin_movimiento(d)
            await self.export_excel_async(f"sin_movimiento_{d}d", t, h, rows)

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            spacing=10,
            controls=[
                ft.Row(spacing=8, controls=[f_dias, primary_button("Ver", on_click=lambda _: (render(), self.page.update()), bgcolor=BLUE), ft.IconButton(icon=ft.Icons.TABLE_VIEW_ROUNDED, icon_color=TEXT_WHITE, bgcolor=BLUE_EXCEL, on_click=do_export)]),
                card(ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[ft.Text("Capital detenido", size=14, color="#FECACA"), cap_txt]), border_color=RED, bgcolor=RED_BG, padding=14),
                lista,
            ],
        )

    # ------------------------------------------------------------------
    # 8. Kardex móvil
    # ------------------------------------------------------------------

    def build_kardex(self) -> ft.Control:
        productos = self.core.listar_productos()
        dd_prod = styled_dropdown("Producto", [(str(p["id"]), f"{p['codigo']} — {p['nombre']}") for p in productos], expand=True)
        lista = ft.Column(spacing=8)

        def render():
            lista.controls.clear()
            if not dd_prod.value:
                lista.controls.append(ft.Text("Selecciona un producto.", color=TEXT_DIM, size=13))
                return
            for m in self.core.kardex_producto(int(dd_prod.value)):
                es_ent = m["tipo"] == "entrada"
                col = EMERALD if es_ent else RED
                lista.controls.append(
                    ft.Container(
                        bgcolor=GREEN_BG if es_ent else RED_BG,
                        border_radius=12,
                        border=ft.Border.all(1, col),
                        padding=ft.Padding.all(11),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Column(spacing=2, tight=True, expand=True, controls=[ft.Text(f"{'Entrada' if es_ent else 'Salida'}  •  {m['cantidad']:g} unid.", size=13, weight=ft.FontWeight.BOLD, color=col), ft.Text(f"{m['fecha']}  •  {m['proveedor'] or '-'}", size=11, color=TEXT_MUTED)]),
                                ft.Column(spacing=2, tight=True, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[ft.Text(f"Saldo: {m['saldo']:g}", size=13, weight=ft.FontWeight.BOLD, color=CYAN), ft.Text(self.core.fmt_money(m["total"]), size=11, color=TEXT_WHITE)]),
                            ],
                        ),
                    )
                )

        dd_prod.on_select = lambda _: (render(), self.page.update())
        render()

        async def do_export(_):
            if not dd_prod.value:
                show_snack(self.page, "Elige un producto primero", AMBER)
                return
            p = next((x for x in productos if str(x["id"]) == dd_prod.value), None)
            et = f"{p['codigo']} - {p['nombre']}" if p else dd_prod.value
            t, h, rows = self.core.datos_excel_kardex(int(dd_prod.value), et)
            await self.export_excel_async(f"kardex_{p['codigo'] if p else 'prod'}", t, h, rows)

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            spacing=10,
            controls=[
                ft.Row(spacing=8, controls=[dd_prod, ft.IconButton(icon=ft.Icons.TABLE_VIEW_ROUNDED, icon_color=TEXT_WHITE, bgcolor=BLUE_EXCEL, on_click=do_export)]),
                lista,
            ],
        )


def main(page: ft.Page):
    AndroidApp(page)


if __name__ == "__main__":
    ft.run(main)
