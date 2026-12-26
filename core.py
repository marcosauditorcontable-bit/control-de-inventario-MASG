# -*- coding: utf-8 -*-
"""
Núcleo de negocio y base de datos SQLite para Control de Inventario MASG.
Compatible con el esquema multi-empresa original (.db por empresa) + mejoras.
Sin dependencias de UI (reutilizable en Escritorio y Android).
"""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
import sqlite3
import sys
import uuid
from datetime import datetime, timedelta
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

MAX_BACKUPS = 10

MONEDAS: dict[str, str] = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "MXN": "$",
    "COP": "$",
    "PEN": "S/",
    "ARS": "$",
    "CLP": "$",
    "BOB": "Bs",
    "PYG": "₲",
    "UYU": "$",
    "VES": "Bs.",
}


def get_base_path() -> str:
    """Ruta base persistente (funciona en desarrollo, PyInstaller y Android/Flet)."""
    flet_storage = os.environ.get("FLET_APP_STORAGE_DATA")
    if flet_storage:
        os.makedirs(flet_storage, exist_ok=True)
        return flet_storage
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


class InventoryCore:
    """Gestiona empresas, SQLite, lógica de negocio, respaldos y exportaciones."""

    def __init__(self, base_path: str | None = None):
        self.base_path = base_path or get_base_path()
        self.db_dir = os.path.join(self.base_path, "empresas")
        self.config_file = os.path.join(self.base_path, "config_empresa.json")
        self.backup_dir = os.path.join(self.base_path, "respaldos")
        self.export_dir = os.path.join(self.base_path, "exportaciones")
        self.empresa_actual: dict[str, Any] | None = None
        self.db_path: str | None = None
        os.makedirs(self.db_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Utilidades de formato
    # ------------------------------------------------------------------

    def simbolo_moneda(self) -> str:
        if not self.empresa_actual:
            return "$"
        return MONEDAS.get(self.empresa_actual.get("moneda", "USD"), "$")

    @staticmethod
    def fmt(v: float, dec: int = 2) -> str:
        return f"{v:,.{dec}f}".replace(",", " ")

    def fmt_money(self, v: float, dec: int = 2) -> str:
        sign = "-" if v < 0 else ""
        return f"{sign}{self.simbolo_moneda()} {self.fmt(abs(v), dec)}"

    @staticmethod
    def ahora() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M")

    # ------------------------------------------------------------------
    # Empresas y configuración
    # ------------------------------------------------------------------

    def cargar_config(self) -> bool:
        if not os.path.exists(self.config_file):
            return False
        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                empresa = json.load(f)
            db_path = os.path.join(self.db_dir, f"{empresa['id']}.db")
            if not os.path.exists(db_path):
                return False
            self.empresa_actual = empresa
            self.db_path = db_path
            return True
        except Exception:
            return False

    def guardar_config(self, empresa: dict[str, Any]) -> None:
        os.makedirs(self.db_dir, exist_ok=True)
        self.empresa_actual = empresa
        self.db_path = os.path.join(self.db_dir, f"{empresa['id']}.db")
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(empresa, f, ensure_ascii=False, indent=2)

    def seleccionar_empresa(self, empresa_id: str) -> dict[str, Any]:
        for emp in self.listar_empresas():
            if emp["id"] == empresa_id:
                self.guardar_config(emp)
                self.init_db()
                self.respaldar_db()
                return emp
        raise ValueError("Empresa no encontrada.")

    def listar_empresas(self) -> list[dict[str, Any]]:
        if not os.path.exists(self.db_dir):
            return []
        empresas: list[dict[str, Any]] = []
        for archivo in sorted(os.listdir(self.db_dir)):
            if not archivo.endswith(".db"):
                continue
            empresa_id = archivo[:-3]
            db_path = os.path.join(self.db_dir, archivo)
            try:
                conn = sqlite3.connect(db_path)
                conn.row_factory = sqlite3.Row
                info = conn.execute("SELECT * FROM empresa WHERE id=?", (empresa_id,)).fetchone()
                conn.close()
                if info:
                    empresas.append(dict(info))
            except Exception:
                continue
        return empresas

    def crear_empresa(
        self,
        nombre: str,
        razon_social: str = "",
        tipo_contribuyente: str = "",
        direccion: str = "",
        moneda: str = "USD",
    ) -> dict[str, Any]:
        nombre = nombre.strip()
        if not nombre:
            raise ValueError("El nombre de la empresa es obligatorio.")
        if moneda not in MONEDAS:
            moneda = "USD"
        empresa_id = str(uuid.uuid4())[:8]
        empresa = {
            "id": empresa_id,
            "nombre": nombre,
            "razon_social": razon_social.strip(),
            "tipo_contribuyente": tipo_contribuyente.strip(),
            "direccion": direccion.strip(),
            "moneda": moneda,
        }
        self.guardar_config(empresa)
        self.init_db()
        conn = self.get_conn()
        try:
            conn.execute(
                """
                INSERT INTO empresa (id, nombre, razon_social, tipo_contribuyente, direccion, moneda)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    empresa_id,
                    empresa["nombre"],
                    empresa["razon_social"],
                    empresa["tipo_contribuyente"],
                    empresa["direccion"],
                    empresa["moneda"],
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return empresa

    def crear_empresa_demo(self) -> dict[str, Any]:
        """Crea una empresa de ejemplo con datos realistas para explorar la app."""
        emp = self.crear_empresa(
            nombre="Ferretería Demo",
            razon_social="Ferretería y Repuestos Demo S.A.",
            tipo_contribuyente="General",
            direccion="Av. Principal #123",
            moneda="USD",
        )
        p1 = self.agregar_proveedor("Distribuidora Central", "Carlos Méndez", "555-0148", "ventas@central.com", "Entrega 24h")
        p2 = self.agregar_proveedor("AutoPartes Sur", "Laura Gómez", "555-0291", "pedidos@apsur.com", "Mayorista")

        flt = self.guardar_producto(None, "FLT-102", "Filtro de aceite", "Filtros", 5, 25.0)
        buj = self.guardar_producto(None, "BUJ-204", "Juego bujías NGK", "Encendido", 4, 18.5)
        bat = self.guardar_producto(None, "BAT-088", "Batería 12V std", "Eléctrico", 3, 100.0)
        cbl = self.guardar_producto(None, "CBL-019", "Cable cargador", "Accesorios", 5, 14.0)
        pas = self.guardar_producto(None, "PAS-310", "Pastillas freno", "Frenos", 6, 32.0)
        acc = self.guardar_producto(None, "ACC-041", "Funda universal XL", "Accesorios", 2, 22.0)
        her = self.guardar_producto(None, "HER-109", "Llave Allen 14mm", "Herramientas", 2, 9.5)

        self.registrar_entrada(flt, 15, 14.5, "Compra inicial", p2)
        self.registrar_salida(flt, 15, 25.0, "Venta mostrador")
        self.registrar_entrada(buj, 18, 11.2, "Reposición mensual", p2)
        self.registrar_salida(buj, 10, 18.5, "Pedido taller")
        self.registrar_entrada(bat, 10, 88.0, "Lote enero", p1)
        self.registrar_salida(bat, 6, 100.0, "Venta directa")
        self.registrar_entrada(cbl, 8, 15.2, "Compra urgente", p1)
        self.registrar_salida(cbl, 5, 14.0, "Liquidación")
        self.registrar_entrada(pas, 6, 19.0, "Stock taller", p2)
        self.registrar_salida(pas, 4, 32.0, "Cambio frenos")
        self.registrar_entrada(acc, 18, 12.0, "Stock antiguo", p1)
        self.registrar_entrada(her, 9, 5.5, "Stock antiguo", p1)
        self.respaldar_db()
        return emp

    # ------------------------------------------------------------------
    # Conexión SQLite, esquema y respaldos
    # ------------------------------------------------------------------

    def get_conn(self) -> sqlite3.Connection:
        if not self.db_path:
            raise RuntimeError("No hay una empresa seleccionada.")
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def init_db(self) -> None:
        os.makedirs(self.db_dir, exist_ok=True)
        conn = self.get_conn()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS empresa (
                    id TEXT PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    razon_social TEXT,
                    tipo_contribuyente TEXT,
                    direccion TEXT,
                    moneda TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS proveedores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT UNIQUE NOT NULL,
                    contacto TEXT DEFAULT '',
                    telefono TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    nota TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS productos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    codigo TEXT UNIQUE NOT NULL,
                    nombre TEXT NOT NULL,
                    categoria TEXT DEFAULT '',
                    stock REAL NOT NULL DEFAULT 0,
                    stock_min REAL NOT NULL DEFAULT 0,
                    precio_venta REAL NOT NULL DEFAULT 0,
                    costo_promedio REAL NOT NULL DEFAULT 0,
                    proveedor_id INTEGER DEFAULT NULL,
                    FOREIGN KEY (proveedor_id) REFERENCES proveedores(id)
                );

                CREATE TABLE IF NOT EXISTS movimientos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    producto_id INTEGER NOT NULL,
                    tipo TEXT NOT NULL CHECK(tipo IN ('entrada','salida')),
                    cantidad REAL NOT NULL,
                    costo_unitario REAL NOT NULL DEFAULT 0,
                    precio_unitario REAL NOT NULL DEFAULT 0,
                    fecha TEXT NOT NULL,
                    nota TEXT DEFAULT '',
                    proveedor_id INTEGER DEFAULT NULL,
                    FOREIGN KEY (producto_id) REFERENCES productos(id),
                    FOREIGN KEY (proveedor_id) REFERENCES proveedores(id)
                );
                """
            )
            cols_prod = {r["name"] for r in conn.execute("PRAGMA table_info(productos)")}
            if "proveedor_id" not in cols_prod:
                conn.execute("ALTER TABLE productos ADD COLUMN proveedor_id INTEGER DEFAULT NULL")
            cols_mov = {r["name"] for r in conn.execute("PRAGMA table_info(movimientos)")}
            if "proveedor_id" not in cols_mov:
                conn.execute("ALTER TABLE movimientos ADD COLUMN proveedor_id INTEGER DEFAULT NULL")
            conn.commit()
        finally:
            conn.close()

    def respaldar_db(self) -> str | None:
        if not self.db_path or not os.path.exists(self.db_path):
            return None
        os.makedirs(self.backup_dir, exist_ok=True)
        empresa_id = self.empresa_actual["id"] if self.empresa_actual else "inventario"
        nombre = f"{empresa_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        destino = os.path.join(self.backup_dir, nombre)
        shutil.copy2(self.db_path, destino)
        archivos = sorted(
            (f for f in os.listdir(self.backup_dir) if f.startswith(empresa_id) and f.endswith(".db")),
            reverse=True,
        )
        for viejo in archivos[MAX_BACKUPS:]:
            try:
                os.remove(os.path.join(self.backup_dir, viejo))
            except OSError:
                pass
        return destino

    def contar_respaldos(self) -> int:
        if not os.path.exists(self.backup_dir) or not self.empresa_actual:
            return 0
        eid = self.empresa_actual["id"]
        return sum(1 for f in os.listdir(self.backup_dir) if f.startswith(eid) and f.endswith(".db"))

    # ------------------------------------------------------------------
    # Productos
    # ------------------------------------------------------------------

    def listar_productos(self, busqueda: str = "") -> list[dict[str, Any]]:
        conn = self.get_conn()
        try:
            rows = conn.execute(
                """
                SELECT p.*, prov.nombre AS proveedor_nombre
                FROM productos p
                LEFT JOIN proveedores prov ON prov.id = p.proveedor_id
                ORDER BY p.nombre
                """
            ).fetchall()
            data = [dict(r) for r in rows]
        finally:
            conn.close()
        q = busqueda.strip().lower()
        if not q:
            return data
        return [
            p for p in data
            if q in p["codigo"].lower()
            or q in p["nombre"].lower()
            or q in (p["categoria"] or "").lower()
        ]

    def guardar_producto(
        self,
        pid: int | None,
        codigo: str,
        nombre: str,
        categoria: str = "",
        stock_min: float = 0,
        precio_venta: float = 0,
    ) -> int:
        codigo = codigo.strip()
        nombre = nombre.strip()
        categoria = categoria.strip()
        if not codigo or not nombre:
            raise ValueError("Código y nombre son obligatorios.")
        if stock_min < 0 or precio_venta < 0:
            raise ValueError("Stock mínimo y precio no pueden ser negativos.")
        conn = self.get_conn()
        try:
            if pid:
                conn.execute(
                    "UPDATE productos SET codigo=?, nombre=?, categoria=?, stock_min=?, precio_venta=? WHERE id=?",
                    (codigo, nombre, categoria, stock_min, precio_venta, pid),
                )
                conn.commit()
                return pid
            cur = conn.execute(
                """
                INSERT INTO productos (codigo, nombre, categoria, stock, stock_min, precio_venta, costo_promedio)
                VALUES (?, ?, ?, 0, ?, ?, 0)
                """,
                (codigo, nombre, categoria, stock_min, precio_venta),
            )
            conn.commit()
            return int(cur.lastrowid)
        except sqlite3.IntegrityError:
            raise ValueError(f"Ya existe un producto con el código '{codigo}'.")
        finally:
            conn.close()

    def eliminar_producto(self, pid: int) -> None:
        conn = self.get_conn()
        try:
            conn.execute("DELETE FROM movimientos WHERE producto_id=?", (pid,))
            conn.execute("DELETE FROM productos WHERE id=?", (pid,))
            conn.commit()
        finally:
            conn.close()

    def importar_productos_texto(self, contenido: str) -> tuple[int, int, list[str]]:
        lineas = [l for l in contenido.splitlines() if l.strip()]
        if not lineas:
            return 0, 0, ["El archivo está vacío."]
        primera = lineas[0]
        if "\t" in primera:
            sep = "\t"
        elif primera.count(";") >= primera.count(","):
            sep = ";"
        else:
            sep = ","

        insertados, omitidos, errores = 0, 0, []
        vistos: set[str] = set()
        conn = self.get_conn()
        try:
            existentes = {r["codigo"] for r in conn.execute("SELECT codigo FROM productos")}
            for num, linea in enumerate(lineas, start=1):
                partes = [p.strip() for p in linea.split(sep)]
                if len(partes) >= 4:
                    codigo, nombre, categoria, precio_txt = partes[0], partes[1], partes[2], partes[3]
                elif len(partes) == 3:
                    codigo, categoria, precio_txt = partes
                    nombre = codigo
                else:
                    errores.append(f"Línea {num}: formato incorrecto")
                    continue
                if num == 1 and precio_txt.lower() in ("precio", "precio_venta", "price"):
                    continue
                if not codigo:
                    errores.append(f"Línea {num}: código vacío")
                    continue
                try:
                    precio = float(precio_txt.replace(",", "."))
                except ValueError:
                    errores.append(f"Línea {num}: precio inválido '{precio_txt}'")
                    continue
                clave = codigo.lower()
                if clave in vistos or codigo in existentes:
                    omitidos += 1
                    continue
                vistos.add(clave)
                try:
                    conn.execute(
                        """
                        INSERT INTO productos (codigo, nombre, categoria, stock, stock_min, precio_venta, costo_promedio)
                        VALUES (?, ?, ?, 0, 0, ?, 0)
                        """,
                        (codigo, nombre or codigo, categoria, precio),
                    )
                    insertados += 1
                except sqlite3.IntegrityError:
                    omitidos += 1
            conn.commit()
        finally:
            conn.close()
        return insertados, omitidos, errores

    def importar_productos_archivo(self, ruta: str) -> tuple[int, int, list[str]]:
        with open(ruta, "rb") as f:
            if f.read(2) == b"PK":
                raise ValueError("El archivo es Excel (.xlsx). Guárdalo como CSV (.csv) antes de importar.")
        with open(ruta, "r", encoding="utf-8-sig", errors="replace") as f:
            contenido = f.read()
        return self.importar_productos_texto(contenido)

    # ------------------------------------------------------------------
    # Proveedores
    # ------------------------------------------------------------------

    def listar_proveedores(self, busqueda: str = "") -> list[dict[str, Any]]:
        conn = self.get_conn()
        try:
            rows = conn.execute("SELECT * FROM proveedores ORDER BY nombre").fetchall()
            data = [dict(r) for r in rows]
        finally:
            conn.close()
        q = busqueda.strip().lower()
        if not q:
            return data
        return [
            p for p in data
            if q in p["nombre"].lower()
            or q in (p["contacto"] or "").lower()
            or q in (p["telefono"] or "").lower()
            or q in (p["email"] or "").lower()
        ]

    def agregar_proveedor(
        self,
        nombre: str,
        contacto: str = "",
        telefono: str = "",
        email: str = "",
        nota: str = "",
    ) -> int:
        return self.guardar_proveedor(None, nombre, contacto, telefono, email, nota)

    def guardar_proveedor(
        self,
        pid: int | None,
        nombre: str,
        contacto: str = "",
        telefono: str = "",
        email: str = "",
        nota: str = "",
    ) -> int:
        nombre = nombre.strip()
        if not nombre:
            raise ValueError("El nombre del proveedor es obligatorio.")
        conn = self.get_conn()
        try:
            if pid:
                conn.execute(
                    "UPDATE proveedores SET nombre=?, contacto=?, telefono=?, email=?, nota=? WHERE id=?",
                    (nombre, contacto.strip(), telefono.strip(), email.strip(), nota.strip(), pid),
                )
                conn.commit()
                return pid
            cur = conn.execute(
                "INSERT INTO proveedores (nombre, contacto, telefono, email, nota) VALUES (?, ?, ?, ?, ?)",
                (nombre, contacto.strip(), telefono.strip(), email.strip(), nota.strip()),
            )
            conn.commit()
            return int(cur.lastrowid)
        except sqlite3.IntegrityError:
            raise ValueError(f"Ya existe un proveedor llamado '{nombre}'.")
        finally:
            conn.close()

    def eliminar_proveedor(self, pid: int) -> None:
        conn = self.get_conn()
        try:
            conn.execute("UPDATE productos SET proveedor_id=NULL WHERE proveedor_id=?", (pid,))
            conn.execute("UPDATE movimientos SET proveedor_id=NULL WHERE proveedor_id=?", (pid,))
            conn.execute("DELETE FROM proveedores WHERE id=?", (pid,))
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Entradas y Salidas (costo promedio ponderado)
    # ------------------------------------------------------------------

    def registrar_entrada(
        self,
        producto_id: int,
        cantidad: float,
        costo_unitario: float,
        nota: str = "",
        proveedor_id: int | None = None,
    ) -> None:
        conn = self.get_conn()
        try:
            p = conn.execute("SELECT * FROM productos WHERE id=?", (producto_id,)).fetchone()
            if not p:
                raise ValueError("Producto no encontrado.")
            if cantidad <= 0:
                raise ValueError("La cantidad debe ser mayor que cero.")
            if costo_unitario < 0:
                raise ValueError("El costo no puede ser negativo.")
            nuevo_stock = p["stock"] + cantidad
            nuevo_costo = (
                ((p["stock"] * p["costo_promedio"]) + (cantidad * costo_unitario)) / nuevo_stock
                if nuevo_stock > 0
                else costo_unitario
            )
            conn.execute(
                "UPDATE productos SET stock=?, costo_promedio=?, proveedor_id=? WHERE id=?",
                (nuevo_stock, nuevo_costo, proveedor_id, producto_id),
            )
            conn.execute(
                """
                INSERT INTO movimientos (producto_id, tipo, cantidad, costo_unitario, precio_unitario, fecha, nota, proveedor_id)
                VALUES (?, 'entrada', ?, ?, 0, ?, ?, ?)
                """,
                (producto_id, cantidad, costo_unitario, self.ahora(), nota.strip(), proveedor_id),
            )
            conn.commit()
        finally:
            conn.close()

    def registrar_salida(
        self,
        producto_id: int,
        cantidad: float,
        precio_unitario: float | None = None,
        nota: str = "",
    ) -> None:
        conn = self.get_conn()
        try:
            p = conn.execute("SELECT * FROM productos WHERE id=?", (producto_id,)).fetchone()
            if not p:
                raise ValueError("Producto no encontrado.")
            if cantidad <= 0:
                raise ValueError("La cantidad debe ser mayor que cero.")
            if cantidad > p["stock"]:
                raise ValueError(f"Stock insuficiente. Disponible: {p['stock']:g}")
            precio = precio_unitario if precio_unitario is not None else p["precio_venta"]
            if precio < 0:
                raise ValueError("El precio no puede ser negativo.")
            conn.execute(
                "UPDATE productos SET stock=? WHERE id=?",
                (p["stock"] - cantidad, producto_id),
            )
            conn.execute(
                """
                INSERT INTO movimientos (producto_id, tipo, cantidad, costo_unitario, precio_unitario, fecha, nota)
                VALUES (?, 'salida', ?, ?, ?, ?, ?)
                """,
                (producto_id, cantidad, p["costo_promedio"], precio, self.ahora(), nota.strip()),
            )
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Analítica, panel, movimientos, sin movimiento y kardex
    # ------------------------------------------------------------------

    def resumen_dashboard(self) -> dict[str, Any]:
        conn = self.get_conn()
        try:
            valor = conn.execute("SELECT COALESCE(SUM(stock*costo_promedio), 0) v FROM productos").fetchone()["v"]
            ventas = conn.execute("SELECT COALESCE(SUM(cantidad*precio_unitario), 0) v FROM movimientos WHERE tipo='salida'").fetchone()["v"]
            costo_v = conn.execute("SELECT COALESCE(SUM(cantidad*costo_unitario), 0) v FROM movimientos WHERE tipo='salida'").fetchone()["v"]
            total_prod = conn.execute("SELECT COUNT(*) c FROM productos").fetchone()["c"]
        finally:
            conn.close()
        margen = ventas - costo_v
        margen_pct = (margen / ventas * 100) if ventas > 0 else 0.0
        alertas = self.stock_bajo()
        return {
            "valor_inventario": float(valor),
            "ventas": float(ventas),
            "costo_vendido": float(costo_v),
            "margen": float(margen),
            "margen_pct": float(margen_pct),
            "alertas": alertas,
            "total_productos": int(total_prod),
        }

    def rentabilidad_por_producto(self, busqueda: str = "") -> list[dict[str, Any]]:
        conn = self.get_conn()
        try:
            rows = conn.execute(
                """
                SELECT p.id, p.codigo, p.nombre, p.categoria, p.stock, p.stock_min,
                       p.precio_venta, p.costo_promedio,
                       COALESCE(SUM(CASE WHEN m.tipo='salida' THEN m.cantidad END), 0) AS unidades_vendidas,
                       COALESCE(SUM(CASE WHEN m.tipo='salida' THEN m.cantidad*m.precio_unitario END), 0) AS ingresos,
                       COALESCE(SUM(CASE WHEN m.tipo='salida' THEN m.cantidad*m.costo_unitario END), 0) AS costo_vendido
                FROM productos p
                LEFT JOIN movimientos m ON m.producto_id = p.id
                GROUP BY p.id
                ORDER BY ingresos DESC
                """
            ).fetchall()
        finally:
            conn.close()
        resultado: list[dict[str, Any]] = []
        q = busqueda.strip().lower()
        for r in rows:
            d = dict(r)
            if q and q not in d["codigo"].lower() and q not in d["nombre"].lower() and q not in (d["categoria"] or "").lower():
                continue
            d["margen"] = float(d["ingresos"] - d["costo_vendido"])
            d["margen_pct"] = (d["margen"] / d["ingresos"] * 100) if d["ingresos"] else 0.0
            d["alerta_margen"] = (d["ingresos"] > 0 and (d["margen"] < 0 or d["margen_pct"] < 15))
            resultado.append(d)
        return resultado

    def stock_bajo(self) -> list[dict[str, Any]]:
        conn = self.get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM productos WHERE stock <= stock_min ORDER BY stock ASC, nombre ASC"
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def listar_movimientos(self, tipo_filtro: str = "Todos", busqueda: str = "", limit: int = 500) -> list[dict[str, Any]]:
        conn = self.get_conn()
        try:
            sql = """
                SELECT m.*, p.codigo, p.nombre, prov.nombre AS proveedor_nombre
                FROM movimientos m
                JOIN productos p ON p.id = m.producto_id
                LEFT JOIN proveedores prov ON prov.id = m.proveedor_id
            """
            if tipo_filtro == "Entradas":
                sql += " WHERE m.tipo='entrada'"
            elif tipo_filtro == "Salidas":
                sql += " WHERE m.tipo='salida'"
            sql += f" ORDER BY m.id DESC LIMIT {int(limit)}"
            rows = [dict(r) for r in conn.execute(sql).fetchall()]
        finally:
            conn.close()
        q = busqueda.strip().lower()
        if not q:
            return rows
        return [
            m for m in rows
            if q in m["codigo"].lower()
            or q in m["nombre"].lower()
            or q in (m["proveedor_nombre"] or "").lower()
            or q in (m["nota"] or "").lower()
        ]

    def productos_sin_movimiento(self, dias: int = 30, busqueda: str = "") -> list[dict[str, Any]]:
        conn = self.get_conn()
        try:
            limite = (datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=dias)).strftime("%Y-%m-%d")
            rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT p.id, p.codigo, p.nombre, p.categoria, p.stock, p.costo_promedio, p.precio_venta,
                           MAX(m.fecha) AS ultima_venta
                    FROM productos p
                    LEFT JOIN movimientos m ON m.producto_id = p.id AND m.tipo = 'salida'
                    GROUP BY p.id
                    HAVING ultima_venta IS NULL OR ultima_venta < ?
                    ORDER BY ultima_venta ASC NULLS LAST
                    """,
                    (limite,),
                ).fetchall()
            ]
        finally:
            conn.close()
        q = busqueda.strip().lower()
        if not q:
            return rows
        return [
            p for p in rows
            if q in p["codigo"].lower()
            or q in p["nombre"].lower()
            or q in (p["categoria"] or "").lower()
        ]

    def capital_detenido(self, dias: int = 30) -> float:
        items = self.productos_sin_movimiento(dias)
        return sum(float(p["stock"]) * float(p["costo_promedio"]) for p in items)

    def kardex_producto(self, producto_id: int) -> list[dict[str, Any]]:
        conn = self.get_conn()
        try:
            rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT m.*, p.codigo, p.nombre, prov.nombre AS proveedor
                    FROM movimientos m
                    JOIN productos p ON p.id = m.producto_id
                    LEFT JOIN proveedores prov ON prov.id = m.proveedor_id
                    WHERE m.producto_id = ?
                    ORDER BY m.fecha ASC, m.id ASC
                    """,
                    (producto_id,),
                ).fetchall()
            ]
        finally:
            conn.close()
        saldo = 0.0
        for m in rows:
            if m["tipo"] == "entrada":
                saldo += m["cantidad"]
                m["total"] = float(m["cantidad"] * m["costo_unitario"])
            else:
                saldo -= m["cantidad"]
                m["total"] = float(m["cantidad"] * m["precio_unitario"])
            m["saldo"] = saldo
        return rows

    # ------------------------------------------------------------------
    # Exportación profesional a Excel (.xlsx) con azul #4472C4
    # ------------------------------------------------------------------

    @staticmethod
    def generar_excel_bytes(titulo_hoja: str, encabezados: list[str], filas: list[tuple[Any, ...]]) -> bytes:
        wb = Workbook()
        ws = wb.active
        ws.title = (titulo_hoja or "Reporte")[:31]

        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        alt_fill = PatternFill(start_color="EEF2F9", end_color="EEF2F9", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF", size=11)
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        num_align = Alignment(horizontal="right", vertical="center")
        thin = Side(style="thin", color="CBD5E1")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)

        end_col = chr(64 + min(len(encabezados), 26))
        ws.merge_cells(f"A1:{end_col}1")
        ws["A1"] = titulo_hoja
        ws["A1"].font = Font(bold=True, size=14, color="4472C4")
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 28

        row_start = 2
        for col_idx, col_name in enumerate(encabezados, start=1):
            cell = ws.cell(row=row_start, column=col_idx, value=col_name)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_align
            cell.border = border
        ws.row_dimensions[row_start].height = 22

        for r_idx, fila in enumerate(filas, start=row_start + 1):
            use_alt = (r_idx - row_start) % 2 == 0
            for c_idx, val in enumerate(fila, start=1):
                cell = ws.cell(row=r_idx, column=c_idx, value=val)
                cell.border = border
                if use_alt:
                    cell.fill = alt_fill
                if isinstance(val, (int, float)):
                    cell.alignment = num_align

        for c_idx, col_name in enumerate(encabezados, start=1):
            max_len = len(str(col_name))
            for fila in filas:
                max_len = max(max_len, len(str(fila[c_idx - 1])))
            ws.column_dimensions[chr(64 + c_idx)].width = min(max_len + 5, 48)

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def guardar_excel_local(self, nombre_base: str, titulo_hoja: str, encabezados: list[str], filas: list[tuple[Any, ...]]) -> str:
        os.makedirs(self.export_dir, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in nombre_base)
        fname = f"{safe}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        path = os.path.join(self.export_dir, fname)
        data = self.generar_excel_bytes(titulo_hoja, encabezados, filas)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def datos_excel_rentabilidad(self) -> tuple[str, list[str], list[tuple[Any, ...]]]:
        filas = [
            (
                r["codigo"],
                r["nombre"],
                r["categoria"],
                r["unidades_vendidas"],
                round(r["ingresos"], 2),
                round(r["costo_vendido"], 2),
                round(r["margen"], 2),
                round(r["margen_pct"], 1),
            )
            for r in self.rentabilidad_por_producto()
        ]
        return (
            "Reporte de Rentabilidad por Producto",
            ["Código", "Producto", "Categoría", "Unid. vend.", "Ingresos", "Costo vendido", "Margen", "Margen %"],
            filas,
        )

    def datos_excel_productos(self) -> tuple[str, list[str], list[tuple[Any, ...]]]:
        filas = [
            (
                p["codigo"],
                p["nombre"],
                p["categoria"],
                p["stock"],
                p["stock_min"],
                round(p["costo_promedio"], 2),
                round(p["precio_venta"], 2),
                round(p["stock"] * p["costo_promedio"], 2),
                p["proveedor_nombre"] or "-",
            )
            for p in self.listar_productos()
        ]
        return (
            "Listado de Productos",
            ["Código", "Nombre", "Categoría", "Stock", "Stock mín.", "Costo prom.", "Precio venta", "Valor stock", "Proveedor"],
            filas,
        )

    def datos_excel_movimientos(self) -> tuple[str, list[str], list[tuple[Any, ...]]]:
        filas = [
            (
                m["fecha"],
                f"{m['codigo']} - {m['nombre']}",
                "Entrada" if m["tipo"] == "entrada" else "Salida",
                m["cantidad"],
                round(m["costo_unitario"], 2),
                round(m["precio_unitario"], 2),
                round(m["cantidad"] * (m["precio_unitario"] if m["tipo"] == "salida" else m["costo_unitario"]), 2),
                m["proveedor_nombre"] or "-",
                m["nota"],
            )
            for m in self.listar_movimientos("Todos", "", limit=5000)
        ]
        return (
            "Historial de Movimientos",
            ["Fecha", "Producto", "Tipo", "Cantidad", "Costo unit.", "Precio unit.", "Total", "Proveedor", "Nota"],
            filas,
        )

    def datos_excel_sin_movimiento(self, dias: int = 30) -> tuple[str, list[str], list[tuple[Any, ...]]]:
        filas = [
            (
                p["codigo"],
                p["nombre"],
                p["categoria"],
                p["stock"],
                round(p["costo_promedio"], 2),
                round(p["precio_venta"], 2),
                p["ultima_venta"] or "Nunca",
            )
            for p in self.productos_sin_movimiento(dias)
        ]
        return (
            f"Productos sin venta ({dias} días)",
            ["Código", "Nombre", "Categoría", "Stock", "Costo prom.", "Precio venta", "Última venta"],
            filas,
        )

    def datos_excel_kardex(self, producto_id: int, etiqueta: str) -> tuple[str, list[str], list[tuple[Any, ...]]]:
        filas = [
            (
                m["fecha"],
                "Entrada" if m["tipo"] == "entrada" else "Salida",
                m["cantidad"],
                m["saldo"],
                round(m["costo_unitario"], 2),
                round(m["precio_unitario"], 2),
                round(m["total"], 2),
                m["proveedor"] or "-",
                m["nota"],
            )
            for m in self.kardex_producto(producto_id)
        ]
        return (
            f"Kardex - {etiqueta}",
            ["Fecha", "Tipo", "Cantidad", "Saldo", "Costo unit.", "Precio unit.", "Total", "Proveedor", "Nota"],
            filas,
        )
