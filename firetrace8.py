"""
FireTrace — Sistema de Trazabilidad Técnica para Detección de Incendios
Aplicación de escritorio 100% offline. SQLite + Python.
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import os
import sys
from datetime import datetime, date
import subprocess

# ─── Intento de importar librerías opcionales ───────────────────────────────
try:
    import ttkbootstrap as tb
    from ttkbootstrap.constants import *
    USE_BOOTSTRAP = True
except ImportError:
    USE_BOOTSTRAP = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

# ─── Base de datos ───────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "firetrace.db")

def get_conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS clientes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        contacto TEXT,
        telefono TEXT,
        email TEXT,
        direccion TEXT,
        notas TEXT,
        activo INTEGER DEFAULT 1,
        creado TEXT
    );

    CREATE TABLE IF NOT EXISTS equipos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cliente_id INTEGER NOT NULL,
        tipo TEXT NOT NULL,
        marca TEXT,
        modelo TEXT,
        numero_serie TEXT,
        ubicacion TEXT,
        zona TEXT,
        lazo TEXT,
        nodo TEXT,
        estado TEXT DEFAULT 'Operativo',
        fecha_instalacion TEXT,
        notas TEXT,
        FOREIGN KEY (cliente_id) REFERENCES clientes(id)
    );

    CREATE TABLE IF NOT EXISTS intervenciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        equipo_id INTEGER NOT NULL,
        cliente_id INTEGER NOT NULL,
        fecha TEXT NOT NULL,
        tipo TEXT NOT NULL,
        tipo_falla TEXT,
        descripcion_falla TEXT,
        accion_tomada TEXT,
        materiales TEXT,
        tiempo_minutos INTEGER,
        tecnico TEXT,
        estado TEXT DEFAULT 'Cerrado',
        observaciones TEXT,
        creado TEXT,
        FOREIGN KEY (equipo_id) REFERENCES equipos(id),
        FOREIGN KEY (cliente_id) REFERENCES clientes(id)
    );

    CREATE TABLE IF NOT EXISTS correctivos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        equipo_id INTEGER NOT NULL,
        cliente_id INTEGER NOT NULL,
        fecha_apertura TEXT NOT NULL,
        fecha_cierre TEXT,
        prioridad TEXT DEFAULT 'Media',
        descripcion TEXT,
        estado TEXT DEFAULT 'Pendiente',
        tecnico_asignado TEXT,
        notas TEXT,
        FOREIGN KEY (equipo_id) REFERENCES equipos(id),
        FOREIGN KEY (cliente_id) REFERENCES clientes(id)
    );

    CREATE TABLE IF NOT EXISTS agenda (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cliente_id INTEGER NOT NULL,
        fecha TEXT NOT NULL,
        hora TEXT,
        tipo TEXT,
        descripcion TEXT,
        estado TEXT DEFAULT 'Pendiente',
        notas TEXT,
        FOREIGN KEY (cliente_id) REFERENCES clientes(id)
    );

    CREATE TABLE IF NOT EXISTS proyectos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cliente_id INTEGER NOT NULL,
        nombre TEXT NOT NULL,
        descripcion TEXT,
        fecha_inicio TEXT,
        fecha_fin TEXT,
        estado TEXT DEFAULT 'Activo',
        notas TEXT,
        FOREIGN KEY (cliente_id) REFERENCES clientes(id)
    );

    CREATE TABLE IF NOT EXISTS cotizaciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        proyecto_id INTEGER NOT NULL,
        numero TEXT NOT NULL,
        descripcion TEXT,
        FOREIGN KEY (proyecto_id) REFERENCES proyectos(id)
    );

    CREATE TABLE IF NOT EXISTS actividades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cotizacion_id INTEGER NOT NULL,
        descripcion TEXT NOT NULL,
        estado TEXT DEFAULT '',
        numero_reporte TEXT,
        notas TEXT,
        orden INTEGER DEFAULT 0,
        FOREIGN KEY (cotizacion_id) REFERENCES cotizaciones(id)
    );
    """)
    conn.commit()
    conn.close()

# ─── Constantes ──────────────────────────────────────────────────────────────
TIPOS_EQUIPO = [
    "Detector de humo", "Detector de calor", "Detector de llama",
    "Central de detección", "Panel de alarma", "Módulo de control",
    "Módulo de monitoreo", "Rociador", "Supresor", "Lazo/Nodo", "Otro"
]
TIPOS_FALLA = [
    "Falla eléctrica", "Falla de sensor", "Falla de comunicación",
    "Falla de software/firmware", "Daño físico", "Suciedad/obstrucción",
    "Falsa alarma recurrente", "Sin alimentación", "Batería agotada",
    "Corrosión", "Humedad/agua", "Falla de zona", "Otro"
]
TIPOS_INTERVENCION = ["Correctivo", "Preventivo", "Inspección", "Instalación", "Diagnóstico"]
ESTADOS_EQUIPO = ["Operativo", "En falla", "Pendiente revisión", "Fuera de servicio", "Reemplazado"]
PRIORIDADES = ["Alta", "Media", "Baja"]

# ─── Validación de fechas ────────────────────────────────────────────────────
def validar_fecha(texto):
    """Retorna True si el texto es una fecha válida YYYY-MM-DD."""
    texto = texto.strip()
    if not texto:
        return False
    try:
        datetime.strptime(texto, "%Y-%m-%d")
        return True
    except ValueError:
        return False

def entry_fecha(parent, textvariable, width=15):
    """Entry de fecha con validación visual al perder foco."""
    e = tk.Entry(parent, textvariable=textvariable, width=width,
                 bg=CARD_BG, fg=TEXT_PRIMARY, insertbackground=C_DASHBOARD,
                 relief="flat", font=FONT_BODY,
                 highlightthickness=1, highlightcolor=ACCENT,
                 highlightbackground=BORDER)

    def on_focus_out(event):
        val = textvariable.get().strip()
        if val and not validar_fecha(val):
            e.config(highlightbackground=DANGER, highlightcolor=DANGER)
            e.config(fg=DANGER)
        else:
            e.config(highlightbackground=BORDER, highlightcolor=ACCENT)
            e.config(fg=TEXT_PRIMARY)

    def on_focus_in(event):
        e.config(highlightbackground=ACCENT, highlightcolor=ACCENT, fg=TEXT_PRIMARY)

    e.bind("<FocusOut>", on_focus_out)
    e.bind("<FocusIn>", on_focus_in)
    return e

# ─── Paleta CLARA — profesional, limpia, colores de módulo vivos ─────────────
# Fondos claros (blanco roto, grises muy suaves)
DARK_BG    = "#f0f2f5"   # fondo general — gris muy claro
SIDEBAR_BG = "#ffffff"   # sidebar blanco puro
PANEL_BG   = "#f7f8fa"   # paneles internos
CARD_BG    = "#ffffff"   # tarjetas/listas — blanco
CARD_H     = "#f0f2f5"   # hover de card
SEL_BG     = "#e3e8f0"   # selección en listas
BORDER     = "#dde1e9"   # bordes sutiles

TEXT_PRIMARY   = "#1a1c23"   # casi negro — máxima legibilidad
TEXT_SECONDARY = "#5a6070"   # gris medio
TEXT_MUTED     = "#9aa0ae"   # gris suave

# Colores de módulo — sólidos y vivos sobre fondo claro
C_DASHBOARD    = "#5c6bc0"   # índigo
C_CLIENTES     = "#00897b"   # teal oscuro
C_INTERV       = "#e53935"   # rojo
C_CORRECTIVOS  = "#f4511e"   # naranja quemado
C_AGENDA       = "#8e24aa"   # púrpura
C_PROYECTOS    = "#039be5"   # azul cielo
C_HISTORIAL    = "#43a047"   # verde

# Alias genéricos
ACCENT    = C_DASHBOARD
ACCENT2   = C_INTERV
SUCCESS   = "#43a047"
WARNING   = "#fb8c00"
DANGER    = "#e53935"
INFO      = "#039be5"

# Tipografía
FONT_TITLE  = ("Segoe UI", 18, "bold")
FONT_HEADER = ("Segoe UI", 11, "bold")
FONT_BODY   = ("Segoe UI", 10)
FONT_SMALL  = ("Segoe UI", 9)
FONT_MONO   = ("Consolas", 10)

MODULE_COLORS = [C_DASHBOARD, C_CLIENTES, C_INTERV, C_CORRECTIVOS,
                 C_AGENDA, C_PROYECTOS, C_HISTORIAL]

# ─── Helpers UI — Fedora Launcher Style ──────────────────────────────────────
def _setup_ttk_styles():
    s = ttk.Style()
    try: s.theme_use("clam")
    except: pass
    # Treeview claro
    s.configure("FT.Treeview",
                background=CARD_BG, foreground=TEXT_PRIMARY,
                fieldbackground=CARD_BG, rowheight=30,
                font=FONT_BODY, borderwidth=0)
    s.configure("FT.Treeview.Heading",
                background=DARK_BG, foreground=TEXT_SECONDARY,
                font=("Segoe UI", 9, "bold"), relief="flat", padding=(6,5))
    s.map("FT.Treeview",
          background=[("selected", SEL_BG)],
          foreground=[("selected", TEXT_PRIMARY)])
    # Scrollbar discreta
    s.configure("Thin.Vertical.TScrollbar",
                background=BORDER, troughcolor=DARK_BG,
                borderwidth=0, relief="flat", arrowsize=12)
    # Combobox claro
    s.configure("FT.TCombobox",
                fieldbackground=CARD_BG, background=CARD_BG,
                foreground=TEXT_PRIMARY, selectbackground=SEL_BG,
                selectforeground=TEXT_PRIMARY,
                bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                arrowcolor=TEXT_SECONDARY, padding=5)
    s.map("FT.TCombobox", bordercolor=[("focus", C_DASHBOARD)])
    # Notebook limpio
    s.configure("TNotebook", background=PANEL_BG, borderwidth=0)
    s.configure("TNotebook.Tab",
                background=DARK_BG, foreground=TEXT_SECONDARY,
                font=FONT_BODY, padding=[12,6])
    s.map("TNotebook.Tab",
          background=[("selected", CARD_BG)],
          foreground=[("selected", TEXT_PRIMARY)])

def styled_frame(parent, bg=None, **kw):
    return tk.Frame(parent, bg=bg or PANEL_BG, **kw)

def label(parent, text, font=None, fg=None, bg=None, **kw):
    return tk.Label(parent, text=text,
                    font=font or FONT_BODY,
                    fg=fg or TEXT_PRIMARY,
                    bg=bg or PANEL_BG, **kw)

def btn(parent, text, cmd, color=None, fg=None, width=None, **kw):
    bg_c = color or C_DASHBOARD
    fg_c = fg or TEXT_PRIMARY
    # Calcular hover (color ligeramente más brillante)
    b = tk.Button(parent, text=text, command=cmd,
                  bg=bg_c, fg=fg_c,
                  font=("Segoe UI", 10, "bold"),
                  relief="flat", cursor="hand2",
                  activebackground=bg_c, activeforeground=fg_c,
                  bd=0, padx=14, pady=8, **kw)
    if width: b.config(width=width)
    def _enter(e): b.config(relief="groove")
    def _leave(e): b.config(relief="flat")
    b.bind("<Enter>", _enter)
    b.bind("<Leave>", _leave)
    return b

def entry(parent, textvariable=None, width=30, **kw):
    e = tk.Entry(parent, textvariable=textvariable, width=width,
                 bg=CARD_BG, fg=TEXT_PRIMARY, insertbackground=TEXT_PRIMARY,
                 relief="flat", font=FONT_BODY,
                 highlightthickness=1, highlightcolor=C_DASHBOARD,
                 highlightbackground=BORDER, **kw)
    e.bind("<FocusIn>",  lambda ev: e.config(highlightbackground=C_DASHBOARD, bg="#fafeff"))
    e.bind("<FocusOut>", lambda ev: e.config(highlightbackground=BORDER, bg=CARD_BG))
    return e

def combo(parent, values, textvariable=None, width=28, **kw):
    c = ttk.Combobox(parent, values=values, textvariable=textvariable,
                     width=width, font=FONT_BODY, style="FT.TCombobox", **kw)
    return c

def text_area(parent, height=4, width=40, **kw):
    t = tk.Text(parent, height=height, width=width,
                bg=CARD_BG, fg=TEXT_PRIMARY, insertbackground=C_DASHBOARD,
                relief="flat", font=FONT_BODY,
                highlightthickness=1, highlightcolor=C_DASHBOARD,
                highlightbackground=BORDER,
                selectbackground=SEL_BG, selectforeground=TEXT_PRIMARY,
                wrap="word", **kw)
    return t

def separator(parent, bg=BORDER, horizontal=True):
    return tk.Frame(parent, bg=bg, height=1 if horizontal else 0,
                    width=0 if horizontal else 1)

def form_row(parent, lbl_text, widget, row, col=0, lbl_width=20):
    label(parent, lbl_text, fg=TEXT_SECONDARY).grid(
        row=row, column=col, sticky="w", padx=(0,8), pady=3)
    widget.grid(row=row, column=col+1, sticky="ew", pady=3)

def make_tree(parent, columns, headings, col_widths=None, accent=None):
    """Treeview con heading coloreado según módulo."""
    accent = accent or C_DASHBOARD
    # Crear estilo único por color para que no choquen entre tabs
    style_name = f"FT{accent.replace('#','')}.Treeview"
    s = ttk.Style()
    s.configure(style_name,
                background=CARD_BG, foreground=TEXT_PRIMARY,
                fieldbackground=CARD_BG, rowheight=30,
                font=FONT_BODY, borderwidth=0)
    s.configure(f"{style_name}.Heading",
                background=DARK_BG, foreground=accent,
                font=("Segoe UI", 9, "bold"), relief="flat", padding=(6,5))
    s.map(style_name,
          background=[("selected", accent)],
          foreground=[("selected", TEXT_PRIMARY)])

    frame = tk.Frame(parent, bg=PANEL_BG,
                     highlightthickness=1, highlightbackground=BORDER)
    tree = ttk.Treeview(frame, columns=columns, show="headings",
                        style=style_name)
    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)

    for i, (col, head) in enumerate(zip(columns, headings)):
        tree.heading(col, text=head.upper())
        w = col_widths[i] if col_widths else 120
        tree.column(col, width=w, minwidth=40)

    tree.pack(side="left", fill="both", expand=True)
    vsb.pack(side="right", fill="y")
    tree.tag_configure("oddrow",  background="#f0f2f5")
    tree.tag_configure("evenrow", background=CARD_BG)
    return frame, tree

# ─── VENTANA MODAL BASE ───────────────────────────────────────────────────────
class Modal(tk.Toplevel):
    def __init__(self, parent, title, width=600, height=500):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=PANEL_BG)
        self.geometry(f"{width}x{height}")
        self.resizable(True, True)
        self.grab_set()
        self.focus_set()
        # Header
        hdr = tk.Frame(self, bg=PANEL_BG, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text=title, font=FONT_HEADER, fg=TEXT_PRIMARY, bg=PANEL_BG).pack(padx=16)
        separator(self).pack(fill="x")
        # Content area
        self.content = tk.Frame(self, bg=PANEL_BG)
        self.content.pack(fill="both", expand=True, padx=16, pady=12)

# ─── MÓDULO: CLIENTES ─────────────────────────────────────────────────────────
class ClientesTab(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL_BG)
        self._build()
        self.load()

    def _build(self):
        # Toolbar
        tb_frame = tk.Frame(self, bg="#26a69a", pady=8)
        tb_frame.pack(fill="x")
        label(tb_frame, "  Clientes y Equipos", font=FONT_HEADER, fg=TEXT_PRIMARY, bg="#26a69a").pack(side="left")
        btn(tb_frame, "+ Nuevo Cliente", self.nuevo).pack(side="right", padx=8)

        # Search
        sf = tk.Frame(self, bg=PANEL_BG, pady=6)
        sf.pack(fill="x", padx=8)
        label(sf, "Buscar:", fg=TEXT_SECONDARY).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.load())
        entry(sf, textvariable=self.search_var, width=40).pack(side="left", padx=6)

        # Tree
        cols = ("id", "nombre", "contacto", "telefono", "email", "equipos", "activo")
        heads = ("ID", "Nombre", "Contacto", "Teléfono", "Email", "Equipos", "Estado")
        widths = (40, 200, 150, 110, 170, 60, 80)
        tf, self.tree = make_tree(self, cols, heads, widths)
        tf.pack(fill="both", expand=True, padx=8, pady=4)
        self.tree.bind("<Double-1>", lambda e: self.editar())

        # Bottom buttons
        bf = tk.Frame(self, bg=PANEL_BG, pady=6)
        bf.pack(fill="x", padx=8)
        btn(bf, "✎ Editar", self.editar, color=CARD_BG).pack(side="left", padx=4)
        btn(bf, "🗑 Eliminar", self.eliminar, color="#3a1a1a").pack(side="left", padx=4)
        btn(bf, "📋 Ver Equipos", self.ver_equipos, color=CARD_BG).pack(side="left", padx=4)
        btn(bf, "📄 Historial", self.ver_historial, color=CARD_BG).pack(side="left", padx=4)

    def load(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        q = self.search_var.get().strip()
        conn = get_conn()
        c = conn.cursor()
        sql = """
            SELECT cl.id, cl.nombre, cl.contacto, cl.telefono, cl.email,
                   COUNT(eq.id), CASE cl.activo WHEN 1 THEN 'Activo' ELSE 'Inactivo' END
            FROM clientes cl
            LEFT JOIN equipos eq ON eq.cliente_id = cl.id
            WHERE cl.nombre LIKE ? OR cl.contacto LIKE ?
            GROUP BY cl.id ORDER BY cl.nombre
        """
        c.execute(sql, (f"%{q}%", f"%{q}%"))
        for i, row in enumerate(c.fetchall()):
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            self.tree.insert("", "end", values=row, tags=(tag,))
        conn.close()

    def _get_selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona un cliente primero.")
            return None
        return self.tree.item(sel[0])["values"][0]

    def nuevo(self):
        ClienteForm(self, None, self.load)

    def editar(self):
        cid = self._get_selected_id()
        if cid:
            ClienteForm(self, cid, self.load)

    def eliminar(self):
        cid = self._get_selected_id()
        if not cid:
            return
        if messagebox.askyesno("Confirmar", "¿Eliminar este cliente y todos sus datos?"):
            conn = get_conn()
            conn.execute("DELETE FROM intervenciones WHERE cliente_id=?", (cid,))
            conn.execute("DELETE FROM correctivos WHERE cliente_id=?", (cid,))
            conn.execute("DELETE FROM agenda WHERE cliente_id=?", (cid,))
            conn.execute("DELETE FROM equipos WHERE cliente_id=?", (cid,))
            conn.execute("DELETE FROM clientes WHERE id=?", (cid,))
            conn.commit()
            conn.close()
            self.load()

    def ver_equipos(self):
        cid = self._get_selected_id()
        if cid:
            conn = get_conn()
            nombre = conn.execute("SELECT nombre FROM clientes WHERE id=?", (cid,)).fetchone()[0]
            conn.close()
            EquiposVentana(self, cid, nombre)

    def ver_historial(self):
        cid = self._get_selected_id()
        if cid:
            conn = get_conn()
            nombre = conn.execute("SELECT nombre FROM clientes WHERE id=?", (cid,)).fetchone()[0]
            conn.close()
            HistorialVentana(self, cid, nombre)

class ClienteForm(Modal):
    def __init__(self, parent, cliente_id, callback):
        titulo = "Editar Cliente" if cliente_id else "Nuevo Cliente"
        super().__init__(parent, titulo, 520, 420)
        self.cliente_id = cliente_id
        self.callback = callback
        self._build()
        if cliente_id:
            self._load()

    def _build(self):
        f = self.content
        f.columnconfigure(1, weight=1)
        self.vars = {}
        fields = [
            ("Nombre *", "nombre"), ("Contacto", "contacto"),
            ("Teléfono", "telefono"), ("Email", "email"),
            ("Dirección", "direccion"),
        ]
        for i, (lbl_txt, key) in enumerate(fields):
            label(f, lbl_txt, fg=TEXT_SECONDARY).grid(row=i, column=0, sticky="w", padx=(0,10), pady=4)
            v = tk.StringVar()
            self.vars[key] = v
            entry(f, textvariable=v, width=35).grid(row=i, column=1, sticky="ew", pady=4)

        label(f, "Notas", fg=TEXT_SECONDARY).grid(row=len(fields), column=0, sticky="nw", pady=4)
        self.notas = text_area(f, height=3, width=35)
        self.notas.grid(row=len(fields), column=1, sticky="ew", pady=4)

        bf = tk.Frame(self, bg=PANEL_BG, pady=8)
        bf.pack(fill="x", padx=16)
        btn(bf, "💾 Guardar", self._save).pack(side="right", padx=4)
        btn(bf, "Cancelar", self.destroy, color=CARD_BG).pack(side="right", padx=4)

    def _load(self):
        conn = get_conn()
        row = conn.execute("SELECT nombre,contacto,telefono,email,direccion,notas FROM clientes WHERE id=?",
                           (self.cliente_id,)).fetchone()
        conn.close()
        keys = ["nombre","contacto","telefono","email","direccion"]
        for k, v in zip(keys, row):
            self.vars[k].set(v or "")
        self.notas.insert("1.0", row[5] or "")

    def _save(self):
        nombre = self.vars["nombre"].get().strip()
        if not nombre:
            messagebox.showerror("Error", "El nombre es obligatorio.")
            return
        data = {k: v.get().strip() for k, v in self.vars.items()}
        data["notas"] = self.notas.get("1.0", "end").strip()
        conn = get_conn()
        if self.cliente_id:
            conn.execute("""UPDATE clientes SET nombre=?,contacto=?,telefono=?,email=?,direccion=?,notas=?
                           WHERE id=?""",
                        (data["nombre"],data["contacto"],data["telefono"],
                         data["email"],data["direccion"],data["notas"],self.cliente_id))
        else:
            conn.execute("""INSERT INTO clientes (nombre,contacto,telefono,email,direccion,notas)
                           VALUES (?,?,?,?,?,?)""",
                        (data["nombre"],data["contacto"],data["telefono"],
                         data["email"],data["direccion"],data["notas"]))
        conn.commit()
        conn.close()
        self.callback()
        self.destroy()

# ─── MÓDULO: EQUIPOS ─────────────────────────────────────────────────────────
class EquiposVentana(Modal):
    def __init__(self, parent, cliente_id, cliente_nombre):
        super().__init__(parent, f"Equipos — {cliente_nombre}", 800, 500)
        self.cliente_id = cliente_id
        self.cliente_nombre = cliente_nombre
        self._build()
        self.load()

    def _build(self):
        f = self.content
        bf = tk.Frame(f, bg=PANEL_BG)
        bf.pack(fill="x", pady=(0,6))
        btn(bf, "+ Nuevo Equipo", self.nuevo).pack(side="left")
        btn(bf, "✎ Editar", self.editar, color=CARD_BG).pack(side="left", padx=4)
        btn(bf, "🗑 Eliminar", self.eliminar, color="#3a1a1a").pack(side="left", padx=4)
        btn(bf, "📋 Historial equipo", self.historial_equipo, color=CARD_BG).pack(side="left", padx=4)

        cols = ("id","tipo","marca","modelo","serie","ubicacion","zona","lazo","estado")
        heads = ("ID","Tipo","Marca","Modelo","Serie","Ubicación","Zona","Lazo","Estado")
        widths = (35,120,90,100,100,120,80,60,110)
        tf, self.tree = make_tree(f, cols, heads, widths)
        tf.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda e: self.editar())

    def load(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        conn = get_conn()
        rows = conn.execute("""SELECT id,tipo,marca,modelo,numero_serie,ubicacion,zona,lazo,estado
                               FROM equipos WHERE cliente_id=? ORDER BY tipo,ubicacion""",
                            (self.cliente_id,)).fetchall()
        conn.close()
        for r in rows:
            estado = r[8]
            tag = "ok" if estado == "Operativo" else "warn" if estado in ("Pendiente revisión","En falla") else "off"
            self.tree.insert("", "end", values=r, tags=(tag,))
        self.tree.tag_configure("ok", foreground=SUCCESS)
        self.tree.tag_configure("warn", foreground=WARNING)
        self.tree.tag_configure("off", foreground=DANGER)

    def _get_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona un equipo.")
            return None
        return self.tree.item(sel[0])["values"][0]

    def nuevo(self):
        EquipoForm(self, None, self.cliente_id, self.load)

    def editar(self):
        eid = self._get_id()
        if eid:
            EquipoForm(self, eid, self.cliente_id, self.load)

    def eliminar(self):
        eid = self._get_id()
        if not eid:
            return
        if messagebox.askyesno("Confirmar", "¿Eliminar este equipo?"):
            conn = get_conn()
            conn.execute("DELETE FROM equipos WHERE id=?", (eid,))
            conn.commit()
            conn.close()
            self.load()

    def historial_equipo(self):
        eid = self._get_id()
        if eid:
            conn = get_conn()
            row = conn.execute("SELECT tipo,modelo,ubicacion FROM equipos WHERE id=?", (eid,)).fetchone()
            conn.close()
            nombre = f"{row[0]} {row[1] or ''} — {row[2] or ''}"
            HistorialEquipoVentana(self, eid, nombre)

class EquipoForm(Modal):
    def __init__(self, parent, equipo_id, cliente_id, callback):
        titulo = "Editar Equipo" if equipo_id else "Nuevo Equipo"
        super().__init__(parent, titulo, 540, 520)
        self.equipo_id = equipo_id
        self.cliente_id = cliente_id
        self.callback = callback
        self._build()
        if equipo_id:
            self._load()

    def _build(self):
        f = self.content
        f.columnconfigure(1, weight=1)
        self.vars = {}

        rows_cfg = [
            ("Tipo *", "tipo", "combo", TIPOS_EQUIPO),
            ("Marca", "marca", "entry", None),
            ("Modelo", "modelo", "entry", None),
            ("Nº Serie", "numero_serie", "entry", None),
            ("Ubicación", "ubicacion", "entry", None),
            ("Zona", "zona", "entry", None),
            ("Lazo", "lazo", "entry", None),
            ("Nodo", "nodo", "entry", None),
            ("Estado *", "estado", "combo", ESTADOS_EQUIPO),
            ("Fecha instalación\n(YYYY-MM-DD)", "fecha_instalacion", "entry", None),
        ]
        for i, (lbl_txt, key, wtype, opts) in enumerate(rows_cfg):
            label(f, lbl_txt, fg=TEXT_SECONDARY).grid(row=i, column=0, sticky="w", padx=(0,10), pady=3)
            v = tk.StringVar()
            self.vars[key] = v
            if wtype == "combo":
                combo(f, opts, textvariable=v, width=28).grid(row=i, column=1, sticky="ew", pady=3)
            else:
                entry(f, textvariable=v, width=30).grid(row=i, column=1, sticky="ew", pady=3)

        label(f, "Notas", fg=TEXT_SECONDARY).grid(row=len(rows_cfg), column=0, sticky="nw", pady=3)
        self.notas = text_area(f, height=2, width=30)
        self.notas.grid(row=len(rows_cfg), column=1, sticky="ew", pady=3)

        bf = tk.Frame(self, bg=PANEL_BG, pady=8)
        bf.pack(fill="x", padx=16)
        btn(bf, "💾 Guardar", self._save).pack(side="right", padx=4)
        btn(bf, "Cancelar", self.destroy, color=CARD_BG).pack(side="right", padx=4)

    def _load(self):
        conn = get_conn()
        row = conn.execute("""SELECT tipo,marca,modelo,numero_serie,ubicacion,zona,lazo,nodo,
                                     estado,fecha_instalacion,notas FROM equipos WHERE id=?""",
                           (self.equipo_id,)).fetchone()
        conn.close()
        keys = ["tipo","marca","modelo","numero_serie","ubicacion","zona","lazo","nodo","estado","fecha_instalacion"]
        for k, v in zip(keys, row):
            self.vars[k].set(v or "")
        self.notas.insert("1.0", row[10] or "")

    def _save(self):
        if not self.vars["tipo"].get():
            messagebox.showerror("Error", "El tipo es obligatorio.")
            return
        d = {k: v.get().strip() for k, v in self.vars.items()}
        d["notas"] = self.notas.get("1.0", "end").strip()
        conn = get_conn()
        if self.equipo_id:
            conn.execute("""UPDATE equipos SET tipo=?,marca=?,modelo=?,numero_serie=?,ubicacion=?,
                           zona=?,lazo=?,nodo=?,estado=?,fecha_instalacion=?,notas=?
                           WHERE id=?""",
                        (d["tipo"],d["marca"],d["modelo"],d["numero_serie"],d["ubicacion"],
                         d["zona"],d["lazo"],d["nodo"],d["estado"],d["fecha_instalacion"],
                         d["notas"],self.equipo_id))
        else:
            conn.execute("""INSERT INTO equipos (cliente_id,tipo,marca,modelo,numero_serie,ubicacion,
                           zona,lazo,nodo,estado,fecha_instalacion,notas)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (self.cliente_id,d["tipo"],d["marca"],d["modelo"],d["numero_serie"],
                         d["ubicacion"],d["zona"],d["lazo"],d["nodo"],d["estado"],
                         d["fecha_instalacion"],d["notas"]))
        conn.commit()
        conn.close()
        self.callback()
        self.destroy()

# ─── MÓDULO: INTERVENCIONES ───────────────────────────────────────────────────
class IntervencionesTab(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL_BG)
        self._build()
        self.load()

    def _build(self):
        tb_frame = tk.Frame(self, bg="#ef5350", pady=8)
        tb_frame.pack(fill="x")
        label(tb_frame, "  Intervenciones Técnicas", font=FONT_HEADER, fg=TEXT_PRIMARY, bg="#ef5350").pack(side="left")
        btn(tb_frame, "+ Nuevo Servicio", self.nueva).pack(side="right", padx=8)

        # Filtros
        ff = tk.Frame(self, bg=PANEL_BG, pady=6)
        ff.pack(fill="x", padx=8)
        label(ff, "Cliente:", fg=TEXT_SECONDARY).pack(side="left")
        self.filtro_cliente = tk.StringVar()
        self.filtro_cliente.trace_add("write", lambda *a: self.load())
        self._clientes_list = ["(Todos)"]
        self.combo_cliente = combo(ff, self._clientes_list, textvariable=self.filtro_cliente, width=22)
        self.combo_cliente.pack(side="left", padx=6)
        self.filtro_cliente.set("(Todos)")
        label(ff, "  Tipo:", fg=TEXT_SECONDARY).pack(side="left")
        self.filtro_tipo = tk.StringVar(value="(Todos)")
        self.filtro_tipo.trace_add("write", lambda *a: self.load())
        combo(ff, ["(Todos)"] + TIPOS_INTERVENCION, textvariable=self.filtro_tipo, width=14).pack(side="left", padx=6)
        self._refresh_clientes()

        cols = ("id","fecha","cliente","equipo","tipo","falla","accion","tecnico","tiempo","estado")
        heads = ("ID","Fecha","Cliente","Equipo","Tipo","Tipo Falla","Acción","Técnico","Min","Estado")
        widths = (35,90,140,140,90,120,160,100,50,80)
        tf, self.tree = make_tree(self, cols, heads, widths)
        tf.pack(fill="both", expand=True, padx=8, pady=4)
        self.tree.bind("<Double-1>", lambda e: self.editar())

        bf = tk.Frame(self, bg=PANEL_BG, pady=6)
        bf.pack(fill="x", padx=8)
        btn(bf, "✎ Editar", self.editar, color=CARD_BG).pack(side="left", padx=4)
        btn(bf, "🗑 Eliminar", self.eliminar, color="#3a1a1a").pack(side="left", padx=4)

    def _refresh_clientes(self):
        conn = get_conn()
        rows = conn.execute("SELECT nombre FROM clientes WHERE activo=1 ORDER BY nombre").fetchall()
        conn.close()
        self._clientes_list = ["(Todos)"] + [r[0] for r in rows]
        self.combo_cliente["values"] = self._clientes_list

    def load(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        filtro_c = self.filtro_cliente.get()
        filtro_t = self.filtro_tipo.get()
        conn = get_conn()
        sql = """
            SELECT i.id, i.fecha, cl.nombre,
                   eq.tipo || ' ' || COALESCE(eq.modelo,'') || ' (' || COALESCE(eq.ubicacion,'') || ')',
                   i.tipo, i.tipo_falla, SUBSTR(COALESCE(i.accion_tomada,''),1,40),
                   i.tecnico, i.tiempo_minutos, i.estado
            FROM intervenciones i
            JOIN clientes cl ON cl.id=i.cliente_id
            JOIN equipos eq ON eq.id=i.equipo_id
            WHERE 1=1
        """
        params = []
        if filtro_c != "(Todos)":
            sql += " AND cl.nombre=?"
            params.append(filtro_c)
        if filtro_t != "(Todos)":
            sql += " AND i.tipo=?"
            params.append(filtro_t)
        sql += " ORDER BY i.fecha DESC, i.id DESC"
        rows = conn.execute(sql, params).fetchall()
        conn.close()
        for i, r in enumerate(rows):
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            self.tree.insert("", "end", values=r, tags=(tag,))

    def _get_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona un servicio.")
            return None
        return self.tree.item(sel[0])["values"][0]

    def nueva(self):
        self._refresh_clientes()
        IntervencionForm(self, None, None, self.load)

    def editar(self):
        iid = self._get_id()
        if iid:
            IntervencionForm(self, iid, None, self.load)

    def eliminar(self):
        iid = self._get_id()
        if not iid:
            return
        if messagebox.askyesno("Confirmar", "¿Eliminar este Servicio?"):
            conn = get_conn()
            conn.execute("DELETE FROM intervenciones WHERE id=?", (iid,))
            conn.commit()
            conn.close()
            self.load()

class IntervencionForm(Modal):
    def __init__(self, parent, intervencion_id, cliente_id_preselect, callback):
        titulo = "Editar Servicio" if intervencion_id else "Nuevo Servicio"
        super().__init__(parent, titulo, 620, 620)
        self.intervencion_id = intervencion_id
        self.cliente_id_preselect = cliente_id_preselect
        self.callback = callback
        self.equipos_map = {}
        self._build()
        if intervencion_id:
            self._load()

    def _build(self):
        f = self.content
        f.columnconfigure(1, weight=1)
        self.vars = {}

        # Cliente
        label(f, "Cliente *", fg=TEXT_SECONDARY).grid(row=0, column=0, sticky="w", padx=(0,10), pady=4)
        self.cliente_var = tk.StringVar()
        conn = get_conn()
        clientes = conn.execute("SELECT id, nombre FROM clientes WHERE activo=1 ORDER BY nombre").fetchall()
        conn.close()
        self.clientes_map = {c[1]: c[0] for c in clientes}
        self.combo_cl = combo(f, list(self.clientes_map.keys()), textvariable=self.cliente_var, width=30)
        self.combo_cl.grid(row=0, column=1, sticky="ew", pady=4)
        self.combo_cl.bind("<<ComboboxSelected>>", self._on_cliente)
        self.combo_cl.bind("<FocusOut>", self._on_cliente)

        # Equipo
        label(f, "Equipo *", fg=TEXT_SECONDARY).grid(row=1, column=0, sticky="w", padx=(0,10), pady=4)
        self.equipo_var = tk.StringVar()
        eq_frame = tk.Frame(f, bg=PANEL_BG)
        eq_frame.grid(row=1, column=1, sticky="ew", pady=4)
        self.combo_eq = combo(eq_frame, [], textvariable=self.equipo_var, width=22)
        self.combo_eq.pack(side="left")
        btn(eq_frame, "↻", self._on_cliente, color=CARD_BG, width=2).pack(side="left", padx=4)
        btn(eq_frame, "+ Equipo", self._agregar_equipo, color=CARD_BG).pack(side="left")

        # Fecha
        label(f, "Fecha *\n(YYYY-MM-DD)", fg=TEXT_SECONDARY).grid(row=2, column=0, sticky="w", padx=(0,10), pady=4)
        self.vars["fecha"] = tk.StringVar(value=date.today().isoformat())
        entry_fecha(f, textvariable=self.vars["fecha"], width=15).grid(row=2, column=1, sticky="w", pady=4)

        # Tipo, tipo_falla, tecnico, tiempo
        simple = [
            (3, "Tipo *", "tipo", "combo", TIPOS_INTERVENCION),
            (4, "Tipo de Falla", "tipo_falla", "combo", TIPOS_FALLA),
            (5, "Técnico", "tecnico", "entry", None),
            (6, "Tiempo (min)", "tiempo_minutos", "entry", None),
            (7, "Estado", "estado", "combo", ["Cerrado", "Pendiente", "En proceso"]),
        ]
        for row_n, lbl_txt, key, wtype, opts in simple:
            label(f, lbl_txt, fg=TEXT_SECONDARY).grid(row=row_n, column=0, sticky="w", padx=(0,10), pady=3)
            v = tk.StringVar()
            self.vars[key] = v
            if wtype == "combo":
                combo(f, opts, textvariable=v, width=30).grid(row=row_n, column=1, sticky="ew", pady=3)
            else:
                entry(f, textvariable=v, width=15).grid(row=row_n, column=1, sticky="w", pady=3)

        # Textos largos
        for i, (lbl_txt, key) in enumerate([
            ("Descripción\nde falla", "descripcion_falla"),
            ("Acción tomada", "accion_tomada"),
            ("Materiales", "materiales"),
            ("Observaciones", "observaciones"),
        ]):
            r = 8 + i
            label(f, lbl_txt, fg=TEXT_SECONDARY).grid(row=r, column=0, sticky="nw", padx=(0,10), pady=3)
            t = text_area(f, height=2, width=35)
            t.grid(row=r, column=1, sticky="ew", pady=3)
            self.vars[key] = t

        bf = tk.Frame(self, bg=PANEL_BG, pady=8)
        bf.pack(fill="x", padx=16)
        btn(bf, "💾 Guardar", self._save).pack(side="right", padx=4)
        btn(bf, "Cancelar", self.destroy, color=CARD_BG).pack(side="right", padx=4)

        if self.cliente_id_preselect:
            conn = get_conn()
            nombre = conn.execute("SELECT nombre FROM clientes WHERE id=?",
                                  (self.cliente_id_preselect,)).fetchone()
            conn.close()
            if nombre:
                self.cliente_var.set(nombre[0])
                self._on_cliente()

    def _on_cliente(self, event=None):
        nombre = self.cliente_var.get()
        cid = self.clientes_map.get(nombre)
        if not cid:
            return
        conn = get_conn()
        rows = conn.execute("""SELECT id, tipo || ' ' || COALESCE(modelo,'') || ' (' || COALESCE(ubicacion,'') || ')'
                               FROM equipos WHERE cliente_id=? ORDER BY tipo""", (cid,)).fetchall()
        conn.close()
        self.equipos_map = {r[1]: r[0] for r in rows}
        self.combo_eq["values"] = list(self.equipos_map.keys())
        if not self.equipos_map:
            self.combo_eq.set("⚠ Sin equipos — usa '+ Equipo' para agregar")

    def _agregar_equipo(self):
        nombre = self.cliente_var.get()
        cid = self.clientes_map.get(nombre)
        if not cid:
            messagebox.showwarning("Aviso", "Primero selecciona un cliente.")
            return
        EquipoForm(self, None, cid, lambda: self._on_cliente())

    def _load(self):
        conn = get_conn()
        row = conn.execute("""
            SELECT i.*, cl.nombre, eq.tipo || ' ' || COALESCE(eq.modelo,'') || ' (' || COALESCE(eq.ubicacion,'') || ')'
            FROM intervenciones i
            JOIN clientes cl ON cl.id=i.cliente_id
            JOIN equipos eq ON eq.id=i.equipo_id
            WHERE i.id=?""", (self.intervencion_id,)).fetchone()
        conn.close()
        self.cliente_var.set(row[15])
        self._on_cliente()
        self.equipo_var.set(row[16])
        mapping = {
            "fecha": row[3], "tipo": row[4], "tipo_falla": row[5],
            "tecnico": row[7], "tiempo_minutos": str(row[9] or ""),
            "estado": row[10]
        }
        for k, v in mapping.items():
            self.vars[k].set(v or "")
        text_mapping = {
            "descripcion_falla": row[6], "accion_tomada": row[8],
            "materiales": row[11], "observaciones": row[12]
        }
        for k, v in text_mapping.items():
            self.vars[k].delete("1.0", "end")
            self.vars[k].insert("1.0", v or "")

    def _save(self):
        cliente_nombre = self.cliente_var.get()
        equipo_nombre = self.equipo_var.get()
        if not cliente_nombre or not equipo_nombre:
            messagebox.showerror("Error", "Selecciona cliente y equipo.")
            return
        cid = self.clientes_map.get(cliente_nombre)
        if not cid:
            messagebox.showerror("Error", "Cliente no válido. Selecciónalo de la lista.")
            return
        # Forzar carga del mapa de equipos por si no se disparó _on_cliente
        if not self.equipos_map:
            self._on_cliente()
        eid = self.equipos_map.get(equipo_nombre)
        if not eid:
            messagebox.showerror("Error", "Equipo no válido. Selecciónalo de la lista.")
            return
        fecha = self.vars["fecha"].get().strip()
        if not fecha or not validar_fecha(fecha):
            messagebox.showerror("Error", "Fecha inválida. Usa el formato YYYY-MM-DD\nEjemplo: 2025-03-15")
            return

        def gv(k):
            v = self.vars[k]
            if isinstance(v, tk.StringVar):
                return v.get().strip()
            return v.get("1.0", "end").strip()

        tiempo = gv("tiempo_minutos")
        try:
            tiempo = int(tiempo) if tiempo else None
        except:
            tiempo = None

        conn = get_conn()
        if self.intervencion_id:
            conn.execute("""UPDATE intervenciones SET equipo_id=?,cliente_id=?,fecha=?,tipo=?,
                           tipo_falla=?,descripcion_falla=?,accion_tomada=?,tecnico=?,
                           tiempo_minutos=?,estado=?,materiales=?,observaciones=?
                           WHERE id=?""",
                        (eid,cid,fecha,gv("tipo"),gv("tipo_falla"),gv("descripcion_falla"),
                         gv("accion_tomada"),gv("tecnico"),tiempo,gv("estado"),
                         gv("materiales"),gv("observaciones"),self.intervencion_id))
        else:
            conn.execute("""INSERT INTO intervenciones (equipo_id,cliente_id,fecha,tipo,tipo_falla,
                           descripcion_falla,accion_tomada,tecnico,tiempo_minutos,estado,materiales,observaciones)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (eid,cid,fecha,gv("tipo"),gv("tipo_falla"),gv("descripcion_falla"),
                         gv("accion_tomada"),gv("tecnico"),tiempo,gv("estado"),
                         gv("materiales"),gv("observaciones")))
        conn.commit()
        conn.close()
        self.callback()
        self.destroy()

# ─── MÓDULO: CORRECTIVOS ─────────────────────────────────────────────────────
class CorrectivosTab(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL_BG)
        self._build()
        self.load()

    def _build(self):
        tb_frame = tk.Frame(self, bg="#ff7043", pady=8)
        tb_frame.pack(fill="x")
        label(tb_frame, "  Correctivos", font=FONT_HEADER, fg=TEXT_PRIMARY, bg="#ff7043").pack(side="left")
        btn(tb_frame, "+ Nuevo Correctivo", self.nuevo).pack(side="right", padx=8)

        ff = tk.Frame(self, bg=PANEL_BG, pady=6)
        ff.pack(fill="x", padx=8)
        label(ff, "Estado:", fg=TEXT_SECONDARY).pack(side="left")
        self.filtro_estado = tk.StringVar(value="Pendiente")
        self.filtro_estado.trace_add("write", lambda *a: self.load())
        combo(ff, ["(Todos)", "Pendiente", "En proceso", "Cerrado"], textvariable=self.filtro_estado, width=14).pack(side="left", padx=6)
        label(ff, "  Prioridad:", fg=TEXT_SECONDARY).pack(side="left")
        self.filtro_prio = tk.StringVar(value="(Todos)")
        self.filtro_prio.trace_add("write", lambda *a: self.load())
        combo(ff, ["(Todos)"] + PRIORIDADES, textvariable=self.filtro_prio, width=10).pack(side="left", padx=6)

        cols = ("id","cliente","equipo","prioridad","apertura","cierre","tecnico","descripcion","estado")
        heads = ("ID","Cliente","Equipo","Prioridad","Apertura","Cierre","Técnico","Descripción","Estado")
        widths = (35,130,140,70,90,90,100,180,90)
        tf, self.tree = make_tree(self, cols, heads, widths)
        tf.pack(fill="both", expand=True, padx=8, pady=4)
        self.tree.bind("<Double-1>", lambda e: self.editar())

        bf = tk.Frame(self, bg=PANEL_BG, pady=6)
        bf.pack(fill="x", padx=8)
        btn(bf, "✎ Editar", self.editar, color=CARD_BG).pack(side="left", padx=4)
        btn(bf, "✓ Cerrar", self.cerrar, color="#1a3a1a").pack(side="left", padx=4)
        btn(bf, "🗑 Eliminar", self.eliminar, color="#3a1a1a").pack(side="left", padx=4)

    def load(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        estado = self.filtro_estado.get()
        prio = self.filtro_prio.get()
        conn = get_conn()
        sql = """
            SELECT c.id, cl.nombre,
                   eq.tipo || ' ' || COALESCE(eq.modelo,''),
                   c.prioridad, c.fecha_apertura, COALESCE(c.fecha_cierre,'—'),
                   COALESCE(c.tecnico_asignado,'—'), SUBSTR(COALESCE(c.descripcion,''),1,40), c.estado
            FROM correctivos c
            JOIN clientes cl ON cl.id=c.cliente_id
            JOIN equipos eq ON eq.id=c.equipo_id
            WHERE 1=1
        """
        params = []
        if estado != "(Todos)":
            sql += " AND c.estado=?"
            params.append(estado)
        if prio != "(Todos)":
            sql += " AND c.prioridad=?"
            params.append(prio)
        sql += " ORDER BY CASE c.prioridad WHEN 'Alta' THEN 1 WHEN 'Media' THEN 2 ELSE 3 END, c.fecha_apertura"
        rows = conn.execute(sql, params).fetchall()
        conn.close()
        for r in rows:
            prio_val = r[3]
            tag = "alta" if prio_val == "Alta" else "media" if prio_val == "Media" else "baja"
            self.tree.insert("", "end", values=r, tags=(tag,))
        self.tree.tag_configure("alta", foreground=DANGER)
        self.tree.tag_configure("media", foreground=WARNING)
        self.tree.tag_configure("baja", foreground=TEXT_SECONDARY)

    def _get_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona un correctivo.")
            return None
        return self.tree.item(sel[0])["values"][0]

    def nuevo(self):
        CorrectivoForm(self, None, self.load)

    def editar(self):
        cid = self._get_id()
        if cid:
            CorrectivoForm(self, cid, self.load)

    def cerrar(self):
        cid = self._get_id()
        if not cid:
            return
        if messagebox.askyesno("Confirmar", "¿Marcar como cerrado?"):
            conn = get_conn()
            conn.execute("UPDATE correctivos SET estado='Cerrado', fecha_cierre=? WHERE id=?",
                        (date.today().isoformat(), cid))
            conn.commit()
            conn.close()
            self.load()

    def eliminar(self):
        cid = self._get_id()
        if not cid:
            return
        if messagebox.askyesno("Confirmar", "¿Eliminar este correctivo?"):
            conn = get_conn()
            conn.execute("DELETE FROM correctivos WHERE id=?", (cid,))
            conn.commit()
            conn.close()
            self.load()

class CorrectivoForm(Modal):
    def __init__(self, parent, correctivo_id, callback):
        titulo = "Editar Correctivo" if correctivo_id else "Nuevo Correctivo"
        super().__init__(parent, titulo, 560, 480)
        self.correctivo_id = correctivo_id
        self.callback = callback
        self.equipos_map = {}
        self._build()
        if correctivo_id:
            self._load()

    def _build(self):
        f = self.content
        f.columnconfigure(1, weight=1)
        self.vars = {}

        label(f, "Cliente *", fg=TEXT_SECONDARY).grid(row=0, column=0, sticky="w", padx=(0,10), pady=4)
        self.cliente_var = tk.StringVar()
        conn = get_conn()
        clientes = conn.execute("SELECT id, nombre FROM clientes WHERE activo=1 ORDER BY nombre").fetchall()
        conn.close()
        self.clientes_map = {c[1]: c[0] for c in clientes}
        cb = combo(f, list(self.clientes_map.keys()), textvariable=self.cliente_var, width=30)
        cb.grid(row=0, column=1, sticky="ew", pady=4)
        cb.bind("<<ComboboxSelected>>", self._on_cliente)
        cb.bind("<FocusOut>", self._on_cliente)

        label(f, "Equipo *", fg=TEXT_SECONDARY).grid(row=1, column=0, sticky="w", padx=(0,10), pady=4)
        self.equipo_var = tk.StringVar()
        eq_frame = tk.Frame(f, bg=PANEL_BG)
        eq_frame.grid(row=1, column=1, sticky="ew", pady=4)
        self.combo_eq = combo(eq_frame, [], textvariable=self.equipo_var, width=22)
        self.combo_eq.pack(side="left")
        btn(eq_frame, "↻", self._on_cliente, color=CARD_BG, width=2).pack(side="left", padx=4)
        btn(eq_frame, "+ Equipo", self._agregar_equipo, color=CARD_BG).pack(side="left")

        fields = [
            (2, "Prioridad *", "prioridad", "combo", PRIORIDADES),
            (3, "Técnico asignado", "tecnico_asignado", "entry", None),
            (4, "Fecha apertura *\n(YYYY-MM-DD)", "fecha_apertura", "entry", None),
            (5, "Estado", "estado", "combo", ["Pendiente","En proceso","Cerrado"]),
        ]
        for row_n, lbl_txt, key, wtype, opts in fields:
            label(f, lbl_txt, fg=TEXT_SECONDARY).grid(row=row_n, column=0, sticky="w", padx=(0,10), pady=3)
            v = tk.StringVar()
            if key == "fecha_apertura":
                v.set(date.today().isoformat())
            elif key == "prioridad":
                v.set("Media")
            elif key == "estado":
                v.set("Pendiente")
            self.vars[key] = v
            if key == "fecha_apertura":
                entry_fecha(f, textvariable=v, width=15).grid(row=row_n, column=1, sticky="w", pady=3)
            elif wtype == "combo":
                combo(f, opts, textvariable=v, width=28).grid(row=row_n, column=1, sticky="ew", pady=3)
            else:
                entry(f, textvariable=v, width=20).grid(row=row_n, column=1, sticky="w", pady=3)

        label(f, "Descripción", fg=TEXT_SECONDARY).grid(row=6, column=0, sticky="nw", pady=3)
        self.desc = text_area(f, height=3, width=35)
        self.desc.grid(row=6, column=1, sticky="ew", pady=3)

        label(f, "Notas", fg=TEXT_SECONDARY).grid(row=7, column=0, sticky="nw", pady=3)
        self.notas = text_area(f, height=2, width=35)
        self.notas.grid(row=7, column=1, sticky="ew", pady=3)

        bf = tk.Frame(self, bg=PANEL_BG, pady=8)
        bf.pack(fill="x", padx=16)
        btn(bf, "💾 Guardar", self._save).pack(side="right", padx=4)
        btn(bf, "Cancelar", self.destroy, color=CARD_BG).pack(side="right", padx=4)

    def _on_cliente(self, event=None):
        nombre = self.cliente_var.get()
        cid = self.clientes_map.get(nombre)
        if not cid:
            return
        conn = get_conn()
        rows = conn.execute("""SELECT id, tipo || ' ' || COALESCE(modelo,'') || ' (' || COALESCE(ubicacion,'') || ')'
                               FROM equipos WHERE cliente_id=? ORDER BY tipo""", (cid,)).fetchall()
        conn.close()
        self.equipos_map = {r[1]: r[0] for r in rows}
        self.combo_eq["values"] = list(self.equipos_map.keys())
        if not self.equipos_map:
            self.combo_eq.set("⚠ Sin equipos — usa '+ Equipo' para agregar")

    def _agregar_equipo(self):
        nombre = self.cliente_var.get()
        cid = self.clientes_map.get(nombre)
        if not cid:
            messagebox.showwarning("Aviso", "Primero selecciona un cliente.")
            return
        EquipoForm(self, None, cid, lambda: self._on_cliente())

    def _load(self):
        conn = get_conn()
        row = conn.execute("""
            SELECT c.*, cl.nombre,
                   eq.tipo || ' ' || COALESCE(eq.modelo,'') || ' (' || COALESCE(eq.ubicacion,'') || ')'
            FROM correctivos c
            JOIN clientes cl ON cl.id=c.cliente_id
            JOIN equipos eq ON eq.id=c.equipo_id
            WHERE c.id=?""", (self.correctivo_id,)).fetchone()
        conn.close()
        self.cliente_var.set(row[10])
        self._on_cliente()
        self.equipo_var.set(row[11])
        m = {"prioridad": row[4], "tecnico_asignado": row[7], "fecha_apertura": row[3], "estado": row[8]}
        for k, v in m.items():
            self.vars[k].set(v or "")
        self.desc.insert("1.0", row[5] or "")
        self.notas.insert("1.0", row[9] or "")

    def _save(self):
        cn = self.cliente_var.get()
        en = self.equipo_var.get()
        if not cn or not en:
            messagebox.showerror("Error", "Selecciona cliente y equipo.")
            return
        cid = self.clientes_map.get(cn)
        if not cid:
            messagebox.showerror("Error", "Cliente no válido. Selecciónalo de la lista.")
            return
        # Forzar carga del mapa de equipos por si no se disparó _on_cliente
        if not self.equipos_map:
            self._on_cliente()
        eid = self.equipos_map.get(en)
        if not eid:
            messagebox.showerror("Error", "Equipo no válido. Selecciónalo de la lista.")
            return
        d = {k: v.get().strip() for k, v in self.vars.items()}
        if not validar_fecha(d["fecha_apertura"]):
            messagebox.showerror("Error", "Fecha inválida. Usa el formato YYYY-MM-DD\nEjemplo: 2025-03-15")
            return
        conn = get_conn()
        if self.correctivo_id:
            conn.execute("""UPDATE correctivos SET equipo_id=?,cliente_id=?,prioridad=?,
                           tecnico_asignado=?,fecha_apertura=?,estado=?,descripcion=?,notas=?
                           WHERE id=?""",
                        (eid,cid,d["prioridad"],d["tecnico_asignado"],d["fecha_apertura"],
                         d["estado"],self.desc.get("1.0","end").strip(),
                         self.notas.get("1.0","end").strip(),self.correctivo_id))
        else:
            conn.execute("""INSERT INTO correctivos (equipo_id,cliente_id,prioridad,tecnico_asignado,
                           fecha_apertura,estado,descripcion,notas)
                           VALUES (?,?,?,?,?,?,?,?)""",
                        (eid,cid,d["prioridad"],d["tecnico_asignado"],d["fecha_apertura"],
                         d["estado"],self.desc.get("1.0","end").strip(),
                         self.notas.get("1.0","end").strip()))
        conn.commit()
        conn.close()
        self.callback()
        self.destroy()

# ─── MÓDULO: AGENDA ───────────────────────────────────────────────────────────
class AgendaTab(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL_BG)
        self._build()
        self.load()

    def _build(self):
        tb_frame = tk.Frame(self, bg="#ab47bc", pady=8)
        tb_frame.pack(fill="x")
        label(tb_frame, "  Agenda de Visitas", font=FONT_HEADER, fg=TEXT_PRIMARY, bg="#ab47bc").pack(side="left")
        btn(tb_frame, "+ Nueva Visita", self.nueva).pack(side="right", padx=8)

        ff = tk.Frame(self, bg=PANEL_BG, pady=6)
        ff.pack(fill="x", padx=8)
        label(ff, "Estado:", fg=TEXT_SECONDARY).pack(side="left")
        self.filtro = tk.StringVar(value="Pendiente")
        self.filtro.trace_add("write", lambda *a: self.load())
        combo(ff, ["(Todos)","Pendiente","Completado","Cancelado"], textvariable=self.filtro, width=14).pack(side="left", padx=6)

        cols = ("id","fecha","hora","cliente","tipo","descripcion","estado")
        heads = ("ID","Fecha","Hora","Cliente","Tipo","Descripción","Estado")
        widths = (35,90,60,160,110,220,90)
        tf, self.tree = make_tree(self, cols, heads, widths)
        tf.pack(fill="both", expand=True, padx=8, pady=4)
        self.tree.bind("<Double-1>", lambda e: self.editar())

        bf = tk.Frame(self, bg=PANEL_BG, pady=6)
        bf.pack(fill="x", padx=8)
        btn(bf, "✎ Editar", self.editar, color=CARD_BG).pack(side="left", padx=4)
        btn(bf, "✓ Completar", self.completar, color="#1a3a1a").pack(side="left", padx=4)
        btn(bf, "🗑 Eliminar", self.eliminar, color="#3a1a1a").pack(side="left", padx=4)

    def load(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        estado = self.filtro.get()
        conn = get_conn()
        sql = """SELECT a.id, a.fecha, COALESCE(a.hora,'—'), cl.nombre, COALESCE(a.tipo,'—'),
                        SUBSTR(COALESCE(a.descripcion,''),1,50), a.estado
                 FROM agenda a JOIN clientes cl ON cl.id=a.cliente_id
                 WHERE 1=1"""
        params = []
        if estado != "(Todos)":
            sql += " AND a.estado=?"
            params.append(estado)
        sql += " ORDER BY a.fecha, a.hora"
        rows = conn.execute(sql, params).fetchall()
        conn.close()
        for r in rows:
            today = date.today().isoformat()
            tag = "today" if r[1] == today else "past" if r[1] < today else ""
            self.tree.insert("", "end", values=r, tags=(tag,))
        self.tree.tag_configure("today", foreground=ACCENT)
        self.tree.tag_configure("past", foreground=TEXT_SECONDARY)

    def _get_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona una visita.")
            return None
        return self.tree.item(sel[0])["values"][0]

    def nueva(self):
        AgendaForm(self, None, self.load)

    def editar(self):
        aid = self._get_id()
        if aid:
            AgendaForm(self, aid, self.load)

    def completar(self):
        aid = self._get_id()
        if not aid:
            return
        conn = get_conn()
        conn.execute("UPDATE agenda SET estado='Completado' WHERE id=?", (aid,))
        conn.commit()
        conn.close()
        self.load()

    def eliminar(self):
        aid = self._get_id()
        if not aid:
            return
        if messagebox.askyesno("Confirmar", "¿Eliminar esta visita?"):
            conn = get_conn()
            conn.execute("DELETE FROM agenda WHERE id=?", (aid,))
            conn.commit()
            conn.close()
            self.load()

class AgendaForm(Modal):
    def __init__(self, parent, agenda_id, callback):
        titulo = "Editar Visita" if agenda_id else "Nueva Visita"
        super().__init__(parent, titulo, 520, 400)
        self.agenda_id = agenda_id
        self.callback = callback
        self._build()
        if agenda_id:
            self._load()

    def _build(self):
        f = self.content
        f.columnconfigure(1, weight=1)
        self.vars = {}

        label(f, "Cliente *", fg=TEXT_SECONDARY).grid(row=0, column=0, sticky="w", padx=(0,10), pady=4)
        self.cliente_var = tk.StringVar()
        conn = get_conn()
        clientes = conn.execute("SELECT id, nombre FROM clientes WHERE activo=1 ORDER BY nombre").fetchall()
        conn.close()
        self.clientes_map = {c[1]: c[0] for c in clientes}
        combo(f, list(self.clientes_map.keys()), textvariable=self.cliente_var, width=30).grid(row=0, column=1, sticky="ew", pady=4)

        fields = [
            (1, "Fecha *\n(YYYY-MM-DD)", "fecha"),
            (2, "Hora (HH:MM)", "hora"),
            (3, "Tipo", "tipo"),
            (4, "Estado", "estado"),
        ]
        defaults = {"fecha": date.today().isoformat(), "estado": "Pendiente"}
        for row_n, lbl_txt, key in fields:
            label(f, lbl_txt, fg=TEXT_SECONDARY).grid(row=row_n, column=0, sticky="w", padx=(0,10), pady=3)
            v = tk.StringVar(value=defaults.get(key, ""))
            self.vars[key] = v
            if key == "fecha":
                entry_fecha(f, textvariable=v, width=12).grid(row=row_n, column=1, sticky="w", pady=3)
            elif key == "tipo":
                combo(f, ["Mantenimiento preventivo","Correctivo","Inspección","Instalación","Revisión general","Otro"],
                      textvariable=v, width=28).grid(row=row_n, column=1, sticky="ew", pady=3)
            elif key == "estado":
                combo(f, ["Pendiente","Completado","Cancelado"], textvariable=v, width=14).grid(row=row_n, column=1, sticky="w", pady=3)
            else:
                entry(f, textvariable=v, width=20).grid(row=row_n, column=1, sticky="w", pady=3)

        label(f, "Descripción", fg=TEXT_SECONDARY).grid(row=5, column=0, sticky="nw", pady=3)
        self.desc = text_area(f, height=3, width=35)
        self.desc.grid(row=5, column=1, sticky="ew", pady=3)
        label(f, "Notas", fg=TEXT_SECONDARY).grid(row=6, column=0, sticky="nw", pady=3)
        self.notas = text_area(f, height=2, width=35)
        self.notas.grid(row=6, column=1, sticky="ew", pady=3)

        bf = tk.Frame(self, bg=PANEL_BG, pady=8)
        bf.pack(fill="x", padx=16)
        btn(bf, "💾 Guardar", self._save).pack(side="right", padx=4)
        btn(bf, "Cancelar", self.destroy, color=CARD_BG).pack(side="right", padx=4)

    def _load(self):
        conn = get_conn()
        row = conn.execute("""SELECT a.*, cl.nombre FROM agenda a JOIN clientes cl ON cl.id=a.cliente_id
                              WHERE a.id=?""", (self.agenda_id,)).fetchone()
        conn.close()
        self.cliente_var.set(row[8])
        m = {"fecha": row[2], "hora": row[3], "tipo": row[4], "estado": row[6]}
        for k, v in m.items():
            self.vars[k].set(v or "")
        self.desc.insert("1.0", row[5] or "")
        self.notas.insert("1.0", row[7] or "")

    def _save(self):
        cn = self.cliente_var.get()
        if not cn:
            messagebox.showerror("Error", "Selecciona un cliente.")
            return
        cid = self.clientes_map.get(cn)
        d = {k: v.get().strip() for k, v in self.vars.items()}
        if not validar_fecha(d["fecha"]):
            messagebox.showerror("Error", "Fecha inválida. Usa el formato YYYY-MM-DD\nEjemplo: 2025-03-15")
            return
        conn = get_conn()
        if self.agenda_id:
            conn.execute("""UPDATE agenda SET cliente_id=?,fecha=?,hora=?,tipo=?,
                           descripcion=?,estado=?,notas=? WHERE id=?""",
                        (cid,d["fecha"],d["hora"],d["tipo"],
                         self.desc.get("1.0","end").strip(),d["estado"],
                         self.notas.get("1.0","end").strip(),self.agenda_id))
        else:
            conn.execute("""INSERT INTO agenda (cliente_id,fecha,hora,tipo,descripcion,estado,notas)
                           VALUES (?,?,?,?,?,?,?)""",
                        (cid,d["fecha"],d["hora"],d["tipo"],
                         self.desc.get("1.0","end").strip(),d["estado"],
                         self.notas.get("1.0","end").strip()))
        conn.commit()
        conn.close()
        self.callback()
        self.destroy()

# ─── MÓDULO: HISTORIAL ────────────────────────────────────────────────────────
class HistorialVentana(Modal):
    def __init__(self, parent, cliente_id, cliente_nombre):
        super().__init__(parent, f"Historial — {cliente_nombre}", 900, 550)
        self.cliente_id = cliente_id
        self.cliente_nombre = cliente_nombre
        self._build()
        self.load()

    def _build(self):
        f = self.content
        ff = tk.Frame(f, bg=PANEL_BG)
        ff.pack(fill="x", pady=(0,6))
        label(ff, "Desde:", fg=TEXT_SECONDARY).pack(side="left")
        self.desde = tk.StringVar()
        entry(ff, textvariable=self.desde, width=11).pack(side="left", padx=4)
        label(ff, "Hasta:", fg=TEXT_SECONDARY).pack(side="left", padx=(8,0))
        self.hasta = tk.StringVar()
        entry(ff, textvariable=self.hasta, width=11).pack(side="left", padx=4)
        btn(ff, "🔍 Filtrar", self.load, color=CARD_BG).pack(side="left", padx=6)
        if HAS_REPORTLAB:
            btn(ff, "📄 Exportar PDF", self.exportar_pdf).pack(side="right", padx=4)
        else:
            label(ff, "  (instala reportlab para PDF)", fg=TEXT_SECONDARY).pack(side="right")

        cols = ("fecha","equipo","tipo","falla","accion","tecnico","tiempo","estado")
        heads = ("Fecha","Equipo","Tipo","Tipo Falla","Acción Tomada","Técnico","Min","Estado")
        widths = (90,160,90,120,200,100,50,80)
        tf, self.tree = make_tree(f, cols, heads, widths)
        tf.pack(fill="both", expand=True)

    def load(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        conn = get_conn()
        sql = """
            SELECT i.fecha,
                   eq.tipo || ' ' || COALESCE(eq.modelo,'') || ' (' || COALESCE(eq.ubicacion,'') || ')',
                   i.tipo, COALESCE(i.tipo_falla,'—'), SUBSTR(COALESCE(i.accion_tomada,''),1,50),
                   COALESCE(i.tecnico,'—'), COALESCE(i.tiempo_minutos,'—'), i.estado
            FROM intervenciones i
            JOIN equipos eq ON eq.id=i.equipo_id
            WHERE i.cliente_id=?
        """
        params = [self.cliente_id]
        desde = self.desde.get().strip()
        hasta = self.hasta.get().strip()
        if desde:
            sql += " AND i.fecha>=?"
            params.append(desde)
        if hasta:
            sql += " AND i.fecha<=?"
            params.append(hasta)
        sql += " ORDER BY i.fecha DESC"
        rows = conn.execute(sql, params).fetchall()
        conn.close()
        for i, r in enumerate(rows):
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            self.tree.insert("", "end", values=r, tags=(tag,))

    def exportar_pdf(self):
        if not HAS_REPORTLAB:
            messagebox.showerror("Error", "Instala reportlab: pip install reportlab")
            return
        conn = get_conn()
        sql = """
            SELECT i.fecha,
                   eq.tipo || ' ' || COALESCE(eq.modelo,'') || ' (' || COALESCE(eq.ubicacion,'') || ')',
                   i.tipo, COALESCE(i.tipo_falla,'—'), COALESCE(i.descripcion_falla,''),
                   COALESCE(i.accion_tomada,''), COALESCE(i.materiales,''),
                   COALESCE(i.tecnico,'—'), COALESCE(i.tiempo_minutos,''), i.estado,
                   COALESCE(i.observaciones,'')
            FROM intervenciones i
            JOIN equipos eq ON eq.id=i.equipo_id
            WHERE i.cliente_id=?
        """
        params = [self.cliente_id]
        desde = self.desde.get().strip()
        hasta = self.hasta.get().strip()
        if desde:
            sql += " AND i.fecha>=?"
            params.append(desde)
        if hasta:
            sql += " AND i.fecha<=?"
            params.append(hasta)
        sql += " ORDER BY i.fecha"
        rows = conn.execute(sql, params).fetchall()
        cl_row = conn.execute("SELECT nombre,contacto,telefono,email,direccion FROM clientes WHERE id=?",
                              (self.cliente_id,)).fetchone()
        equipos = conn.execute("""SELECT tipo,marca,modelo,numero_serie,ubicacion,zona,lazo,estado
                                   FROM equipos WHERE cliente_id=? ORDER BY tipo""",
                               (self.cliente_id,)).fetchall()
        conn.close()

        from tkinter import filedialog
        filepath = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialfile=f"Reporte_{self.cliente_nombre}_{date.today().isoformat()}.pdf"
        )
        if not filepath:
            return

        generar_pdf_reporte(filepath, cl_row, equipos, rows, desde, hasta)
        messagebox.showinfo("PDF generado", f"Reporte guardado en:\n{filepath}")
        try:
            os.startfile(filepath)
        except:
            try:
                subprocess.Popen(["xdg-open", filepath])
            except:
                pass

class HistorialEquipoVentana(Modal):
    def __init__(self, parent, equipo_id, equipo_nombre):
        super().__init__(parent, f"Historial Equipo — {equipo_nombre}", 850, 500)
        self.equipo_id = equipo_id
        self._build()
        self.load()

    def _build(self):
        f = self.content
        cols = ("fecha","tipo","falla","accion","tecnico","tiempo","estado","obs")
        heads = ("Fecha","Tipo","Tipo Falla","Acción Tomada","Técnico","Min","Estado","Observaciones")
        widths = (90,90,120,200,100,50,80,150)
        tf, self.tree = make_tree(f, cols, heads, widths)
        tf.pack(fill="both", expand=True)

    def load(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        conn = get_conn()
        rows = conn.execute("""
            SELECT fecha, tipo, COALESCE(tipo_falla,'—'), SUBSTR(COALESCE(accion_tomada,''),1,50),
                   COALESCE(tecnico,'—'), COALESCE(tiempo_minutos,'—'), estado,
                   SUBSTR(COALESCE(observaciones,''),1,40)
            FROM intervenciones WHERE equipo_id=? ORDER BY fecha DESC""",
            (self.equipo_id,)).fetchall()
        conn.close()
        for i, r in enumerate(rows):
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            self.tree.insert("", "end", values=r, tags=(tag,))

# ─── MÓDULO: DASHBOARD ────────────────────────────────────────────────────────
class DashboardTab(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL_BG)
        self._build()
        self.refresh()

    def _build(self):
        tb_frame = tk.Frame(self, bg=C_DASHBOARD, pady=8)
        tb_frame.pack(fill="x")
        label(tb_frame, "  Dashboard", font=FONT_HEADER, fg=TEXT_PRIMARY, bg=C_DASHBOARD).pack(side="left")
        btn(tb_frame, "↻ Actualizar", self.refresh, color=CARD_BG).pack(side="right", padx=8)

        # KPI Cards row
        self.kpi_frame = tk.Frame(self, bg=PANEL_BG)
        self.kpi_frame.pack(fill="x", padx=12, pady=12)

        # Tabs debajo de KPIs
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=4)

        self.frame_pend = tk.Frame(nb, bg=CARD_BG)
        self.frame_fallas = tk.Frame(nb, bg=CARD_BG)
        self.frame_agenda = tk.Frame(nb, bg=CARD_BG)
        nb.add(self.frame_pend, text="  Correctivos Pendientes  ")
        nb.add(self.frame_fallas, text="  Top Fallas  ")
        nb.add(self.frame_agenda, text="  Próximas Visitas  ")

        cols = ("cliente","equipo","prioridad","apertura","tecnico")
        heads = ("Cliente","Equipo","Prioridad","Fecha Apertura","Técnico")
        widths = (160,160,80,100,120)
        _, self.tree_pend = make_tree(self.frame_pend, cols, heads, widths)
        self.tree_pend.pack(fill="both", expand=True)

        cols2 = ("falla","cantidad","porcentaje")
        heads2 = ("Tipo de Falla","Cantidad","% del Total")
        widths2 = (200,100,100)
        _, self.tree_fallas = make_tree(self.frame_fallas, cols2, heads2, widths2)
        self.tree_fallas.pack(fill="both", expand=True)

        cols3 = ("fecha","hora","cliente","tipo","descripcion")
        heads3 = ("Fecha","Hora","Cliente","Tipo","Descripción")
        widths3 = (90,60,150,130,200)
        _, self.tree_agenda = make_tree(self.frame_agenda, cols3, heads3, widths3)
        self.tree_agenda.pack(fill="both", expand=True)

    def _kpi_card(self, parent, title, value, subtitle="", color=None):
        color = color or C_DASHBOARD
        icons_map = {
            "Clientes Activos": "👥",
            "Equipos Registrados": "🔧",
            "Correctivos Abiertos": "⚠️",
            "Servicios (mes)": "📋",
            "Equipos con Falla": "🔴",
        }
        icon = icons_map.get(title, "●")

        # Tarjeta con color sólido en la franja superior
        c = tk.Frame(parent, bg=CARD_BG,
                     highlightthickness=1, highlightbackground=BORDER)
        tk.Frame(c, bg=color, height=4).pack(fill="x")

        inner = tk.Frame(c, bg=CARD_BG, padx=18, pady=16)
        inner.pack(fill="both", expand=True)

        # Icono grande con fondo de color suave
        # Fondo del icono — versión clara del color (mezcla con blanco)
        def _lighten(hex_color):
            r = int(hex_color[1:3],16); g = int(hex_color[3:5],16); b = int(hex_color[5:7],16)
            r = r + (255-r)*7//10; g = g + (255-g)*7//10; b = b + (255-b)*7//10
            return f"#{r:02x}{g:02x}{b:02x}"
        icon_bg_color = _lighten(color) if color.startswith("#") and len(color)==7 else CARD_BG
        icon_bg = tk.Frame(inner, bg=icon_bg_color, padx=8, pady=6)
        icon_bg.pack(anchor="w", pady=(0,8))
        tk.Label(icon_bg, text=icon, font=("Segoe UI Emoji", 22),
                 bg=icon_bg_color, fg=color).pack()

        # Label título
        tk.Label(inner, text=title.upper(),
                 font=("Segoe UI", 8, "bold"),
                 fg=TEXT_SECONDARY, bg=CARD_BG).pack(anchor="w")

        # Número grande — color del módulo
        tk.Label(inner, text=str(value),
                 font=("Segoe UI", 36, "bold"),
                 fg=color, bg=CARD_BG).pack(anchor="w", pady=(4,2))
        if subtitle:
            tk.Label(inner, text=subtitle,
                     font=FONT_SMALL, fg=TEXT_MUTED,
                     bg=CARD_BG).pack(anchor="w")

        # Hover
        def _e(e): c.config(highlightbackground=color)
        def _l(e): c.config(highlightbackground=BORDER)
        c.bind("<Enter>", _e); c.bind("<Leave>", _l)
        return c

    def refresh(self):
        for w in self.kpi_frame.winfo_children():
            w.destroy()

        conn = get_conn()
        total_clientes = conn.execute("SELECT COUNT(*) FROM clientes WHERE activo=1").fetchone()[0]
        total_equipos = conn.execute("SELECT COUNT(*) FROM equipos").fetchone()[0]
        correctivos_abiertos = conn.execute("SELECT COUNT(*) FROM correctivos WHERE estado IN ('Pendiente','En proceso')").fetchone()[0]
        correctivos_alta = conn.execute("SELECT COUNT(*) FROM correctivos WHERE estado='Pendiente' AND prioridad='Alta'").fetchone()[0]
        intervenciones_mes = conn.execute("""SELECT COUNT(*) FROM intervenciones
                                             WHERE strftime('%Y-%m', fecha) = strftime('%Y-%m', 'now')""").fetchone()[0]
        equipos_falla = conn.execute("SELECT COUNT(*) FROM equipos WHERE estado IN ('En falla','Pendiente revisión')").fetchone()[0]

        kpis = [
            ("Clientes Activos",    total_clientes,        "",                                      C_CLIENTES),
            ("Equipos Registrados", total_equipos,         "",                                      C_PROYECTOS),
            ("Correctivos Abiertos",correctivos_abiertos,  f"{correctivos_alta} alta prioridad",    C_CORRECTIVOS if correctivos_abiertos > 0 else C_HISTORIAL),
            ("Servicios (mes)",     intervenciones_mes,    "mes en curso",                          C_INTERV),
            ("Equipos con Falla",   equipos_falla,         "",                                      DANGER if equipos_falla > 0 else C_HISTORIAL),
        ]
        for i, (t, v, s, c) in enumerate(kpis):
            card = self._kpi_card(self.kpi_frame, t, v, s, c)
            card.grid(row=0, column=i, sticky="ew", padx=6)
            self.kpi_frame.columnconfigure(i, weight=1)

        # Correctivos pendientes
        for r in self.tree_pend.get_children():
            self.tree_pend.delete(r)
        rows = conn.execute("""
            SELECT cl.nombre, eq.tipo || ' ' || COALESCE(eq.modelo,''),
                   c.prioridad, c.fecha_apertura, COALESCE(c.tecnico_asignado,'—')
            FROM correctivos c
            JOIN clientes cl ON cl.id=c.cliente_id
            JOIN equipos eq ON eq.id=c.equipo_id
            WHERE c.estado IN ('Pendiente','En proceso')
            ORDER BY CASE c.prioridad WHEN 'Alta' THEN 1 WHEN 'Media' THEN 2 ELSE 3 END
            LIMIT 20""").fetchall()
        for r in rows:
            tag = "alta" if r[2] == "Alta" else "media" if r[2] == "Media" else ""
            self.tree_pend.insert("", "end", values=r, tags=(tag,))
        self.tree_pend.tag_configure("alta", foreground=DANGER)
        self.tree_pend.tag_configure("media", foreground=WARNING)

        # Top fallas
        for r in self.tree_fallas.get_children():
            self.tree_fallas.delete(r)
        total_int = conn.execute("SELECT COUNT(*) FROM intervenciones WHERE tipo_falla IS NOT NULL AND tipo_falla!=''").fetchone()[0]
        rows_f = conn.execute("""SELECT tipo_falla, COUNT(*) as cnt FROM intervenciones
                                 WHERE tipo_falla IS NOT NULL AND tipo_falla!=''
                                 GROUP BY tipo_falla ORDER BY cnt DESC LIMIT 10""").fetchall()
        for r in rows_f:
            pct = f"{r[1]/total_int*100:.1f}%" if total_int > 0 else "—"
            self.tree_fallas.insert("", "end", values=(r[0], r[1], pct))

        # Próximas visitas
        for r in self.tree_agenda.get_children():
            self.tree_agenda.delete(r)
        rows_a = conn.execute("""SELECT a.fecha, COALESCE(a.hora,'—'), cl.nombre,
                                        COALESCE(a.tipo,'—'), SUBSTR(COALESCE(a.descripcion,''),1,40)
                                 FROM agenda a JOIN clientes cl ON cl.id=a.cliente_id
                                 WHERE a.estado='Pendiente' AND a.fecha >= date('now')
                                 ORDER BY a.fecha, a.hora LIMIT 15""").fetchall()
        for r in rows_a:
            tag = "hoy" if r[0] == date.today().isoformat() else ""
            self.tree_agenda.insert("", "end", values=r, tags=(tag,))
        self.tree_agenda.tag_configure("hoy", foreground=ACCENT)
        conn.close()

# ─── GENERACIÓN DE PDF - VERSIÓN SIMPLIFICADA (3 COLUMNAS) ─────────────────
def generar_pdf_reporte(filepath, cl_row, equipos, intervenciones, desde, hasta):
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable, LongTable
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from datetime import date, datetime
    
    # ============ CONFIGURACIÓN HORIZONTAL ============
    ancho_pag, alto_pag = landscape(A4)
    
    doc = SimpleDocTemplate(
        filepath, 
        pagesize=(ancho_pag, alto_pag),
        rightMargin=1.5*cm, 
        leftMargin=1.5*cm,
        topMargin=1.5*cm, 
        bottomMargin=1.5*cm
    )
    
    ancho_util = ancho_pag - (1.5*cm * 2)  # ~26.7cm
    print(f"📄 Generando PDF Horizontal - Ancho útil: {ancho_util/cm:.1f}cm")
    
    styles = getSampleStyleSheet()
    story = []

    # ============ FUNCIÓN DE LIMPIEZA ============
    def clean_text(text):
        if text is None or text == "None":
            return "—"
        text = str(text)
        if not text.strip():
            return "—"
        # Escapar caracteres especiales
        text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        # Convertir saltos de línea
        text = text.replace('\n', '<br/>').replace('\r\n', '<br/>')
        return text

    # ============ ESTILOS ============
    # Estilo para celdas - OPTIMIZADO para texto largo
    cell_style = ParagraphStyle(
        "CellStyle", 
        parent=styles["Normal"],
        fontSize=8, 
        leading=11,  # Espacio entre líneas
        alignment=TA_LEFT,
        spaceAfter=2,
        spaceBefore=2,
        wordWrap='CJK',  # Forzar wrap
        splitLongWords=True
    )
    
    # Estilo para headers
    cell_header_style = ParagraphStyle(
        "CellHeader", 
        parent=styles["Normal"],
        fontSize=8, 
        leading=11,
        fontName="Helvetica-Bold",
        alignment=TA_LEFT,
        textColor=colors.white,
        spaceAfter=2,
        spaceBefore=2
    )

    # ============ ENCABEZADO ============
    story.append(Paragraph("🔥 FIRETRACE - REPORTE TÉCNICO", ParagraphStyle(
        "Titulo", parent=styles["Heading1"],
        fontSize=18, textColor=colors.HexColor("#e85d04"),
        fontName="Helvetica-Bold", alignment=TA_CENTER
    )))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#e85d04")))
    story.append(Spacer(1, 0.5*cm))

    # ============ DATOS DEL CLIENTE (simplificado) ============
    story.append(Paragraph("DATOS DEL CLIENTE", ParagraphStyle(
        "Section", parent=styles["Heading2"],
        fontSize=12, textColor=colors.HexColor("#e85d04"),
        fontName="Helvetica-Bold", spaceAfter=6
    )))
    
    # Una sola fila con información clave
    cliente_info = f"<b>Cliente:</b> {clean_text(cl_row[0] if cl_row else '—')} | " \
                   f"<b>Contacto:</b> {clean_text(cl_row[1] if cl_row and len(cl_row)>1 else '—')} | " \
                   f"<b>Tel:</b> {clean_text(cl_row[2] if cl_row and len(cl_row)>2 else '—')}"
    
    story.append(Paragraph(cliente_info, cell_style))
    story.append(Spacer(1, 0.3*cm))

    # ============ EQUIPOS (solo si hay pocos) ============
    if equipos and len(equipos) < 10:
        story.append(Paragraph("EQUIPOS PRINCIPALES", ParagraphStyle(
            "SectionSmall", parent=styles["Heading2"],
            fontSize=10, textColor=colors.HexColor("#e85d04"),
            fontName="Helvetica-Bold", spaceAfter=4
        )))
        
        for eq in equipos[:5]:
            eq_text = f"• {clean_text(eq[0] if len(eq)>0 else '')} - {clean_text(eq[4] if len(eq)>4 else '')} ({clean_text(eq[7] if len(eq)>7 else '')})"
            story.append(Paragraph(eq_text, cell_style))
        story.append(Spacer(1, 0.3*cm))

    # ============ INTERVENCIONES - SOLO 3 COLUMNAS ============
    story.append(Paragraph("REGISTRO DE INTERVENCIONES", ParagraphStyle(
        "Section", parent=styles["Heading2"],
        fontSize=12, textColor=colors.HexColor("#e85d04"),
        fontName="Helvetica-Bold", spaceAfter=6
    )))
    
    if not intervenciones:
        story.append(Paragraph("No hay intervenciones registradas.", cell_style))
    else:
        # SOLO 3 COLUMNAS: Actividad | Estado | Reporte
        inv_headers = [
            Paragraph("<b>ACTIVIDAD / DESCRIPCIÓN</b>", cell_header_style),
            Paragraph("<b>ESTADO</b>", cell_header_style),
            Paragraph("<b>Nº REPORTE</b>", cell_header_style)
        ]
        
        inv_data = [inv_headers]
        
        for inv in intervenciones:
            if len(inv) < 11:
                continue
            
            # Extraer datos relevantes
            fecha = clean_text(inv[0] if len(inv) > 0 else "")
            equipo = clean_text(inv[1] if len(inv) > 1 else "")
            tipo = clean_text(inv[2] if len(inv) > 2 else "")
            tipo_falla = clean_text(inv[3] if len(inv) > 3 else "")
            desc_falla = clean_text(inv[4] if len(inv) > 4 else "")
            accion = clean_text(inv[5] if len(inv) > 5 else "")
            estado = clean_text(inv[9] if len(inv) > 9 else "")
            reporte = clean_text(inv[8] if len(inv) > 8 else "")  # tiempo_minutos como reporte?
            
            # ===== COLUMNA 1: ACTIVIDAD COMPLETA =====
            # Aquí juntamos TODA la información descriptiva
            actividad = f"<b>{fecha}</b> - {equipo}"
            
            if tipo and tipo != "—":
                actividad += f"<br/><b>Tipo:</b> {tipo}"
            
            if tipo_falla and tipo_falla != "—":
                actividad += f"<br/><b>Falla:</b> {tipo_falla}"
            
            if desc_falla and desc_falla != "—":
                actividad += f"<br/><b>Desc:</b> {desc_falla}"
            
            if accion and accion != "—":
                actividad += f"<br/><b>Acción:</b> {accion}"
            
            col_actividad = Paragraph(actividad, cell_style)
            
            # ===== COLUMNA 2: ESTADO =====
            estado_text = f"<b>{estado}</b>"
            if len(inv) > 7 and inv[7]:  # técnico
                estado_text += f"<br/>{clean_text(inv[7])}"
            col_estado = Paragraph(estado_text, cell_style)
            
            # ===== COLUMNA 3: REPORTE =====
            # Buscar número de reporte en diferentes lugares
            num_reporte = "—"
            if len(inv) > 11 and inv[11]:  # observaciones puede contener reporte
                num_reporte = clean_text(inv[11])
            elif len(inv) > 6 and inv[6]:  # materiales
                num_reporte = clean_text(inv[6])
            
            col_reporte = Paragraph(num_reporte, cell_style)
            
            inv_data.append([col_actividad, col_estado, col_reporte])
        
        # ===== ANCHOS DE COLUMNA - TODO EL ESPACIO PARA ACTIVIDAD =====
        # Distribución: Actividad (80%), Estado (10%), Reporte (10%)
        ancho_actividad = ancho_util * 0.80  # ~21.3cm
        ancho_estado = ancho_util * 0.10     # ~2.7cm
        ancho_reporte = ancho_util * 0.10    # ~2.7cm
        
        anchos_columnas = [ancho_actividad, ancho_estado, ancho_reporte]
        
        t_intervenciones = LongTable(inv_data, colWidths=anchos_columnas, repeatRows=1)
        
        t_intervenciones.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e85d04")),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("ALIGN", (0,0), (-1,-1), "LEFT"),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("GRID", (0,0), (-1,-1), 0.3, colors.HexColor("#cccccc")),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.HexColor("#ffffff"), colors.HexColor("#fff8f6")]),
            ("PADDING", (0,0), (-1,-1), 5),
        ]))
        
        story.append(t_intervenciones)

    # ============ PIE DE PÁGINA ============
    story.append(Spacer(1, 1*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc")))
    story.append(Paragraph(
        f"Generado por FireTrace Pro — {datetime.now().strftime('%d/%m/%Y %H:%M')}",
        ParagraphStyle("Footer", fontSize=7, textColor=colors.grey, alignment=TA_CENTER)
    ))

    # ============ CONSTRUIR PDF ============
    try:
        doc.build(story)
        print(f"✅ PDF Horizontal generado: {filepath}")
        print(f"   Columnas: Actividad ({ancho_actividad/cm:.1f}cm), Estado ({ancho_estado/cm:.1f}cm), Reporte ({ancho_reporte/cm:.1f}cm)")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

# ─── VENTANA PRINCIPAL ────────────────────────────────────────────────────────
class FireTraceApp:
    def __init__(self):
        init_db()
        self.root = tk.Tk()
        self.root.title("FireTrace 8.0")
        self.root.geometry("1340x820")
        self.root.minsize(1100, 680)
        self.root.configure(bg=PANEL_BG)
        _setup_ttk_styles()
        self._nav_btns = []
        self._build()

    def _build(self):
        # ── Sidebar izquierdo ─────────────────────────────────────────────
        # Wrapper para dar efecto de borde derecho al sidebar
        sidebar_wrap = tk.Frame(self.root, bg=BORDER, width=231)
        sidebar_wrap.pack(side="left", fill="y")
        sidebar_wrap.pack_propagate(False)
        sidebar = tk.Frame(sidebar_wrap, bg=SIDEBAR_BG, width=230)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        # Línea divisoria derecha
        tk.Frame(sidebar_wrap, bg=BORDER, width=1).pack(side="right", fill="y")

        # Logo
        logo = tk.Frame(sidebar, bg=SIDEBAR_BG, pady=28)
        logo.pack(fill="x")
        tk.Label(logo, text="🔥", font=("Segoe UI Emoji", 38),
                 bg=SIDEBAR_BG, fg=C_CORRECTIVOS).pack()
        tk.Label(logo, text="FireTrace",
                 font=("Segoe UI", 17, "bold"),
                 fg=TEXT_PRIMARY, bg=SIDEBAR_BG).pack()
        tk.Label(logo, text="v8.0 · Trazabilidad Técnica",
                 font=("Segoe UI", 8),
                 fg=TEXT_MUTED, bg=SIDEBAR_BG).pack(pady=(2,0))

        tk.Frame(sidebar, bg=BORDER, height=1).pack(fill="x", padx=20, pady=(0,8))

        # Items de navegación — cada uno con su color de módulo
        nav_items = [
            ("📊", "Dashboard",       0, C_DASHBOARD),
            ("👥", "Clientes",        1, C_CLIENTES),
            ("🔧", "Servicio",         2, C_INTERV),
            ("⚠️",  "Correctivos",    3, C_CORRECTIVOS),
            ("📅", "Agenda",          4, C_AGENDA),
            ("📋", "Proyectos",       5, C_PROYECTOS),
            ("🗂",  "Historial",      6, C_HISTORIAL),
        ]

        for icon, name, idx, color in nav_items:
            self._make_nav_item(sidebar, icon, name, idx, color)

        # Status abajo
        tk.Frame(sidebar, bg=BORDER, height=1).pack(
            side="bottom", fill="x", padx=20, pady=(0,4))
        status = tk.Frame(sidebar, bg=SIDEBAR_BG)
        status.pack(side="bottom", fill="x", padx=16, pady=8)
        tk.Label(status, text="● Offline · SQLite local",
                 font=("Segoe UI", 8), fg=C_HISTORIAL,
                 bg=SIDEBAR_BG).pack(anchor="w")
        if not HAS_REPORTLAB:
            tk.Label(status, text="⚠ pip install reportlab",
                     font=FONT_SMALL, fg=WARNING, bg=SIDEBAR_BG,
                     wraplength=190, justify="left").pack(anchor="w", pady=(4,0))

        # ── Área de contenido ─────────────────────────────────────────────
        right = tk.Frame(self.root, bg=PANEL_BG)
        right.pack(side="right", fill="both", expand=True)

        # Header bar — muestra sección activa con su color
        self.header_bar = tk.Frame(right, bg=C_DASHBOARD, height=52)
        self.header_bar.pack(fill="x")
        self.header_bar.pack_propagate(False)
        self.header_icon = tk.Label(self.header_bar, text="📊",
                                     font=("Segoe UI Emoji", 18),
                                     bg=C_DASHBOARD, fg=TEXT_PRIMARY)
        self.header_icon.pack(side="left", padx=(18,8), pady=10)
        self.header_title = tk.Label(self.header_bar, text="Dashboard",
                                      font=("Segoe UI", 14, "bold"),
                                      bg=C_DASHBOARD, fg=TEXT_PRIMARY)
        self.header_title.pack(side="left", pady=10)

        # Notebook — sin pestañas visibles (sidebar maneja navegación)
        self.nb = ttk.Notebook(right)
        self.nb.pack(fill="both", expand=True)
        s = ttk.Style()
        try:
            s.layout("TNotebook", [("client", {"sticky": "nswe"})])
        except Exception:
            pass

        # Registrar tabs
        self.tabs = {}
        tab_config = [
            ("dashboard",      "Dashboard",       DashboardTab),
            ("clientes",       "Clientes",        ClientesTab),
            ("intervenciones", "Servicio",        IntervencionesTab),
            ("correctivos",    "Correctivos",     CorrectivosTab),
            ("agenda",         "Agenda",          AgendaTab),
            ("proyectos",      "Proyectos",       ProyectosTab),
            ("historial",      "Historial",       HistorialTab),
        ]
        for key, name, TabClass in tab_config:
            frame = TabClass(self.nb)
            self.nb.add(frame, text=name)
            self.tabs[key] = frame

        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_change)
        self._on_tab_change()

    def _make_nav_item(self, parent, icon, name, idx, color):
        """Crea un botón de navegación estilo Fedora launcher."""
        f = tk.Frame(parent, bg=SIDEBAR_BG, cursor="hand2")
        f.pack(fill="x", padx=12, pady=3)

        # Barra de color izquierda (visible solo cuando está activo)
        bar = tk.Frame(f, bg=SIDEBAR_BG, width=4)
        bar.pack(side="left", fill="y")

        # Icono
        ic = tk.Label(f, text=icon, font=("Segoe UI Emoji", 16),
                      bg=SIDEBAR_BG, fg=color, width=3, anchor="center")
        ic.pack(side="left", padx=(4,4), pady=10)

        # Nombre
        nm = tk.Label(f, text=name, font=("Segoe UI", 10),
                      bg=SIDEBAR_BG, fg=TEXT_SECONDARY, anchor="w")
        nm.pack(side="left", fill="x", expand=True)

        # Click handler
        def click(e, i=idx): self._nav_select(i)
        for w in (f, ic, nm): w.bind("<Button-1>", click)

        # Hover
        def enter(e, _f=f, _ic=ic, _nm=nm):
            _f.config(bg=SEL_BG); _ic.config(bg=SEL_BG); _nm.config(bg=SEL_BG)
        def leave(e, _f=f, _ic=ic, _nm=nm, _idx=idx):
            try: cur = self.nb.index(self.nb.select())
            except: cur = 0
            if cur != _idx:
                _f.config(bg=SIDEBAR_BG)
                _ic.config(bg=SIDEBAR_BG)
                _nm.config(bg=SIDEBAR_BG)
        for w in (f, ic, nm):
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)

        self._nav_btns.append((f, ic, nm, bar, color))

    def _nav_select(self, idx):
        self.nb.select(idx)

    def _on_tab_change(self, event=None):
        try: cur = self.nb.index(self.nb.select())
        except: cur = 0

        nav_meta = [
            ("📊", "Dashboard"),
            ("👥", "Clientes"),
            ("🔧", "Intervenciones"),
            ("⚠️",  "Correctivos"),
            ("📅", "Agenda"),
            ("📋", "Proyectos"),
            ("🗂",  "Historial"),
        ]

        for i, (f, ic, nm, bar, color) in enumerate(self._nav_btns):
            if i == cur:
                f.config(bg=SEL_BG);  ic.config(bg=SEL_BG, fg=color)
                nm.config(bg=SEL_BG, fg=TEXT_PRIMARY,
                          font=("Segoe UI", 10, "bold"))
                bar.config(bg=color)
            else:
                f.config(bg=SIDEBAR_BG); ic.config(bg=SIDEBAR_BG, fg=color)
                nm.config(bg=SIDEBAR_BG, fg=TEXT_SECONDARY,
                          font=("Segoe UI", 10))
                bar.config(bg=SIDEBAR_BG)

        # Actualizar header bar
        if cur < len(nav_meta):
            icon, name = nav_meta[cur]
            color = MODULE_COLORS[cur]
            self.header_bar.config(bg=color)
            self.header_icon.config(bg=color, text=icon)
            self.header_title.config(bg=color, text=name)

    def run(self):
        self.root.mainloop()


# ─── MÓDULO: PROYECTOS / COTIZACIONES / ACTIVIDADES ──────────────────────────
ESTADOS_ACTIVIDAD = ["", "Completado", "Pendiente", "En proceso", "Pausado", "Cancelado"]
COLOR_ESTADO = {
    "Completado": SUCCESS, "Pendiente": WARNING, "En proceso": ACCENT2,
    "Pausado": TEXT_SECONDARY, "Cancelado": DANGER, "": TEXT_SECONDARY,
}

def calcular_avance(estados):
    if not estados:
        return 0.0
    puntos = sum(1.0 if e in ("Completado","Cancelado") else 0.5 if e == "Pendiente" else 0.0 for e in estados)
    return puntos / len(estados) * 100
class ProyectosTab(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL_BG)
        self.proyecto_id = None
        self.cotizacion_id = None
        self.editing_entry = None
        self.editing_item = None
        self.editing_col = None
        self._estado_modal_abierto = False  # Guard: evita abrir modal de estado dos veces
        self._build()
        self.load()

    def _build(self):
        tb_f = tk.Frame(self, bg=C_PROYECTOS, pady=8)
        tb_f.pack(fill="x")
        label(tb_f, "  Proyectos y Cotizaciones", font=FONT_HEADER, fg=TEXT_PRIMARY, bg=C_PROYECTOS).pack(side="left")
        btn(tb_f, "+ Nuevo Proyecto", self.nuevo_proyecto, color=CARD_BG).pack(side="right", padx=8)

        paned = tk.PanedWindow(self, orient="horizontal", bg=BORDER, sashwidth=5, sashrelief="flat")
        paned.pack(fill="both", expand=True)

        # Panel izquierdo: lista de proyectos
        left = tk.Frame(paned, bg=PANEL_BG)
        paned.add(left, minsize=290)
        label(left, "Proyectos", font=FONT_HEADER, fg=TEXT_SECONDARY, bg=PANEL_BG).pack(anchor="w", padx=8, pady=(8,4))
        cols = ("id","cliente","nombre","estado","avance")
        heads = ("ID","Cliente","Proyecto","Estado","Avance")
        widths = (35,100,120,70,55)
        tf, self.tree_proy = make_tree(left, cols, heads, widths)
        tf.pack(fill="both", expand=True, padx=6, pady=4)
        self.tree_proy.bind("<<TreeviewSelect>>", self._on_proyecto)
        bf = tk.Frame(left, bg=PANEL_BG, pady=4)
        bf.pack(fill="x", padx=6)
        btn(bf, "✎ Editar", self.editar_proyecto, color=CARD_BG).pack(side="left", padx=2)
        btn(bf, "🗑", self.eliminar_proyecto, color=DANGER, width=2).pack(side="left", padx=2)
        btn(bf, "+ Cotización", self.nueva_cotizacion, color=ACCENT).pack(side="right", padx=2)

        # Panel derecho
        right = tk.Frame(paned, bg=PANEL_BG)
        paned.add(right, minsize=560)

        # Cabecera cotizaciones + barra de avance TOTAL del proyecto
        cot_top = tk.Frame(right, bg=PANEL_BG)
        cot_top.pack(fill="x", padx=8, pady=(8,0))
        label(cot_top, "Cotizaciones del proyecto", font=FONT_HEADER,
              fg=TEXT_SECONDARY, bg=PANEL_BG).pack(side="left")

        self.lbl_total = label(cot_top, "", font=("Segoe UI", 10, "bold"),
                               fg=C_PROYECTOS, bg=PANEL_BG)
        self.lbl_total.pack(side="right", padx=8)

        self.canvas_total = tk.Canvas(right, height=6, bg=BORDER, highlightthickness=0)
        self.canvas_total.pack(fill="x", padx=8, pady=(2,6))

        cols2 = ("id","numero","descripcion","total","completadas","avance")
        heads2 = ("ID","Nº Cot.","Descripción","Actividades","Completadas","% Avance")
        widths2 = (35,90,220,70,80,75)
        tf2, self.tree_cot = make_tree(right, cols2, heads2, widths2, accent=C_PROYECTOS)
        tf2.pack(fill="x", padx=6, pady=4)
        self.tree_cot.bind("<<TreeviewSelect>>", self._on_cotizacion)
        bf2 = tk.Frame(right, bg=PANEL_BG, pady=4)
        bf2.pack(fill="x", padx=6)
        btn(bf2, "✎ Editar Cot.", self.editar_cotizacion, color=CARD_BG).pack(side="left", padx=2)
        btn(bf2, "🗑 Cot.", self.eliminar_cotizacion, color=DANGER).pack(side="left", padx=2)
        btn(bf2, "📥 Importar Excel", self.importar_excel, color=CARD_BG).pack(side="right", padx=2)
        btn(bf2, "+ Actividad", self.nueva_actividad, color=C_PROYECTOS).pack(side="right", padx=2)

        separator(right).pack(fill="x", padx=6, pady=6)

        # Barra de avance
        self.prog_frame = tk.Frame(right, bg=PANEL_BG)
        self.prog_frame.pack(fill="x", padx=8, pady=(0,4))
        self.prog_label = label(self.prog_frame, "← Selecciona una cotización", fg=TEXT_SECONDARY, bg=PANEL_BG)
        self.prog_label.pack(side="left")
        self.canvas_prog = tk.Canvas(self.prog_frame, height=14, bg=PANEL_BG, highlightthickness=0)
        self.canvas_prog.pack(side="right", fill="x", expand=True, padx=(12,0))

        # Actividades con edición directa (un solo clic)
        label(right, "Actividades  —  Un clic para editar directamente en la tabla", 
              font=FONT_SMALL, fg=TEXT_SECONDARY, bg=PANEL_BG).pack(anchor="w", padx=8)
        
        # Actividades - SOLO 3 COLUMNAS (sin Notas)
        cols3 = ("id","descripcion","estado","reporte")
        heads3 = ("ID","Actividad","Estado","Nº Reporte")
        widths3 = (35,380,90,100)  # Más ancho para actividad
        tf3, self.tree_act = make_tree(right, cols3, heads3, widths3)
        tf3.pack(fill="both", expand=True, padx=6, pady=4)
        
        # Doble clic en columna Nº Reporte → editar en popup
        self.tree_act.bind("<Double-1>", self._on_double_click_act)
        # Clic simple en columna Estado → cambiar estado
        self.tree_act.bind("<Button-1>", self._on_single_click)

        # Control de selección múltiple
        self.multiselect_mode = tk.BooleanVar(value=False)
        self.lbl_seleccion = None

        bf3 = tk.Frame(right, bg=PANEL_BG, pady=4)
        bf3.pack(fill="x", padx=6)
        btn(bf3, "✎ Editar (ventana)", self.editar_actividad, color=CARD_BG).pack(side="left", padx=2)
        btn(bf3, "🗑", self.eliminar_actividad, color=DANGER, width=2).pack(side="left", padx=2)

        # Botones de selección múltiple
        btn(bf3, "☑ Multi-seleccionar", self._toggle_multiselect, color=CARD_BG).pack(side="left", padx=2)
        self.btn_cambiar_estado = btn(bf3, "Cambiar Estado", self._cambiar_estado_seleccionadas, color=ACCENT, state="disabled")
        self.btn_cambiar_estado.pack(side="left", padx=2)

        # Botón de refresh para actualizar la vista
        btn(bf3, "🔄 Actualizar", self._refresh_actividades, color=CARD_BG).pack(side="left", padx=2)

        # Etiqueta para mostrar selección
        self.lbl_seleccion = label(bf3, "", fg=TEXT_SECONDARY, bg=PANEL_BG)
        self.lbl_seleccion.pack(side="left", padx=8)

        btn(bf3, "📤 Exportar Excel", self.exportar_excel, color=C_HISTORIAL).pack(side="right", padx=2)

    # ─── Clic simple: cambiar estado ────────────────────────────────────
    def _on_single_click(self, event):
        """Clic simple en columna Estado abre modal con radio buttons."""
        # En modo multiselección, no procesar clics de estado
        if self.multiselect_mode.get():
            return

        region = self.tree_act.identify_region(event.x, event.y)
        if region != "cell":
            return  # No hacer nada si no es una celda

        column = self.tree_act.identify_column(event.x)
        item   = self.tree_act.identify_row(event.y)
        if not item:
            return

        # Solo procesar si es la columna Estado (#3)
        if column != "#3":
            return

        # Evitar doble apertura del modal (doble-clic genera dos single-clicks)
        if self._estado_modal_abierto:
            return

        # Usar after para permitir que el Treeview complete su selección primero
        self.after(10, lambda: self._procesar_click_estado(item))

    def _procesar_click_estado(self, item):
        """Procesa el clic en la columna de Estado para abrir el modal."""
        if not item:
            return

        # Verificar que el item todavía existe en el treeview
        try:
            if not self.tree_act.exists(item):
                return
        except:
            return

        # Obtener los valores del item
        values = self.tree_act.item(item, "values")
        if not values or len(values) < 3:
            return

        act_id = values[0]
        estado_actual = values[2] if len(values) > 2 else ""
        if estado_actual in ("—", "None", None):
            estado_actual = ""

        # Abrir el modal
        self._abrir_modal_estado(item, act_id, estado_actual)

    # ─── Modal de selección de estado con radio buttons ─────────────────
    def _abrir_modal_estado(self, item, act_id, estado_actual):
        """Abre un modal de opciones. Un clic en cualquier opcion aplica y cierra."""
        if self._estado_modal_abierto:
            return
        self._estado_modal_abierto = True
        self._finalizar_edicion()

        popup = tk.Toplevel(self)
        popup.title("Cambiar Estado")
        popup.configure(bg=CARD_BG)
        popup.resizable(False, False)
        popup.grab_set()

        def _cerrar():
            self._estado_modal_abierto = False
            popup.destroy()

        popup.protocol("WM_DELETE_WINDOW", _cerrar)

        tk.Frame(popup, bg=C_PROYECTOS, height=3).pack(fill="x")

        f = tk.Frame(popup, bg=CARD_BG, padx=20, pady=14)
        f.pack(fill="both", expand=True)

        tk.Label(f, text="Seleccionar Estado:",
                 font=("Segoe UI", 11, "bold"),
                 fg=TEXT_PRIMARY, bg=CARD_BG).pack(anchor="w", pady=(0, 4))
        tk.Label(f, text="Clic en una opcion para aplicar y cerrar",
                 font=("Segoe UI", 8), fg=TEXT_SECONDARY, bg=CARD_BG).pack(anchor="w", pady=(0, 10))

        def _aplicar(nuevo_estado):
            conn = get_conn()
            conn.execute("UPDATE actividades SET estado=? WHERE id=?", (nuevo_estado, act_id))
            conn.commit()
            conn.close()
            try:
                if self.tree_act.exists(item):
                    vals = list(self.tree_act.item(item, "values"))
                    vals[2] = nuevo_estado if nuevo_estado else "—"
                    self.tree_act.item(item, values=vals)
                    self._aplicar_color_fila(item, nuevo_estado)
            except Exception:
                pass
            self.after(50, self._actualizar_progreso_liviano)
            _cerrar()

        # Lista completa: vacío primero, luego el resto
        opciones = [("— Sin estado —", "")] + [(e, e) for e in ESTADOS_ACTIVIDAD[1:]]

        for label_txt, valor in opciones:
            color = COLOR_ESTADO.get(valor, TEXT_SECONDARY)
            es_actual = (valor == estado_actual)
            bg_normal = "#e8f5e9" if es_actual else CARD_BG

            fila = tk.Frame(f, bg=bg_normal, cursor="hand2")
            fila.pack(fill="x", pady=1)

            prefijo = "●  " if es_actual else "○  "
            peso = "bold" if es_actual else "normal"
            lbl = tk.Label(fila, text=f"{prefijo}{label_txt}",
                           font=("Segoe UI", 10, peso),
                           fg=color, bg=bg_normal,
                           anchor="w", padx=14, pady=7, cursor="hand2")
            lbl.pack(fill="x")

            # Closure correcto para capturar valor
            def _make_cmd(v):
                return lambda e=None: _aplicar(v)

            lbl.bind("<Button-1>", _make_cmd(valor))
            fila.bind("<Button-1>", _make_cmd(valor))

            def _hover_in(e, w=lbl):
                w.config(bg="#e0f2f1")
                w.master.config(bg="#e0f2f1")

            def _hover_out(e, w=lbl, v=valor):
                bg = "#e8f5e9" if v == estado_actual else CARD_BG
                w.config(bg=bg)
                w.master.config(bg=bg)

            lbl.bind("<Enter>", _hover_in)
            lbl.bind("<Leave>", _hover_out)

        tk.Frame(f, bg=BORDER, height=1).pack(fill="x", pady=(10, 0))
        btn(f, "Cancelar", _cerrar, color=CARD_BG).pack(anchor="e", pady=(8, 0))

        popup.update_idletasks()
        rx = self.winfo_rootx() + self.winfo_width() // 2 - popup.winfo_width() // 2
        ry = self.winfo_rooty() + self.winfo_height() // 2 - popup.winfo_height() // 2
        popup.geometry(f"+{rx}+{ry}")
        popup.bind("<Escape>", lambda e: _cerrar())

    # ─── Doble clic: editar Nº Reporte con popup ─────────────────────
    def _on_double_click_act(self, event):
        """Doble clic en columna Nº Reporte abre popup de edición.
        La columna Estado se maneja con clic simple — ignorar doble clic en ella."""
        region = self.tree_act.identify_region(event.x, event.y)
        if region != "cell":
            return
        column = self.tree_act.identify_column(event.x)

        # Ignorar columna Estado (#3) — ya se maneja con clic simple
        if column == "#3":
            return
        item   = self.tree_act.identify_row(event.y)
        if not item:
            return

        # columna #4 = Nº Reporte
        if column == "#4":
            values  = self.tree_act.item(item, "values")
            act_id  = values[0]
            current = values[3] if len(values) > 3 else ""
            if current in ("—", "None"):
                current = ""
            self._popup_reporte(item, act_id, current)
        # columna #2 = Actividad (descripción)
        elif column == "#2":
            values  = self.tree_act.item(item, "values")
            act_id  = values[0]
            current = values[1] if len(values) > 1 else ""
            self._iniciar_edicion(item, 1)

    def _popup_reporte(self, item, act_id, valor_actual):
        """Popup pequeño para editar el número de reporte."""
        # Crear ventana toplevel pequeña
        popup = tk.Toplevel(self)
        popup.title("Nº Reporte")
        popup.configure(bg=CARD_BG)
        popup.resizable(False, False)
        popup.grab_set()

        # Barra de color superior
        tk.Frame(popup, bg=C_PROYECTOS, height=3).pack(fill="x")

        # Contenido
        f = tk.Frame(popup, bg=CARD_BG, padx=16, pady=12)
        f.pack(fill="both", expand=True)

        tk.Label(f, text="Número de Reporte:", font=FONT_BODY,
                 fg=TEXT_SECONDARY, bg=CARD_BG).pack(anchor="w")

        var = tk.StringVar(value=valor_actual)
        e = entry(f, textvariable=var, width=28)
        e.pack(fill="x", pady=(4, 10))
        e.select_range(0, tk.END)
        e.focus_set()

        def guardar():
            nuevo = var.get().strip()
            conn = get_conn()
            conn.execute("UPDATE actividades SET numero_reporte=? WHERE id=?",
                         (nuevo, act_id))
            conn.commit()
            conn.close()
            # Actualizar treeview
            vals = list(self.tree_act.item(item, "values"))
            vals[3] = nuevo if nuevo else "—"
            self.tree_act.item(item, values=vals)
            popup.destroy()

        def cancelar():
            popup.destroy()

        bf = tk.Frame(f, bg=CARD_BG)
        bf.pack(fill="x")
        btn(bf, "💾 Guardar", guardar, color=C_PROYECTOS).pack(side="right", padx=(4,0))
        btn(bf, "Cancelar",  cancelar, color=CARD_BG).pack(side="right")

        e.bind("<Return>", lambda ev: guardar())
        e.bind("<Escape>", lambda ev: cancelar())

        # Centrar popup en la ventana principal
        popup.update_idletasks()
        rx = self.winfo_rootx() + self.winfo_width()//2  - popup.winfo_width()//2
        ry = self.winfo_rooty() + self.winfo_height()//2 - popup.winfo_height()//2
        popup.geometry(f"+{rx}+{ry}")

    def _iniciar_edicion(self, item, col_idx):
        """Inicia la edición de una celda específica"""
        # Estado (col_idx==2) se maneja exclusivamente por modal — nunca edición inline
        if col_idx == 2:
            return

        self.editing_item = item
        self.editing_col = col_idx

        # Obtener valor actual
        values = self.tree_act.item(item, "values")
        current_value = values[col_idx] if col_idx < len(values) else ""
        if current_value in ("—", "None", None):
            current_value = ""

        # Obtener ID de la actividad
        act_id = values[0]

        # Obtener coordenadas de la celda
        col_name = f"#{col_idx + 1}"
        try:
            bbox = self.tree_act.bbox(item, col_name)
            if not bbox:
                # bbox vacío = fila fuera de la vista, hacer scroll y reintentar
                self.tree_act.see(item)
                self.tree_act.update_idletasks()
                bbox = self.tree_act.bbox(item, col_name)
            if not bbox:
                return
            x, y, width, height = bbox
        except Exception:
            return

        # Entry normal para descripcion (1), reporte (3), notas (4)
        self.editing_entry = tk.Entry(
            self.tree_act,
            font=FONT_BODY,
            bg="#fffde7",          # amarillo muy suave — indica que está activo
            fg=TEXT_PRIMARY,
            relief="solid",
            borderwidth=1,
            highlightthickness=1,
            highlightcolor=C_PROYECTOS,
            highlightbackground=C_PROYECTOS,
            insertbackground=C_PROYECTOS
        )
        self.editing_entry.insert(0, current_value)
        self.editing_entry.select_range(0, tk.END)
        self.editing_entry.bind("<Return>",
                               lambda e: self._guardar_edicion(act_id, col_idx))
        self.editing_entry.bind("<Tab>",
                               lambda e: self._guardar_edicion(act_id, col_idx))
        self.editing_entry.bind("<Escape>",
                               lambda e: self._finalizar_edicion())
        # FocusOut con delay para no destruir antes de guardar con Return
        self.editing_entry.bind("<FocusOut>",
            lambda e: self.after(100,
                lambda: self._guardar_edicion(act_id, col_idx)
                if self.editing_entry else None))

        # Asegurar que el Entry tenga ancho mínimo visible
        min_width = max(width, 120)
        self.editing_entry.place(x=x, y=y, width=min_width, height=height)
        self.editing_entry.focus_set()

    def _guardar_edicion(self, act_id, col_idx, event=None):
        """Guarda el valor editado en la base de datos"""
        if not self.editing_entry or not self.editing_item:
            return

        # Estado (col_idx==2) se maneja exclusivamente por modal — no procesar aquí
        if col_idx == 2:
            self._finalizar_edicion()
            return
            
        # Obtener nuevo valor
        new_value = self.editing_entry.get().strip()
        
        # Mapear columna a campo de base de datos
        campos = ["", "descripcion", "estado", "numero_reporte", "notas"]
        campo = campos[col_idx]
        
        if not campo:
            return
        
        # Actualizar en base de datos
        conn = get_conn()
        conn.execute(f"UPDATE actividades SET {campo}=? WHERE id=?", (new_value, act_id))
        conn.commit()
        conn.close()
        
        # Actualizar en el treeview
        values = list(self.tree_act.item(self.editing_item, "values"))
        if col_idx < len(values):
            display_value = new_value if new_value else "—"
            values[col_idx] = display_value
            self.tree_act.item(self.editing_item, values=values)
            
            # Actualizar color de toda la fila según el estado
            if col_idx == 2:
                self._aplicar_color_fila(self.editing_item, new_value)
                # En lugar de recargar todo, solo actualizamos las barras de progreso
                self.after(100, self._actualizar_progreso_liviano)

        self._finalizar_edicion()

    def _actualizar_progreso_liviano(self):
        """Actualiza solo las barras de progreso sin recargar las tablas."""
        if not self.cotizacion_id:
            return

        # Actualizar progreso de cotizaciones
        conn = get_conn()

        # Obtener estados de las actividades de esta cotización
        acts = conn.execute("SELECT estado FROM actividades WHERE cotizacion_id=?",
                           (self.cotizacion_id,)).fetchall()
        estados = [a[0] for a in acts]
        total = len(estados)
        completadas = sum(1 for e in estados if e == "Completado")
        avance = calcular_avance(estados)

        self.prog_label.config(text=f"Avance: {avance:.1f}%  —  {completadas}/{total} completadas")
        self._dibujar_barra(avance)

        # Actualizar progreso total del proyecto
        if self.proyecto_id:
            todos_estados = []
            cots = conn.execute("SELECT id FROM cotizaciones WHERE proyecto_id=?",
                              (self.proyecto_id,)).fetchall()
            for c in cots:
                acts = conn.execute("SELECT estado FROM actividades WHERE cotizacion_id=?",
                                   (c[0],)).fetchall()
                todos_estados.extend([a[0] for a in acts])

            total_comp = sum(1 for e in todos_estados if e == "Completado")
            total_acts = len(todos_estados)
            avance_total = calcular_avance(todos_estados)

            color_total = SUCCESS if avance_total >= 80 else C_PROYECTOS if avance_total >= 40 else WARNING
            self.lbl_total.config(
                text=f"Total: {avance_total:.1f}%  ({total_comp}/{total_acts} completadas)",
                fg=color_total)
            self.canvas_total.update_idletasks()
            w = self.canvas_total.winfo_width() or 400
            self.canvas_total.delete("all")
            self.canvas_total.create_rectangle(0, 0, w, 6, fill=PANEL_BG, outline="")
            fw = int(w * avance_total / 100)
            if fw > 0:
                self.canvas_total.create_rectangle(0, 0, fw, 6, fill=color_total, outline="")

        conn.close()

    def _aplicar_color_fila(self, item, estado):
        """Aplica el color correspondiente a toda la fila según el estado"""
        color = COLOR_ESTADO.get(estado, TEXT_SECONDARY)
        
        # Obtener tags actuales
        current_tags = list(self.tree_act.item(item, "tags"))
        
        # Filtrar tags de color anteriores
        color_tags = [t for t in current_tags if t.startswith("color_")]
        for ct in color_tags:
            if ct in current_tags:
                current_tags.remove(ct)
        
        # Agregar nuevo tag de color
        color_tag = f"color_{estado}" if estado else "color_sin"
        if color_tag not in current_tags:
            current_tags.append(color_tag)
        
        # Configurar el tag con el color
        self.tree_act.tag_configure(color_tag, foreground=color)
        
        # Aplicar tags actualizados
        self.tree_act.item(item, tags=current_tags)

    def _finalizar_edicion(self, event=None):
        """Finaliza la edición destruyendo el widget temporal"""
        if self.editing_entry:
            try:
                self.editing_entry.destroy()
            except:
                pass
            self.editing_entry = None
        self.editing_item = None
        self.editing_col = None

    # ─── Selección múltiple ───────────────────────────────────────────────────
    def _toggle_multiselect(self):
        """Alterna el modo de selección múltiple"""
        if self.multiselect_mode.get():
            # Desactivar modo multi-seleccionar
            self.multiselect_mode.set(False)
            self.tree_act.configure(selectmode="browse")
            self.lbl_seleccion.config(text="")
            self.btn_cambiar_estado.config(state="disabled")
            # Desvincular el evento de selección
            try:
                self.tree_act.unbind("<<TreeviewSelect>>")
            except:
                pass
        else:
            # Activar modo multi-seleccionar
            self.multiselect_mode.set(True)
            self.tree_act.configure(selectmode="extended")
            self.lbl_seleccion.config(text="(Modo multi-selección activo)")
            self.btn_cambiar_estado.config(state="normal")
            # Vincular el evento de selección para actualizar contador
            self.tree_act.bind("<<TreeviewSelect>>", self._actualizar_contador_seleccion)

        # Actualizar contador de selección
        self._actualizar_contador_seleccion()

    def _actualizar_contador_seleccion(self, event=None):
        """Actualiza el contador de elementos seleccionados"""
        if not self.multiselect_mode.get():
            return

        seleccionados = self.tree_act.selection()
        count = len(seleccionados)
        if count > 0:
            self.lbl_seleccion.config(text=f"{count} seleccionados")
        else:
            self.lbl_seleccion.config(text="(Modo multi-selección activo)")

    def _cambiar_estado_seleccionadas(self):
        """Cambia el estado de todas las actividades seleccionadas usando modal con radio buttons"""
        seleccionados = self.tree_act.selection()
        if not seleccionados:
            messagebox.showwarning("Selección", "No hay actividades seleccionadas.")
            return

        # Evitar doble apertura de modal
        if self._estado_modal_abierto:
            return
        self._estado_modal_abierto = True

        # Cerrar cualquier edición activa
        self._finalizar_edicion()

        # Crear popup para seleccionar el nuevo estado
        popup = tk.Toplevel(self)
        popup.title("Cambiar Estado")
        popup.configure(bg=CARD_BG)
        popup.resizable(False, False)
        popup.grab_set()

        def _on_popup_close():
            self._estado_modal_abierto = False
            popup.destroy()

        popup.protocol("WM_DELETE_WINDOW", _on_popup_close)

        tk.Frame(popup, bg=C_PROYECTOS, height=3).pack(fill="x")

        f = tk.Frame(popup, bg=CARD_BG, padx=20, pady=14)
        f.pack(fill="both", expand=True)

        tk.Label(f, text=f"Cambiar estado — {len(seleccionados)} actividades:",
                font=("Segoe UI", 11, "bold"), fg=TEXT_PRIMARY, bg=CARD_BG).pack(anchor="w", pady=(0, 4))
        tk.Label(f, text="Clic en una opcion para aplicar a todas y cerrar",
                font=("Segoe UI", 8), fg=TEXT_SECONDARY, bg=CARD_BG).pack(anchor="w", pady=(0, 10))

        def _aplicar_masivo(nuevo_estado):
            conn = get_conn()
            cambios = 0
            for item in seleccionados:
                try:
                    if not self.tree_act.exists(item):
                        continue
                    act_id = self.tree_act.item(item, "values")[0]
                    conn.execute("UPDATE actividades SET estado=? WHERE id=?", (nuevo_estado, act_id))
                    vals = list(self.tree_act.item(item, "values"))
                    vals[2] = nuevo_estado if nuevo_estado else "—"
                    self.tree_act.item(item, values=vals)
                    self._aplicar_color_fila(item, nuevo_estado)
                    cambios += 1
                except Exception:
                    pass
            conn.commit()
            conn.close()
            self.tree_act.update_idletasks()
            self._actualizar_progreso_liviano()
            self._estado_modal_abierto = False
            popup.destroy()
            messagebox.showinfo("Éxito", f"Estado actualizado en {cambios} actividades.")

        opciones = [("— Sin estado —", "")] + [(e, e) for e in ESTADOS_ACTIVIDAD[1:]]

        for label_txt, valor in opciones:
            color = COLOR_ESTADO.get(valor, TEXT_SECONDARY)
            fila = tk.Frame(f, bg=CARD_BG, cursor="hand2")
            fila.pack(fill="x", pady=1)
            lbl = tk.Label(fila, text=f"○  {label_txt}",
                           font=("Segoe UI", 10), fg=color, bg=CARD_BG,
                           anchor="w", padx=14, pady=7, cursor="hand2")
            lbl.pack(fill="x")

            def _make_cmd(v):
                return lambda e=None: _aplicar_masivo(v)

            lbl.bind("<Button-1>", _make_cmd(valor))
            fila.bind("<Button-1>", _make_cmd(valor))

            def _hover_in(e, w=lbl):
                w.config(bg="#e0f2f1")
                w.master.config(bg="#e0f2f1")

            def _hover_out(e, w=lbl):
                w.config(bg=CARD_BG)
                w.master.config(bg=CARD_BG)

            lbl.bind("<Enter>", _hover_in)
            lbl.bind("<Leave>", _hover_out)

        tk.Frame(f, bg=BORDER, height=1).pack(fill="x", pady=(10, 0))
        btn(f, "Cancelar", _on_popup_close, color=CARD_BG).pack(anchor="e", pady=(8, 0))

        popup.update_idletasks()
        rx = self.winfo_rootx() + self.winfo_width() // 2 - popup.winfo_width() // 2
        ry = self.winfo_rooty() + self.winfo_height() // 2 - popup.winfo_height() // 2
        popup.geometry(f"+{rx}+{ry}")
        popup.bind("<Escape>", lambda e: _on_popup_close())

    def _after_act(self):
        """Recarga los datos después de una edición"""
        self._load_actividades()
        self._load_cotizaciones()
        self.load()

    # ─── Carga de datos ──────────────────────────────────────────────────────
    def load(self):
        for r in self.tree_proy.get_children():
            self.tree_proy.delete(r)
        conn = get_conn()
        proyectos = conn.execute("""
            SELECT p.id, cl.nombre, p.nombre, p.estado
            FROM proyectos p JOIN clientes cl ON cl.id=p.cliente_id
            ORDER BY p.estado, cl.nombre, p.nombre""").fetchall()
        for i, p in enumerate(proyectos):
            acts = conn.execute("""SELECT a.estado FROM actividades a
                                   JOIN cotizaciones c ON c.id=a.cotizacion_id
                                   WHERE c.proyecto_id=?""", (p[0],)).fetchall()
            avance = calcular_avance([a[0] for a in acts])
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            self.tree_proy.insert("", "end", values=(p[0],p[1],p[2],p[3],f"{avance:.0f}%"), tags=(tag,))
        conn.close()

    def _load_cotizaciones(self):
        for r in self.tree_cot.get_children():
            self.tree_cot.delete(r)
        self._load_actividades()
        self.lbl_total.config(text="")
        self.canvas_total.delete("all")
        if not self.proyecto_id:
            return
        conn = get_conn()
        cots = conn.execute(
            "SELECT id,numero,COALESCE(descripcion,'') FROM cotizaciones WHERE proyecto_id=? ORDER BY numero",
            (self.proyecto_id,)).fetchall()
        todos_estados = []
        for i, c in enumerate(cots):
            acts = conn.execute(
                "SELECT estado FROM actividades WHERE cotizacion_id=?", (c[0],)).fetchall()
            estados = [a[0] for a in acts]
            todos_estados.extend(estados)
            total = len(estados)
            completadas = sum(1 for e in estados if e == "Completado")
            avance = calcular_avance(estados)
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            self.tree_cot.insert("", "end",
                values=(c[0], c[1], c[2], total, completadas, f"{avance:.0f}%"),
                tags=(tag,))
        conn.close()

        avance_total = calcular_avance(todos_estados)
        total_acts = len(todos_estados)
        total_comp = sum(1 for e in todos_estados if e == "Completado")
        color_total = SUCCESS if avance_total >= 80 else C_PROYECTOS if avance_total >= 40 else WARNING
        self.lbl_total.config(
            text=f"Total: {avance_total:.1f}%  ({total_comp}/{total_acts} completadas)",
            fg=color_total)
        self.canvas_total.update_idletasks()
        w = self.canvas_total.winfo_width() or 400
        self.canvas_total.delete("all")
        self.canvas_total.create_rectangle(0, 0, w, 6, fill=PANEL_BG, outline="")
        fw = int(w * avance_total / 100)
        if fw > 0:
            self.canvas_total.create_rectangle(0, 0, fw, 6, fill=color_total, outline="")

    def _load_actividades(self):
        for r in self.tree_act.get_children():
            self.tree_act.delete(r)
        self._dibujar_barra(0)
        self.prog_label.config(text="← Selecciona una cotización")
        if not self.cotizacion_id:
            return
        conn = get_conn()
        # SOLO 4 campos (sin notas)
        acts = conn.execute("""SELECT id, descripcion, COALESCE(estado,''),
                                      COALESCE(numero_reporte,'—')
                               FROM actividades WHERE cotizacion_id=? ORDER BY orden,id""",
                            (self.cotizacion_id,)).fetchall()
        conn.close()
        estados = []
        for i, a in enumerate(acts):
            estado = a[2]
            estados.append(estado)
            tag_z = "evenrow" if i % 2 == 0 else "oddrow"
            item_id = self.tree_act.insert("", "end", values=a, tags=(tag_z,))
            self._aplicar_color_fila(item_id, estado)
        total = len(estados)
        completadas = sum(1 for e in estados if e == "Completado")
        avance = calcular_avance(estados)
        self.prog_label.config(text=f"Avance: {avance:.1f}%  —  {completadas}/{total} completadas")
        self._dibujar_barra(avance)

    def _refresh_actividades(self):
        """Actualiza la vista de actividades sin perder la selección actual"""
        # Guardar selección actual
        seleccion_actual = self.tree_act.selection()
        ids_seleccionados = []
        for item in seleccion_actual:
            try:
                act_id = self.tree_act.item(item, "values")[0]
                ids_seleccionados.append(act_id)
            except:
                pass

        # Recargar actividades desde la base de datos
        self._load_actividades()

        # Restaurar selección
        if ids_seleccionados:
            for item in self.tree_act.get_children():
                try:
                    act_id = self.tree_act.item(item, "values")[0]
                    if act_id in ids_seleccionados:
                        self.tree_act.selection_add(item)
                except:
                    pass

        # Forzar actualización visual
        self.tree_act.update_idletasks()

    def _dibujar_barra(self, pct):
        self.canvas_prog.update_idletasks()
        w = self.canvas_prog.winfo_width() or 300
        self.canvas_prog.delete("all")
        self.canvas_prog.create_rectangle(0,0,w,14, fill=BORDER, outline="")
        fill_w = int(w * pct / 100)
        color = SUCCESS if pct >= 80 else ACCENT2 if pct >= 40 else DANGER
        if fill_w > 0:
            self.canvas_prog.create_rectangle(0,0,fill_w,14, fill=color, outline="")

    def _on_proyecto(self, event=None):
        sel = self.tree_proy.selection()
        if not sel:
            return
        self.proyecto_id = self.tree_proy.item(sel[0])["values"][0]
        self.cotizacion_id = None
        self._load_cotizaciones()

    def _on_cotizacion(self, event=None):
        sel = self.tree_cot.selection()
        if not sel:
            return
        self.cotizacion_id = self.tree_cot.item(sel[0])["values"][0]
        self._load_actividades()

    # ─── CRUD Proyectos ──────────────────────────────────────────────────────
    def _get_proy_id(self):
        sel = self.tree_proy.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona un proyecto.")
            return None
        return self.tree_proy.item(sel[0])["values"][0]

    def nuevo_proyecto(self):
        ProyectoForm(self, None, self.load)

    def editar_proyecto(self):
        pid = self._get_proy_id()
        if pid:
            ProyectoForm(self, pid, self.load)

    def eliminar_proyecto(self):
        pid = self._get_proy_id()
        if not pid:
            return
        if messagebox.askyesno("Confirmar", "¿Eliminar proyecto y todas sus cotizaciones y actividades?"):
            conn = get_conn()
            for c in conn.execute("SELECT id FROM cotizaciones WHERE proyecto_id=?", (pid,)).fetchall():
                conn.execute("DELETE FROM actividades WHERE cotizacion_id=?", (c[0],))
            conn.execute("DELETE FROM cotizaciones WHERE proyecto_id=?", (pid,))
            conn.execute("DELETE FROM proyectos WHERE id=?", (pid,))
            conn.commit()
            conn.close()
            self.proyecto_id = None
            self.cotizacion_id = None
            self.load()
            self._load_cotizaciones()

    # ─── CRUD Cotizaciones ───────────────────────────────────────────────────
    def _get_cot_id(self):
        sel = self.tree_cot.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona una cotización.")
            return None
        return self.tree_cot.item(sel[0])["values"][0]

    def nueva_cotizacion(self):
        if not self.proyecto_id:
            messagebox.showwarning("Aviso", "Primero selecciona un proyecto.")
            return
        CotizacionForm(self, None, self.proyecto_id, self._load_cotizaciones)

    def editar_cotizacion(self):
        cid = self._get_cot_id()
        if cid:
            CotizacionForm(self, cid, self.proyecto_id, self._load_cotizaciones)

    def eliminar_cotizacion(self):
        cid = self._get_cot_id()
        if not cid:
            return
        if messagebox.askyesno("Confirmar", "¿Eliminar cotización y todas sus actividades?"):
            conn = get_conn()
            conn.execute("DELETE FROM actividades WHERE cotizacion_id=?", (cid,))
            conn.execute("DELETE FROM cotizaciones WHERE id=?", (cid,))
            conn.commit()
            conn.close()
            self.cotizacion_id = None
            self._load_cotizaciones()
            self.load()

    # ─── CRUD Actividades ────────────────────────────────────────────────────
    def _get_act_id(self):
        sel = self.tree_act.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona una actividad.")
            return None
        return self.tree_act.item(sel[0])["values"][0]

    def nueva_actividad(self):
        if not self.cotizacion_id:
            messagebox.showwarning("Aviso", "Primero selecciona una cotización.")
            return
        ActividadForm(self, None, self.cotizacion_id, self._after_act)

    def editar_actividad(self):
        aid = self._get_act_id()
        if aid:
            ActividadForm(self, aid, self.cotizacion_id, self._after_act)

    def eliminar_actividad(self):
        aid = self._get_act_id()
        if not aid:
            return
        if messagebox.askyesno("Confirmar", "¿Eliminar esta actividad?"):
            conn = get_conn()
            conn.execute("DELETE FROM actividades WHERE id=?", (aid,))
            conn.commit()
            conn.close()
            self._after_act()

    # ─── Importar Excel ──────────────────────────────────────────────────────
    def importar_excel(self):
        if not self.cotizacion_id:
            messagebox.showwarning("Aviso", "Primero selecciona una cotización.")
            return
        try:
            import openpyxl
        except ImportError:
            messagebox.showerror("Error", "Instala openpyxl:\npip install openpyxl")
            return
        from tkinter import filedialog
        filepath = filedialog.askopenfilename(
            filetypes=[("Excel", "*.xlsx *.xls")], title="Selecciona el archivo Excel")
        if not filepath:
            return
        ImportarExcelForm(self, filepath, self.cotizacion_id, self._after_act)

    # ─── Exportar Excel ──────────────────────────────────────────────────────
    def exportar_excel(self):
        """Exporta las actividades de la cotización seleccionada a Excel."""
        if not self.cotizacion_id:
            messagebox.showwarning("Aviso", "Primero selecciona una cotización.")
            return
        try:
            import openpyxl
            from openpyxl.styles import (Font, PatternFill, Alignment,
                                         Border, Side)
        except ImportError:
            messagebox.showerror("Error", "Instala openpyxl: pip install openpyxl")
            return

        # Obtener datos de la cotización y sus actividades
        conn = get_conn()
        cot = conn.execute(
            "SELECT numero, COALESCE(descripcion,'') FROM cotizaciones WHERE id=?",
            (self.cotizacion_id,)).fetchone()
        acts = conn.execute("""
            SELECT descripcion,
                   COALESCE(estado, ''),
                   COALESCE(numero_reporte, ''),
                   COALESCE(notas, '')
            FROM actividades
            WHERE cotizacion_id=?
            ORDER BY orden, id""", (self.cotizacion_id,)).fetchall()
        conn.close()

        if not acts:
            messagebox.showwarning("Aviso", "No hay actividades para exportar.")
            return

        # Pedir ruta de guardado
        from tkinter import filedialog
        nombre_default = f"Actividades_Cot_{cot[0]}_{date.today().isoformat()}.xlsx"
        filepath = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
            initialfile=nombre_default,
            title="Guardar Excel")
        if not filepath:
            return

        # Crear libro Excel
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"Cot {cot[0]}"

        # Colores
        color_header  = "295FA6"   # azul FireTrace
        color_comp    = "C8E6C9"   # verde claro
        color_pend    = "FFF9C4"   # amarillo claro
        color_paus    = "FFE0B2"   # naranja claro
        color_alt     = "F5F5F5"   # gris muy suave (fila impar)

        thin = Side(style="thin", color="CCCCCC")
        borde = Border(left=thin, right=thin, top=thin, bottom=thin)

        # ── Fila 1: título de la cotización ─────────────────────────────
        ws.merge_cells("A1:D1")
        ws["A1"] = f"Cotización {cot[0]}  —  {cot[1]}"
        ws["A1"].font      = Font(bold=True, size=13, color="FFFFFF")
        ws["A1"].fill      = PatternFill("solid", fgColor=color_header)
        ws["A1"].alignment = Alignment(horizontal="left", vertical="center",
                                       indent=1)
        ws.row_dimensions[1].height = 28

        # ── Fila 2: encabezados de columna ──────────────────────────────
        headers = ["Actividad", "Estado", "Nº Reporte", "Notas"]
        col_widths = [60, 16, 18, 40]
        for col_idx, (h, w) in enumerate(zip(headers, col_widths), start=1):
            cell = ws.cell(row=2, column=col_idx, value=h)
            cell.font      = Font(bold=True, size=10, color="FFFFFF")
            cell.fill      = PatternFill("solid", fgColor=color_header)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border    = borde
            ws.column_dimensions[
                openpyxl.utils.get_column_letter(col_idx)
            ].width = w
        ws.row_dimensions[2].height = 20

        # ── Filas de actividades ─────────────────────────────────────────
        estado_colores = {
            "Completado": color_comp,
            "Pendiente":  color_pend,
            "Pausado":    color_paus,
        }
        for row_idx, act in enumerate(acts, start=3):
            desc, estado, reporte, notas = act
            fila_color = estado_colores.get(estado, "FFFFFF" if row_idx % 2 == 0 else color_alt)

            valores = [desc, estado, reporte, notas]
            aligns  = ["left", "center", "center", "left"]

            for col_idx, (val, aln) in enumerate(zip(valores, aligns), start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=val or "")
                cell.fill      = PatternFill("solid", fgColor=fila_color)
                cell.alignment = Alignment(horizontal=aln, vertical="top",
                                           wrap_text=True)
                cell.border    = borde
                cell.font      = Font(size=9)

            ws.row_dimensions[row_idx].height = 18

        # ── Fila de resumen al final ─────────────────────────────────────
        total      = len(acts)
        completadas = sum(1 for a in acts if a[1] == "Completado")
        avance     = round(completadas / total * 100, 1) if total else 0

        resumen_row = len(acts) + 3
        ws.merge_cells(f"A{resumen_row}:D{resumen_row}")
        ws[f"A{resumen_row}"] = (f"Total: {total} actividades  |  "
                                  f"Completadas: {completadas}  |  "
                                  f"Avance: {avance}%")
        ws[f"A{resumen_row}"].font      = Font(bold=True, size=9, color="FFFFFF")
        ws[f"A{resumen_row}"].fill      = PatternFill("solid", fgColor=color_header)
        ws[f"A{resumen_row}"].alignment = Alignment(horizontal="left",
                                                     vertical="center", indent=1)
        ws.row_dimensions[resumen_row].height = 18

        # ── Congelar encabezados ─────────────────────────────────────────
        ws.freeze_panes = "A3"

        # Guardar
        try:
            wb.save(filepath)
            messagebox.showinfo("Exportado", f"Excel guardado en:\n{filepath}")
            try:
                os.startfile(filepath)
            except Exception:
                pass
        except Exception as e:
            messagebox.showerror("Error al guardar", str(e))

class ProyectoForm(Modal):
    """
    Formulario de proyecto con cotizaciones inline.
    Al crear: se agregan 1 o más cotizaciones antes de guardar.
    Al editar: se ven las cotizaciones existentes y se pueden agregar más.
    """
    def __init__(self, parent, proyecto_id, callback):
        # Tamaño más compacto: 560x500 (nuevo) o 560x530 (editar)
        h = 500 if not proyecto_id else 530
        super().__init__(parent, "Editar Proyecto" if proyecto_id else "Nuevo Proyecto", 560, h)
        self.proyecto_id = proyecto_id
        self.callback = callback
        self._cot_rows = []
        self._build()
        if proyecto_id:
            self._load()

    def _build(self):
        # ─── Barra superior de color ───────────────────────────────────────
        tk.Frame(self, bg=C_PROYECTOS, height=3).pack(fill="x")

        # ─── Contenedor principal sin scroll (todo visible) ─────────────────
        main = tk.Frame(self, bg=PANEL_BG)
        main.pack(fill="both", expand=True, padx=12, pady=8)

        # ─── Datos del proyecto ────────────────────────────────────────────
        tk.Label(main, text="DATOS DEL PROYECTO", font=("Segoe UI", 9, "bold"),
                 fg=C_PROYECTOS, bg=PANEL_BG).pack(anchor="w", pady=(0,8))

        # Frame para los campos en grid
        campos_frame = tk.Frame(main, bg=PANEL_BG)
        campos_frame.pack(fill="x")
        campos_frame.columnconfigure(1, weight=1)

        self.vars = {}
        
        conn = get_conn()
        clientes = conn.execute("SELECT id,nombre FROM clientes WHERE activo=1 ORDER BY nombre").fetchall()
        conn.close()
        self.clientes_map = {c[1]: c[0] for c in clientes}

        # Campos del formulario (más compactos)
        row = 0
        # Cliente
        label(campos_frame, "Cliente *", fg=TEXT_SECONDARY).grid(row=row, column=0, sticky="w", padx=(0,8), pady=3)
        v = tk.StringVar()
        self.vars["cliente"] = v
        combo(campos_frame, list(self.clientes_map.keys()), textvariable=v, width=28).grid(row=row, column=1, sticky="ew", pady=3)
        row += 1

        # Nombre
        label(campos_frame, "Nombre *", fg=TEXT_SECONDARY).grid(row=row, column=0, sticky="w", padx=(0,8), pady=3)
        v = tk.StringVar()
        self.vars["nombre"] = v
        entry(campos_frame, textvariable=v, width=30).grid(row=row, column=1, sticky="ew", pady=3)
        row += 1

        # Descripción
        label(campos_frame, "Descripción", fg=TEXT_SECONDARY).grid(row=row, column=0, sticky="nw", padx=(0,8), pady=3)
        self.desc = text_area(campos_frame, height=2, width=30)
        self.desc.grid(row=row, column=1, sticky="ew", pady=3)
        row += 1

        # Fecha inicio
        label(campos_frame, "Fecha inicio", fg=TEXT_SECONDARY).grid(row=row, column=0, sticky="w", padx=(0,8), pady=3)
        v = tk.StringVar()
        self.vars["fecha_inicio"] = v
        entry_fecha(campos_frame, textvariable=v, width=12).grid(row=row, column=1, sticky="w", pady=3)
        row += 1

        # Fecha fin
        label(campos_frame, "Fecha fin", fg=TEXT_SECONDARY).grid(row=row, column=0, sticky="w", padx=(0,8), pady=3)
        v = tk.StringVar()
        self.vars["fecha_fin"] = v
        entry_fecha(campos_frame, textvariable=v, width=12).grid(row=row, column=1, sticky="w", pady=3)
        row += 1

        # Estado
        label(campos_frame, "Estado", fg=TEXT_SECONDARY).grid(row=row, column=0, sticky="w", padx=(0,8), pady=3)
        v = tk.StringVar(value="Activo")
        self.vars["estado"] = v
        combo(campos_frame, ["Activo","Completado","Pausado","Cancelado"], textvariable=v, width=20).grid(row=row, column=1, sticky="w", pady=3)
        row += 1

        # Notas
        label(campos_frame, "Notas", fg=TEXT_SECONDARY).grid(row=row, column=0, sticky="nw", padx=(0,8), pady=3)
        self.notas = text_area(campos_frame, height=2, width=30)
        self.notas.grid(row=row, column=1, sticky="ew", pady=3)
        row += 1

        # ─── Separador ─────────────────────────────────────────────────────
        separator(main, bg=BORDER).pack(fill="x", pady=10)

        # ─── Sección cotizaciones ──────────────────────────────────────────
        tk.Label(main, text="COTIZACIONES", font=("Segoe UI", 9, "bold"),
                 fg=C_PROYECTOS, bg=PANEL_BG).pack(anchor="w", pady=(0,6))

        # Frame para las cotizaciones (con altura limitada)
        cot_frame = tk.Frame(main, bg=PANEL_BG, height=100)
        cot_frame.pack(fill="x")
        cot_frame.pack_propagate(False)

        # Header
        hdr = tk.Frame(cot_frame, bg=PANEL_BG)
        hdr.pack(fill="x")
        tk.Label(hdr, text="Nº Cotización", font=("Segoe UI", 8, "bold"),
                 fg=TEXT_SECONDARY, bg=PANEL_BG, width=15, anchor="w").pack(side="left", padx=4)
        tk.Label(hdr, text="Descripción", font=("Segoe UI", 8, "bold"),
                 fg=TEXT_SECONDARY, bg=PANEL_BG).pack(side="left", padx=4, fill="x", expand=True)

        # Frame para las filas (con scroll si es necesario)
        rows_container = tk.Frame(cot_frame, bg=PANEL_BG)
        rows_container.pack(fill="both", expand=True)
        
        self.cots_frame = tk.Frame(rows_container, bg=PANEL_BG)
        self.cots_frame.pack(fill="x")

        # Botón agregar cotización
        btn_frame = tk.Frame(main, bg=PANEL_BG)
        btn_frame.pack(fill="x", pady=(6,0))
        btn(btn_frame, "+ Agregar cotización", self._add_cot_row,
            color=C_PROYECTOS).pack(side="left")

        # Agregar al menos 1 fila si es nuevo
        if not self.proyecto_id:
            self._add_cot_row()

        # ─── Botones ───────────────────────────────────────────────────────
        bf = tk.Frame(self, bg=PANEL_BG, pady=8)
        bf.pack(fill="x", padx=16, side="bottom")
        separator(bf, bg=BORDER).pack(fill="x", pady=(0,8))
        btn(bf, "💾 Guardar", self._save, color=C_PROYECTOS).pack(side="right", padx=4)
        btn(bf, "Cancelar", self.destroy, color=CARD_BG).pack(side="right", padx=4)

    def _add_cot_row(self, numero="", descripcion=""):
        """Agrega una fila editable de cotización."""
        idx = len(self._cot_rows)
        bg = CARD_BG if idx % 2 == 0 else DARK_BG

        row_f = tk.Frame(self.cots_frame, bg=bg, pady=2)
        row_f.pack(fill="x", pady=1)

        # Número
        num_var = tk.StringVar(value=numero)
        e_num = entry(row_f, textvariable=num_var, width=15)
        e_num.config(bg=bg)
        e_num.pack(side="left", padx=(4,4))

        # Descripción
        desc_var = tk.StringVar(value=descripcion)
        e_desc = entry(row_f, textvariable=desc_var, width=25)
        e_desc.config(bg=bg)
        e_desc.pack(side="left", padx=(0,4), fill="x", expand=True)

        # Botón quitar
        def _remove(f=row_f, nv=num_var, dv=desc_var):
            f.destroy()
            self._cot_rows = [(n,d,fr) for n,d,fr in self._cot_rows if fr != f]
        tk.Button(row_f, text="✕", font=FONT_SMALL,
                  fg=DANGER, bg=bg, relief="flat", cursor="hand2",
                  bd=0, padx=4,
                  command=_remove).pack(side="right", padx=4)

        self._cot_rows.append((num_var, desc_var, row_f))

    def _load(self):
        """Carga datos del proyecto existente y sus cotizaciones."""
        conn = get_conn()
        row = conn.execute("""SELECT p.*,cl.nombre FROM proyectos p
                               JOIN clientes cl ON cl.id=p.cliente_id WHERE p.id=?""",
                           (self.proyecto_id,)).fetchone()
        
        self.vars["cliente"].set(row[8] or "")
        self.vars["nombre"].set(row[2] or "")
        self.vars["descripcion"] = tk.StringVar(value=row[3] or "")  # Campo virtual
        self.desc.insert("1.0", row[3] or "")
        self.vars["fecha_inicio"].set(row[4] or "")
        self.vars["fecha_fin"].set(row[5] or "")
        self.vars["estado"].set(row[6] or "Activo")
        self.notas.insert("1.0", row[7] or "")

        # Cargar cotizaciones existentes
        cots = conn.execute(
            "SELECT numero, COALESCE(descripcion,'') FROM cotizaciones WHERE proyecto_id=? ORDER BY numero",
            (self.proyecto_id,)).fetchall()
        conn.close()
        
        for numero, desc in cots:
            self._add_cot_row(numero, desc)

    def _save(self):
        cn = self.vars["cliente"].get()
        nombre = self.vars["nombre"].get().strip()
        if not cn or not nombre:
            messagebox.showerror("Error", "Cliente y nombre son obligatorios.")
            return
        
        cid = self.clientes_map.get(cn)
        if not cid:
            messagebox.showerror("Error", "Selecciona un cliente válido.")
            return

        # Recopilar cotizaciones válidas
        cots_validas = [
            (nv.get().strip(), dv.get().strip())
            for nv, dv, _ in self._cot_rows
            if nv.get().strip()
        ]
        if not cots_validas:
            messagebox.showerror("Error", "Agrega al menos una cotización con número.")
            return

        d = {k: v.get().strip() for k, v in self.vars.items() if isinstance(v, tk.StringVar)}
        conn = get_conn()

        if self.proyecto_id:
            conn.execute("""UPDATE proyectos SET cliente_id=?,nombre=?,descripcion=?,
                           fecha_inicio=?,fecha_fin=?,estado=?,notas=? WHERE id=?""",
                        (cid, d["nombre"], self.desc.get("1.0","end").strip(),
                         d.get("fecha_inicio",""), d.get("fecha_fin",""), d["estado"],
                         self.notas.get("1.0","end").strip(), self.proyecto_id))
            pid = self.proyecto_id
            
            # Actualizar cotizaciones
            existentes = {r[0] for r in conn.execute(
                "SELECT numero FROM cotizaciones WHERE proyecto_id=?", (pid,)).fetchall()}
            
            for numero, desc in cots_validas:
                if numero not in existentes:
                    conn.execute(
                        "INSERT INTO cotizaciones (proyecto_id,numero,descripcion) VALUES (?,?,?)",
                        (pid, numero, desc))
                else:
                    conn.execute(
                        "UPDATE cotizaciones SET descripcion=? WHERE proyecto_id=? AND numero=?",
                        (desc, pid, numero))
        else:
            cur = conn.execute("""INSERT INTO proyectos
                (cliente_id,nombre,descripcion,fecha_inicio,fecha_fin,estado,notas)
                VALUES (?,?,?,?,?,?,?)""",
                (cid, d["nombre"], self.desc.get("1.0","end").strip(),
                 d.get("fecha_inicio",""), d.get("fecha_fin",""), d["estado"],
                 self.notas.get("1.0","end").strip()))
            pid = cur.lastrowid
            
            for numero, desc in cots_validas:
                conn.execute(
                    "INSERT INTO cotizaciones (proyecto_id,numero,descripcion) VALUES (?,?,?)",
                    (pid, numero, desc))

        conn.commit()
        conn.close()
        self.callback()
        self.destroy()


class CotizacionForm(Modal):
    def __init__(self, parent, cot_id, proyecto_id, callback):
        super().__init__(parent, "Editar Cotización" if cot_id else "Nueva Cotización", 440, 200)
        self.cot_id = cot_id
        self.proyecto_id = proyecto_id
        self.callback = callback
        self._build()
        if cot_id:
            self._load()

    def _build(self):
        f = self.content
        f.columnconfigure(1, weight=1)
        self.vars = {}
        for i,(lbl_txt,key) in enumerate([("Número *","numero"),("Descripción","descripcion")]):
            label(f,lbl_txt,fg=TEXT_SECONDARY).grid(row=i,column=0,sticky="w",padx=(0,10),pady=8)
            v = tk.StringVar()
            self.vars[key] = v
            entry(f,textvariable=v,width=32).grid(row=i,column=1,sticky="ew",pady=8)
        bf = tk.Frame(self,bg=PANEL_BG,pady=8)
        bf.pack(fill="x",padx=16)
        btn(bf,"💾 Guardar",self._save).pack(side="right",padx=4)
        btn(bf,"Cancelar",self.destroy,color=CARD_BG).pack(side="right",padx=4)

    def _load(self):
        conn = get_conn()
        row = conn.execute("SELECT numero,descripcion FROM cotizaciones WHERE id=?",(self.cot_id,)).fetchone()
        conn.close()
        self.vars["numero"].set(row[0] or "")
        self.vars["descripcion"].set(row[1] or "")

    def _save(self):
        numero = self.vars["numero"].get().strip()
        if not numero:
            messagebox.showerror("Error","El número es obligatorio.")
            return
        conn = get_conn()
        if self.cot_id:
            conn.execute("UPDATE cotizaciones SET numero=?,descripcion=? WHERE id=?",
                        (numero,self.vars["descripcion"].get().strip(),self.cot_id))
        else:
            conn.execute("INSERT INTO cotizaciones (proyecto_id,numero,descripcion) VALUES (?,?,?)",
                        (self.proyecto_id,numero,self.vars["descripcion"].get().strip()))
        conn.commit()
        conn.close()
        self.callback()
        self.destroy()


class ActividadForm(Modal):
    def __init__(self, parent, act_id, cotizacion_id, callback):
        super().__init__(parent, "Editar Actividad" if act_id else "Nueva Actividad", 520, 300)
        self.act_id = act_id
        self.cotizacion_id = cotizacion_id
        self.callback = callback
        self._build()
        if act_id:
            self._load()

    def _build(self):
        f = self.content
        f.columnconfigure(1, weight=1)
        self.vars = {}
        label(f,"Descripción *",fg=TEXT_SECONDARY).grid(row=0,column=0,sticky="nw",padx=(0,10),pady=6)
        self.desc = text_area(f,height=3,width=38)
        self.desc.grid(row=0,column=1,sticky="ew",pady=6)
        for i,(lbl_txt,key,wtype,opts) in enumerate([
            ("Estado","estado","combo",ESTADOS_ACTIVIDAD),
            ("Nº Reporte","numero_reporte","entry",None),
            ("Notas","notas","entry",None),
        ]):
            label(f,lbl_txt,fg=TEXT_SECONDARY).grid(row=i+1,column=0,sticky="w",padx=(0,10),pady=6)
            v = tk.StringVar()
            self.vars[key] = v
            if wtype == "combo":
                combo(f,opts,textvariable=v,width=20).grid(row=i+1,column=1,sticky="w",pady=6)
            else:
                entry(f,textvariable=v,width=32).grid(row=i+1,column=1,sticky="ew",pady=6)
        bf = tk.Frame(self,bg=PANEL_BG,pady=8)
        bf.pack(fill="x",padx=16)
        btn(bf,"💾 Guardar",self._save).pack(side="right",padx=4)
        btn(bf,"Cancelar",self.destroy,color=CARD_BG).pack(side="right",padx=4)

    def _load(self):
        conn = get_conn()
        row = conn.execute("SELECT descripcion,estado,numero_reporte,notas FROM actividades WHERE id=?",
                           (self.act_id,)).fetchone()
        conn.close()
        self.desc.insert("1.0", row[0] or "")
        self.vars["estado"].set(row[1] or "")
        self.vars["numero_reporte"].set(row[2] or "")
        self.vars["notas"].set(row[3] or "")

    def _save(self):
        desc = self.desc.get("1.0","end").strip()
        if not desc:
            messagebox.showerror("Error","La descripción es obligatoria.")
            return
        d = {k:v.get().strip() for k,v in self.vars.items()}
        conn = get_conn()
        if self.act_id:
            conn.execute("""UPDATE actividades SET descripcion=?,estado=?,numero_reporte=?,notas=? WHERE id=?""",
                        (desc,d["estado"],d["numero_reporte"],d["notas"],self.act_id))
        else:
            orden = conn.execute("SELECT COALESCE(MAX(orden),0) FROM actividades WHERE cotizacion_id=?",
                                 (self.cotizacion_id,)).fetchone()[0]
            conn.execute("""INSERT INTO actividades (cotizacion_id,descripcion,estado,numero_reporte,notas,orden)
                           VALUES (?,?,?,?,?,?)""",
                        (self.cotizacion_id,desc,d["estado"],d["numero_reporte"],d["notas"],orden+1))
        conn.commit()
        conn.close()
        self.callback()
        self.destroy()


class ImportarExcelForm(Modal):
    def __init__(self, parent, filepath, cotizacion_id, callback):
        super().__init__(parent, "Importar desde Excel", 700, 520)
        self.filepath = filepath
        self.cotizacion_id = cotizacion_id
        self.callback = callback
        self.preview = []
        self._build()
        self._cargar_preview()

    def _build(self):
        f = self.content
        label(f,"Configura las columnas y fila de inicio, luego previsualiza:",
              fg=TEXT_SECONDARY,font=FONT_SMALL).pack(anchor="w",pady=(0,6))

        cfg = tk.Frame(f,bg=PANEL_BG)
        cfg.pack(fill="x",pady=(0,6))
        for lbl,var_name,default,opts in [
            ("Col. Actividad:","col_act","B",["A","B","C","D","E","F"]),
            ("Col. Estado:","col_est","C",["A","B","C","D","E","F"]),
            ("Col. Notas:","col_not","F",["—","A","B","C","D","E","F"]),
        ]:
            label(cfg,lbl,fg=TEXT_SECONDARY).pack(side="left",padx=(8,2))
            v = tk.StringVar(value=default)
            setattr(self,var_name,v)
            combo(cfg,opts,textvariable=v,width=3).pack(side="left",padx=2)
        label(cfg,"Fila inicio:",fg=TEXT_SECONDARY).pack(side="left",padx=(8,2))
        self.fila_ini = tk.StringVar(value="8")
        entry(cfg,textvariable=self.fila_ini,width=4).pack(side="left")
        btn(cfg,"↻ Ver","",color=CARD_BG).pack(side="left",padx=8)
        # fix button command after widget exists
        for w in cfg.winfo_children():
            if isinstance(w,tk.Button):
                w.config(command=self._cargar_preview)

        cols = ("actividad","estado","reporte","notas")
        heads = ("Actividad","Estado","Nº Reporte","Notas")
        widths = (310,90,90,140)
        tf, self.tree_prev = make_tree(f, cols, heads, widths)
        tf.pack(fill="both",expand=True,pady=4)

        bf = tk.Frame(self,bg=PANEL_BG,pady=8)
        bf.pack(fill="x",padx=16)
        self.lbl_count = label(bf,"",fg=TEXT_SECONDARY,bg=PANEL_BG)
        self.lbl_count.pack(side="left")
        btn(bf,"📥 Importar",self._importar).pack(side="right",padx=4)
        btn(bf,"Cancelar",self.destroy,color=CARD_BG).pack(side="right",padx=4)

    def _col(self, letra):
        return ord(letra.upper()) - ord('A')

    def _cargar_preview(self, *args):
        for r in self.tree_prev.get_children():
            self.tree_prev.delete(r)
        self.preview = []
        try:
            import openpyxl, re
            wb = openpyxl.load_workbook(self.filepath, data_only=True)
            ws = wb.active
            ca = self._col(self.col_act.get())
            ce = self._col(self.col_est.get())
            cn_str = self.col_not.get()
            cn = self._col(cn_str) if cn_str != "—" else None
            try:
                fi = int(self.fila_ini.get())
            except:
                fi = 8
            for row in ws.iter_rows(min_row=fi, values_only=True):
                act = row[ca] if len(row) > ca else None
                if not act or not str(act).strip():
                    continue
                act = str(act).strip()
                est = str(row[ce]).strip() if len(row)>ce and row[ce] else ""
                if est in ("None","nan"): est = ""
                not_txt = str(row[cn]).strip() if cn is not None and len(row)>cn and row[cn] else ""
                if not_txt in ("None","nan"): not_txt = ""
                m = re.search(r'\d{6,}', not_txt)
                rep = m.group(0) if m else ""
                self.preview.append((act, est, rep, not_txt))
                i = len(self.preview)-1
                tag = "evenrow" if i%2==0 else "oddrow"
                self.tree_prev.insert("","end",values=(act[:70],est or "—",rep,not_txt[:40]),
                                      tags=(tag,f"ec_{i}"))
                self.tree_prev.tag_configure(f"ec_{i}",
                    foreground=COLOR_ESTADO.get(est,TEXT_SECONDARY))
            self.lbl_count.config(text=f"{len(self.preview)} actividades encontradas")
        except Exception as e:
            messagebox.showerror("Error",str(e))

    def _importar(self):
        if not self.preview:
            messagebox.showwarning("Aviso","No hay actividades para importar.")
            return
        conn = get_conn()
        orden = conn.execute("SELECT COALESCE(MAX(orden),0) FROM actividades WHERE cotizacion_id=?",
                             (self.cotizacion_id,)).fetchone()[0]
        for i,(desc,estado,reporte,notas) in enumerate(self.preview):
            conn.execute("""INSERT INTO actividades (cotizacion_id,descripcion,estado,numero_reporte,notas,orden)
                           VALUES (?,?,?,?,?,?)""",
                        (self.cotizacion_id,desc,estado,reporte,notas,orden+i+1))
        conn.commit()
        conn.close()
        messagebox.showinfo("Listo",f"{len(self.preview)} actividades importadas correctamente.")
        self.callback()
        self.destroy()


# ─── MÓDULO: HISTORIAL UNIFICADO ─────────────────────────────────────────────

class HistorialTab(tk.Frame):
    """
    Pestaña central de Historial. Permite elegir tipo, seleccionar el registro
    y ver/exportar el historial completo en PDF.
    """
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL_BG)
        self.tipo_actual = tk.StringVar(value="Cliente")
        self.seleccion_id = None
        self._build()
        self._cargar_lista()

    def _build(self):
        # ── Toolbar superior ──────────────────────────────────────────────
        tb = tk.Frame(self, bg=C_HISTORIAL, pady=10)
        tb.pack(fill="x")
        label(tb, "  Historial", font=FONT_HEADER, fg=TEXT_PRIMARY, bg=C_HISTORIAL).pack(side="left")

        # Selector de tipo
        tipos_frame = tk.Frame(tb, bg=C_HISTORIAL)
        tipos_frame.pack(side="left", padx=24)
        label(tipos_frame, "Ver historial de:", fg=TEXT_PRIMARY, bg=C_HISTORIAL).pack(side="left", padx=(0,10))
        for tipo in ["Cliente", "Servicio", "Correctivo", "Proyecto"]:
            tk.Radiobutton(
                tipos_frame, text=tipo,
                variable=self.tipo_actual, value=tipo,
                command=self._on_tipo,
                bg=C_HISTORIAL, fg=TEXT_PRIMARY,
                selectcolor=DARK_BG, activebackground=DARK_BG,
                activeforeground=ACCENT, font=FONT_BODY,
                indicatoron=0, relief="flat", cursor="hand2",
                padx=10, pady=4,
            ).pack(side="left", padx=2)

        if HAS_REPORTLAB:
            btn(tb, "📄 Exportar PDF", self.exportar_pdf).pack(side="right", padx=8)
        else:
            label(tb, "  ⚠ pip install reportlab para PDF", fg=WARNING, bg=C_HISTORIAL).pack(side="right", padx=8)

        # ── Panel principal: izquierda (lista) + derecha (detalle) ────────
        paned = tk.PanedWindow(self, orient="horizontal", bg=BORDER, sashwidth=6, sashrelief="flat")
        paned.pack(fill="both", expand=True)

        # Panel izquierdo — lista de registros
        left = tk.Frame(paned, bg=PANEL_BG)
        paned.add(left, minsize=310)

        self.lbl_lista = label(left, "Clientes", font=FONT_HEADER, fg=TEXT_SECONDARY, bg=PANEL_BG)
        self.lbl_lista.pack(anchor="w", padx=8, pady=(8,4))

        # Filtro de búsqueda
        sf = tk.Frame(left, bg=PANEL_BG)
        sf.pack(fill="x", padx=8, pady=(0,4))
        label(sf, "Buscar:", fg=TEXT_SECONDARY).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self._cargar_lista())
        entry(sf, textvariable=self.search_var, width=22).pack(side="left", padx=6)

        self.tree_lista = ttk.Treeview(left, show="headings", style="Dark.Treeview", selectmode="browse")
        vsb = ttk.Scrollbar(left, orient="vertical", command=self.tree_lista.yview)
        self.tree_lista.configure(yscrollcommand=vsb.set)
        self.tree_lista.pack(side="left", fill="both", expand=True, padx=(8,0), pady=4)
        vsb.pack(side="right", fill="y", pady=4, padx=(0,4))
        self.tree_lista.bind("<<TreeviewSelect>>", self._on_seleccion)

        # Panel derecho — detalle del historial
        right = tk.Frame(paned, bg=PANEL_BG)
        paned.add(right, minsize=560)

        self.lbl_detalle = label(right, "← Selecciona un registro", font=FONT_HEADER,
                                  fg=TEXT_SECONDARY, bg=PANEL_BG)
        self.lbl_detalle.pack(anchor="w", padx=8, pady=(8,4))

        # Filtro de fechas (solo visible en cliente/servicio/correctivo)
        self.fecha_frame = tk.Frame(right, bg=PANEL_BG)
        self.fecha_frame.pack(fill="x", padx=8, pady=(0,4))
        label(self.fecha_frame, "Desde:", fg=TEXT_SECONDARY).pack(side="left")
        self.desde_var = tk.StringVar()
        entry(self.fecha_frame, textvariable=self.desde_var, width=11).pack(side="left", padx=4)
        label(self.fecha_frame, "Hasta:", fg=TEXT_SECONDARY).pack(side="left", padx=(8,0))
        self.hasta_var = tk.StringVar()
        entry(self.fecha_frame, textvariable=self.hasta_var, width=11).pack(side="left", padx=4)
        btn(self.fecha_frame, "🔍 Filtrar", self._cargar_detalle, color=CARD_BG).pack(side="left", padx=8)

        # Árbol de detalle (con múltiples columnas, configuramos dinámicamente)
        det_frame = tk.Frame(right, bg=PANEL_BG)
        det_frame.pack(fill="both", expand=True, padx=8, pady=4)
        self.tree_det = ttk.Treeview(det_frame, show="headings", style="Dark.Treeview")
        vsb2 = ttk.Scrollbar(det_frame, orient="vertical", command=self.tree_det.yview)
        hsb2 = ttk.Scrollbar(det_frame, orient="horizontal", command=self.tree_det.xview)
        self.tree_det.configure(yscrollcommand=vsb2.set, xscrollcommand=hsb2.set)
        self.tree_det.grid(row=0, column=0, sticky="nsew")
        vsb2.grid(row=0, column=1, sticky="ns")
        hsb2.grid(row=1, column=0, sticky="ew")
        det_frame.rowconfigure(0, weight=1)
        det_frame.columnconfigure(0, weight=1)

        # Resumen stats
        self.lbl_stats = label(right, "", fg=TEXT_SECONDARY, font=FONT_SMALL, bg=PANEL_BG)
        self.lbl_stats.pack(anchor="w", padx=8, pady=(0,6))

    # ── Cambio de tipo ────────────────────────────────────────────────────
    def _on_tipo(self):
        self.seleccion_id = None
        self.search_var.set("")
        self.lbl_detalle.config(text="← Selecciona un registro")
        self.lbl_stats.config(text="")
        for c in self.tree_det.get_children():
            self.tree_det.delete(c)
        self._cargar_lista()
        # Ocultar filtro de fechas en Proyecto
        tipo = self.tipo_actual.get()
        if tipo == "Proyecto":
            self.fecha_frame.pack_forget()
        else:
            if not self.fecha_frame.winfo_ismapped():
                self.fecha_frame.pack(fill="x", padx=8, pady=(0,4), before=self.tree_det.master)

    def _cargar_lista(self):
        # Limpiar
        for col in self.tree_lista["columns"]:
            pass
        self.tree_lista.delete(*self.tree_lista.get_children())
        q = "%" + self.search_var.get().strip() + "%"
        tipo = self.tipo_actual.get()
        conn = get_conn()

        if tipo == "Cliente":
            self.lbl_lista.config(text="Clientes")
            self.tree_lista["columns"] = ("id","nombre","contacto","equipos")
            for col, head, w in [("id","ID",40),("nombre","Nombre",160),("contacto","Contacto",100),("equipos","Equipos",55)]:
                self.tree_lista.heading(col, text=head)
                self.tree_lista.column(col, width=w, minwidth=30)
            rows = conn.execute("""
                SELECT cl.id, cl.nombre, COALESCE(cl.contacto,'—'),
                       COUNT(eq.id)
                FROM clientes cl
                LEFT JOIN equipos eq ON eq.cliente_id=cl.id
                WHERE cl.nombre LIKE ? OR cl.contacto LIKE ?
                GROUP BY cl.id ORDER BY cl.nombre""", (q,q)).fetchall()
            for i,r in enumerate(rows):
                self.tree_lista.insert("","end", values=r, tags=("e" if i%2==0 else "o",))

        elif tipo == "Servicio":
            self.lbl_lista.config(text="Intervenciones por equipo")
            self.tree_lista["columns"] = ("id","cliente","equipo","tipo","fecha")
            for col, head, w in [("id","ID",35),("cliente","Cliente",120),("equipo","Equipo",120),("tipo","Tipo",80),("fecha","Fecha",85)]:
                self.tree_lista.heading(col, text=head)
                self.tree_lista.column(col, width=w, minwidth=30)
            rows = conn.execute("""
                SELECT i.id, cl.nombre,
                       eq.tipo || ' ' || COALESCE(eq.modelo,'') || ' (' || COALESCE(eq.ubicacion,'') || ')',
                       i.tipo, i.fecha
                FROM intervenciones i
                JOIN clientes cl ON cl.id=i.cliente_id
                JOIN equipos eq ON eq.id=i.equipo_id
                WHERE cl.nombre LIKE ? OR eq.tipo LIKE ? OR eq.ubicacion LIKE ?
                ORDER BY i.fecha DESC""", (q,q,q)).fetchall()
            for i,r in enumerate(rows):
                self.tree_lista.insert("","end", values=r, tags=("e" if i%2==0 else "o",))

        elif tipo == "Correctivo":
            self.lbl_lista.config(text="Correctivos")
            self.tree_lista["columns"] = ("id","cliente","equipo","prioridad","estado","apertura")
            for col, head, w in [("id","ID",35),("cliente","Cliente",110),("equipo","Equipo",120),
                                  ("prioridad","Prior.",60),("estado","Estado",80),("apertura","Apertura",80)]:
                self.tree_lista.heading(col, text=head)
                self.tree_lista.column(col, width=w, minwidth=30)
            rows = conn.execute("""
                SELECT c.id, cl.nombre,
                       eq.tipo || ' ' || COALESCE(eq.modelo,''),
                       c.prioridad, c.estado, c.fecha_apertura
                FROM correctivos c
                JOIN clientes cl ON cl.id=c.cliente_id
                JOIN equipos eq ON eq.id=c.equipo_id
                WHERE cl.nombre LIKE ? OR c.estado LIKE ?
                ORDER BY c.fecha_apertura DESC""", (q,q)).fetchall()
            for i,r in enumerate(rows):
                prio = r[3]
                color_tag = f"p_{prio}"
                self.tree_lista.insert("","end", values=r,
                    tags=("e" if i%2==0 else "o", color_tag))
            self.tree_lista.tag_configure("p_Alta", foreground=DANGER)
            self.tree_lista.tag_configure("p_Media", foreground=WARNING)
            self.tree_lista.tag_configure("p_Baja", foreground=TEXT_SECONDARY)

        elif tipo == "Proyecto":
            self.lbl_lista.config(text="Proyectos")
            # SOLO 4 COLUMNAS (sin Notas)
            self.tree_lista["columns"] = ("id","cliente","nombre","estado","avance")
            for col, head, w in [("id","ID",35),("cliente","Cliente",110),("nombre","Proyecto",140),
                                  ("estado","Estado",70),("avance","Avance",60)]:
                self.tree_lista.heading(col, text=head)
                self.tree_lista.column(col, width=w, minwidth=30)
            rows = conn.execute("""
                SELECT p.id, cl.nombre, p.nombre, p.estado
                FROM proyectos p JOIN clientes cl ON cl.id=p.cliente_id
                WHERE p.nombre LIKE ? OR cl.nombre LIKE ?
                ORDER BY p.estado, cl.nombre""", (q,q)).fetchall()
            for i,r in enumerate(rows):
                pid = r[0]
                acts = conn.execute("""SELECT a.estado FROM actividades a
                                       JOIN cotizaciones c ON c.id=a.cotizacion_id
                                       WHERE c.proyecto_id=?""", (pid,)).fetchall()
                avance = calcular_avance([a[0] for a in acts])
                self.tree_lista.insert("","end", values=(r[0],r[1],r[2],r[3],f"{avance:.0f}%"),
                                       tags=("e" if i%2==0 else "o",))

    # ── Selección de registro ────────────────────────────────────────────
    def _on_seleccion(self, event=None):
        sel = self.tree_lista.selection()
        if not sel:
            return
        self.seleccion_id = self.tree_lista.item(sel[0])["values"][0]
        self._cargar_detalle()

    def _cargar_detalle(self):
        for c in self.tree_det.get_children():
            self.tree_det.delete(c)
        self.lbl_stats.config(text="")
        if not self.seleccion_id:
            return
        tipo = self.tipo_actual.get()
        desde = self.desde_var.get().strip()
        hasta = self.hasta_var.get().strip()

        if tipo == "Cliente":
            self._detalle_cliente(desde, hasta)
        elif tipo == "Servicio":
            self._detalle_intervencion()
        elif tipo == "Correctivo":
            self._detalle_correctivo()
        elif tipo == "Proyecto":
            self._detalle_proyecto()

    # ── Detalle: Cliente ─────────────────────────────────────────────────
    def _detalle_cliente(self, desde="", hasta=""):
        conn = get_conn()
        cl = conn.execute("SELECT nombre,contacto,telefono,email,direccion FROM clientes WHERE id=?",
                          (self.seleccion_id,)).fetchone()
        self.lbl_detalle.config(text=f"Historial de Cliente: {cl[0]}")
        self.tree_det["columns"] = ("fecha","equipo","tipo","falla","accion","tecnico","tiempo","estado")
        for col,head,w in [("fecha","Fecha",85),("equipo","Equipo",160),("tipo","Tipo",80),
                           ("falla","Tipo Falla",110),("accion","Acción",180),
                           ("tecnico","Técnico",90),("tiempo","Min",45),("estado","Estado",75)]:
            self.tree_det.heading(col, text=head)
            self.tree_det.column(col, width=w, minwidth=40)
        sql = """SELECT i.fecha,
                        eq.tipo||' '||COALESCE(eq.modelo,'')||' ('||COALESCE(eq.ubicacion,'')||')',
                        i.tipo, COALESCE(i.tipo_falla,'—'),
                        SUBSTR(COALESCE(i.accion_tomada,''),1,60),
                        COALESCE(i.tecnico,'—'), COALESCE(i.tiempo_minutos,'—'), i.estado
                 FROM intervenciones i JOIN equipos eq ON eq.id=i.equipo_id
                 WHERE i.cliente_id=?"""
        params = [self.seleccion_id]
        if desde:
            sql += " AND i.fecha>=?"; params.append(desde)
        if hasta:
            sql += " AND i.fecha<=?"; params.append(hasta)
        sql += " ORDER BY i.fecha DESC"
        rows = conn.execute(sql, params).fetchall()
        total_min = 0
        for i,r in enumerate(rows):
            tag = "e" if i%2==0 else "o"
            self.tree_det.insert("","end", values=r, tags=(tag,))
            try: total_min += int(r[6])
            except: pass
        self.tree_det.tag_configure("e", background=CARD_BG)
        self.tree_det.tag_configure("o", background="#1a2d42")
        self.lbl_stats.config(
            text=f"Total: {len(rows)} intervenciones  |  Tiempo total: {total_min} min ({total_min//60}h {total_min%60}m)")
        conn.close()

    # ── Detalle: Servicio individual ─────────────────────────────────
    def _detalle_intervencion(self):
        conn = get_conn()
        row = conn.execute("""
            SELECT i.fecha, i.tipo, i.tipo_falla, i.descripcion_falla,
                   i.accion_tomada, i.materiales, i.tiempo_minutos, i.tecnico,
                   i.estado, i.observaciones,
                   cl.nombre, eq.tipo||' '||COALESCE(eq.modelo,'')||' ('||COALESCE(eq.ubicacion,'')||')',
                   eq.numero_serie, eq.zona, eq.lazo
            FROM intervenciones i
            JOIN clientes cl ON cl.id=i.cliente_id
            JOIN equipos eq ON eq.id=i.equipo_id
            WHERE i.id=?""", (self.seleccion_id,)).fetchone()
        if not row:
            conn.close()
            return
        self.lbl_detalle.config(text=f"Servicio #{self.seleccion_id} — {row[10]}")
        self.tree_det["columns"] = ("campo","valor")
        self.tree_det.heading("campo", text="Campo")
        self.tree_det.heading("valor", text="Detalle")
        self.tree_det.column("campo", width=160, minwidth=100)
        self.tree_det.column("valor", width=500, minwidth=200)
        campos = [
            ("Cliente", row[10]), ("Equipo", row[11]),
            ("Nº Serie", row[12] or "—"), ("Zona", row[13] or "—"), ("Lazo", row[14] or "—"),
            ("Fecha", row[0]), ("Tipo Servicio", row[1]), ("Tipo falla", row[2] or "—"),
            ("Descripción falla", row[3] or "—"), ("Acción tomada", row[4] or "—"),
            ("Materiales", row[5] or "—"), ("Tiempo (min)", str(row[6] or "—")),
            ("Técnico", row[7] or "—"), ("Estado", row[8]), ("Observaciones", row[9] or "—"),
        ]
        for i,(campo,valor) in enumerate(campos):
            tag = "e" if i%2==0 else "o"
            self.tree_det.insert("","end", values=(campo, valor), tags=(tag,))
        self.tree_det.tag_configure("e", background=CARD_BG)
        self.tree_det.tag_configure("o", background="#1a2d42")
        # También historial completo del mismo equipo
        eq_id = conn.execute("SELECT equipo_id FROM intervenciones WHERE id=?",
                             (self.seleccion_id,)).fetchone()[0]
        hist = conn.execute("""SELECT fecha,tipo,COALESCE(tipo_falla,'—'),
                                      SUBSTR(COALESCE(accion_tomada,''),1,50),tecnico,estado
                               FROM intervenciones WHERE equipo_id=? ORDER BY fecha DESC""",
                            (eq_id,)).fetchall()
        self.lbl_stats.config(text=f"Historial completo del equipo: {len(hist)} intervenciones registradas")
        conn.close()

    # ── Detalle: Correctivo ──────────────────────────────────────────────
    def _detalle_correctivo(self):
        conn = get_conn()
        row = conn.execute("""
            SELECT c.fecha_apertura, c.fecha_cierre, c.prioridad, c.descripcion,
                   c.estado, c.tecnico_asignado, c.notas,
                   cl.nombre, cl.contacto, cl.telefono,
                   eq.tipo||' '||COALESCE(eq.modelo,''),
                   eq.ubicacion, eq.zona, eq.lazo, eq.numero_serie
            FROM correctivos c
            JOIN clientes cl ON cl.id=c.cliente_id
            JOIN equipos eq ON eq.id=c.equipo_id
            WHERE c.id=?""", (self.seleccion_id,)).fetchone()
        if not row:
            conn.close()
            return
        self.lbl_detalle.config(text=f"Correctivo #{self.seleccion_id} — {row[7]}")
        self.tree_det["columns"] = ("campo","valor")
        self.tree_det.heading("campo", text="Campo")
        self.tree_det.heading("valor", text="Detalle")
        self.tree_det.column("campo", width=180, minwidth=100)
        self.tree_det.column("valor", width=480, minwidth=200)
        # Calcular días abierto
        try:
            from datetime import datetime as dt2
            d1 = dt2.strptime(row[0], "%Y-%m-%d")
            d2 = dt2.strptime(row[1], "%Y-%m-%d") if row[1] else dt2.now()
            dias = (d2 - d1).days
        except:
            dias = "—"
        campos = [
            ("Cliente", row[7]), ("Contacto", row[8] or "—"), ("Teléfono", row[9] or "—"),
            ("Equipo", row[10]), ("Ubicación", row[11] or "—"),
            ("Zona", row[12] or "—"), ("Lazo", row[13] or "—"), ("Nº Serie", row[14] or "—"),
            ("Prioridad", row[2]), ("Estado", row[4]),
            ("Fecha apertura", row[0]), ("Fecha cierre", row[1] or "Abierto"),
            ("Días abierto", str(dias)), ("Técnico asignado", row[5] or "—"),
            ("Descripción", row[3] or "—"), ("Notas", row[6] or "—"),
        ]
        for i,(campo,valor) in enumerate(campos):
            tag = "e" if i%2==0 else "o"
            self.tree_det.insert("","end", values=(campo,valor), tags=(tag,))
        self.tree_det.tag_configure("e", background=CARD_BG)
        self.tree_det.tag_configure("o", background="#1a2d42")
        estado = row[4]
        color = SUCCESS if estado=="Cerrado" else DANGER if row[2]=="Alta" else WARNING
        self.lbl_stats.config(
            text=f"Estado: {estado}  |  Prioridad: {row[2]}  |  Días: {dias}",
            fg=color)
        conn.close()

        # ── Detalle: Proyecto ────────────────────────────────────────────────
    def _detalle_proyecto(self):
        conn = get_conn()
        proy = conn.execute("""SELECT p.nombre, p.descripcion, p.fecha_inicio, p.fecha_fin,
                                      p.estado, p.notas, cl.nombre
                               FROM proyectos p JOIN clientes cl ON cl.id=p.cliente_id
                               WHERE p.id=?""", (self.seleccion_id,)).fetchone()
        if not proy:
            conn.close()
            return
        self.lbl_detalle.config(text=f"Proyecto: {proy[0]}  —  {proy[6]}")
        
        # SOLO 3 COLUMNAS: Eliminamos la columna "Notas"
        self.tree_det["columns"] = ("cotizacion","descripcion","total","completadas","pendientes","pausadas","avance")
        for col,head,w in [("cotizacion","Cotización",90), ("descripcion","Descripción",220),
                           ("total","Total",50), ("completadas","✓ Comp.",60),
                           ("pendientes","⏳ Pend.",60), ("pausadas","⏸ Paus.",60), ("avance","% Avance",70)]:
            self.tree_det.heading(col, text=head)
            self.tree_det.column(col, width=w, minwidth=40)
            
        cots = conn.execute("SELECT id,numero,COALESCE(descripcion,'') FROM cotizaciones WHERE proyecto_id=? ORDER BY numero",
                            (self.seleccion_id,)).fetchall()
        totales_acts = 0
        totales_comp = 0
        for i,c in enumerate(cots):
            acts = conn.execute("SELECT estado FROM actividades WHERE cotizacion_id=?", (c[0],)).fetchall()
            estados = [a[0] for a in acts]
            total = len(estados)
            comp = sum(1 for e in estados if e=="Completado")
            pend = sum(1 for e in estados if e=="Pendiente")
            paus = sum(1 for e in estados if e=="Pausado")
            avance = calcular_avance(estados)
            totales_acts += total
            totales_comp += comp
            color_tag = "cot_ok" if avance>=80 else "cot_mid" if avance>=40 else "cot_low"
            tag = "e" if i%2==0 else "o"
            self.tree_det.insert("","end",
                values=(c[1], c[2], total, comp, pend, paus, f"{avance:.0f}%"),
                tags=(tag, color_tag))
        self.tree_det.tag_configure("e", background=CARD_BG)
        self.tree_det.tag_configure("o", background="#1a2d42")
        self.tree_det.tag_configure("cot_ok", foreground=SUCCESS)
        self.tree_det.tag_configure("cot_mid", foreground=ACCENT2)
        self.tree_det.tag_configure("cot_low", foreground=DANGER)
        avance_total = (totales_comp/totales_acts*100) if totales_acts else 0
        self.lbl_stats.config(
            text=f"Proyecto: {proy[4]}  |  {len(cots)} cotizaciones  |  "
                 f"{totales_comp}/{totales_acts} actividades completadas  |  "
                 f"Avance general: {avance_total:.1f}%",
            fg=SUCCESS if avance_total>=80 else ACCENT2 if avance_total>=40 else WARNING)
        conn.close()

    # ── Exportar PDF ─────────────────────────────────────────────────────
    def exportar_pdf(self):
        if not HAS_REPORTLAB:
            messagebox.showerror("Error","Instala reportlab: pip install reportlab")
            return
        if not self.seleccion_id:
            messagebox.showwarning("Aviso","Selecciona un registro primero.")
            return
        tipo = self.tipo_actual.get()
        from tkinter import filedialog
        nombre_default = f"Historial_{tipo}_{self.seleccion_id}_{date.today().isoformat()}.pdf"
        filepath = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF","*.pdf")],
            initialfile=nombre_default)
        if not filepath:
            return
        try:
            if tipo == "Cliente":
                self._pdf_cliente(filepath)
            elif tipo == "Servicio":
                self._pdf_intervencion(filepath)
            elif tipo == "Correctivo":
                self._pdf_correctivo(filepath)
            elif tipo == "Proyecto":
                self._pdf_proyecto(filepath)
            messagebox.showinfo("PDF generado", f"Guardado en:\n{filepath}")
            try:
                os.startfile(filepath)
            except:
                try:
                    import subprocess
                    subprocess.Popen(["xdg-open", filepath])
                except:
                    pass
        except Exception as e:
            messagebox.showerror("Error al generar PDF", str(e))

    # ── PDF helpers ───────────────────────────────────────────────────────
    def _pdf_estilos(self):
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from reportlab.lib import colors
        styles = getSampleStyleSheet()
        titulo = ParagraphStyle("FT_titulo", parent=styles["Heading1"],
                                fontSize=20, textColor=colors.HexColor("#e85d04"),
                                fontName="Courier-Bold", spaceAfter=2)
        sub    = ParagraphStyle("FT_sub", parent=styles["Normal"],
                                fontSize=9, textColor=colors.HexColor("#666666"), spaceAfter=8)
        sec    = ParagraphStyle("FT_sec", parent=styles["Heading2"],
                                fontSize=12, textColor=colors.HexColor("#e85d04"),
                                fontName="Courier-Bold", spaceBefore=14, spaceAfter=4)
        body   = ParagraphStyle("FT_body", parent=styles["Normal"], fontSize=8, leading=12)
        footer = ParagraphStyle("FT_footer", parent=styles["Normal"], fontSize=7,
                                textColor=colors.HexColor("#999999"), alignment=TA_CENTER)
        return styles, titulo, sub, sec, body, footer

    def _pdf_header(self, story, titulo_txt, subtitulo_txt, titulo_style, sub_style):
        from reportlab.platypus import Paragraph, Spacer, HRFlowable
        story.append(Paragraph("🔥 FireTrace", titulo_style))
        story.append(Paragraph(titulo_txt, titulo_style))
        story.append(Paragraph(subtitulo_txt, sub_style))
        story.append(HRFlowable(width="100%", thickness=2, color=__import__('reportlab.lib.colors', fromlist=['colors']).colors.HexColor("#e85d04")))
        story.append(Spacer(1, 0.3*__import__('reportlab.lib.units', fromlist=['cm']).cm))

    def _build_table(self, data, col_widths, header_row=True):
        from reportlab.platypus import Table, TableStyle
        from reportlab.lib import colors
        t = Table(data, colWidths=col_widths, repeatRows=1 if header_row else 0)
        style = [
            ("FONTSIZE", (0,0), (-1,-1), 7),
            ("FONTNAME", (0,0), (-1,0), "Courier-Bold"),
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e85d04")),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.HexColor("#fff8f6"), colors.white]),
            ("GRID", (0,0), (-1,-1), 0.3, colors.HexColor("#cccccc")),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("PADDING", (0,0), (-1,-1), 3),
            ("WORDWRAP", (0,0), (-1,-1), True),
        ]
        t.setStyle(__import__('reportlab.platypus', fromlist=['TableStyle']).TableStyle(style))
        return t

    def _pdf_cliente(self, filepath):
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import cm
        from reportlab.lib import colors
        styles, ts, ss, sec, body, footer = self._pdf_estilos()
        doc = SimpleDocTemplate(filepath, pagesize=A4,
                                rightMargin=2*cm, leftMargin=2*cm,
                                topMargin=2*cm, bottomMargin=2*cm)
        story = []
        conn = get_conn()
        cl = conn.execute("SELECT nombre,contacto,telefono,email,direccion FROM clientes WHERE id=?",
                          (self.seleccion_id,)).fetchone()
        desde = self.desde_var.get().strip()
        hasta = self.hasta_var.get().strip()

        story.append(Paragraph("🔥 FIRETRACE", ts))
        story.append(Paragraph("Historial de Cliente", ss))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#e85d04")))
        story.append(Spacer(1, 0.3*cm))

        # Info cliente
        story.append(Paragraph("DATOS DEL CLIENTE", sec))
        info = Table([
            ["Cliente:", cl[0], "Contacto:", cl[1] or "—"],
            ["Teléfono:", cl[2] or "—", "Email:", cl[3] or "—"],
            ["Dirección:", cl[4] or "—", "Período:", f"{desde or '...'} al {hasta or '...'}"],
        ], colWidths=[2.5*cm,7*cm,2.5*cm,5*cm])
        info.setStyle(TableStyle([
            ("FONTSIZE",(0,0),(-1,-1),8),
            ("FONTNAME",(0,0),(0,-1),"Courier-Bold"),
            ("FONTNAME",(2,0),(2,-1),"Courier-Bold"),
            ("TEXTCOLOR",(0,0),(0,-1),colors.HexColor("#e85d04")),
            ("TEXTCOLOR",(2,0),(2,-1),colors.HexColor("#e85d04")),
            ("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#dddddd")),
            ("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.HexColor("#fff8f6"),colors.white]),
            ("PADDING",(0,0),(-1,-1),4),
        ]))
        story.append(info)
        story.append(Spacer(1,0.4*cm))

        # Equipos
        equipos = conn.execute("""SELECT tipo,marca,modelo,numero_serie,ubicacion,zona,lazo,estado
                                   FROM equipos WHERE cliente_id=? ORDER BY tipo""",
                               (self.seleccion_id,)).fetchall()
        story.append(Paragraph("EQUIPOS REGISTRADOS", sec))
        if equipos:
            eq_data = [["Tipo","Marca","Modelo","Serie","Ubicación","Zona","Lazo","Estado"]]
            for eq in equipos:
                eq_data.append([eq[0] or "",eq[1] or "",eq[2] or "",eq[3] or "",
                                 eq[4] or "",eq[5] or "",eq[6] or "",eq[7] or ""])
            story.append(self._build_table(eq_data, [2.5*cm,2*cm,2*cm,2.2*cm,2.5*cm,1.8*cm,1.5*cm,2*cm]))
        else:
            story.append(Paragraph("Sin equipos registrados.", body))
        story.append(Spacer(1,0.4*cm))

        # Intervenciones
        sql = """SELECT i.fecha, eq.tipo||' '||COALESCE(eq.modelo,'')||' ('||COALESCE(eq.ubicacion,'') ||')',
                        i.tipo, COALESCE(i.tipo_falla,'—'), COALESCE(i.accion_tomada,'—'),
                        COALESCE(i.materiales,'—'), COALESCE(i.tecnico,'—'),
                        COALESCE(i.tiempo_minutos,'—'), i.estado, COALESCE(i.observaciones,'')
                 FROM intervenciones i JOIN equipos eq ON eq.id=i.equipo_id
                 WHERE i.cliente_id=?"""
        params = [self.seleccion_id]
        if desde: sql += " AND i.fecha>=?"; params.append(desde)
        if hasta: sql += " AND i.fecha<=?"; params.append(hasta)
        sql += " ORDER BY i.fecha"
        invs = conn.execute(sql, params).fetchall()
        story.append(Paragraph(f"INTERVENCIONES ({len(invs)} registros)", sec))
        if invs:
            inv_data = [["Fecha","Equipo","Tipo","Falla","Acción","Mat.","Técnico","Min","Estado"]]
            for r in invs:
                inv_data.append([r[0],r[1][:30],r[2],r[3],r[4][:40],r[5][:20],r[6],str(r[7]),r[8]])
            story.append(self._build_table(inv_data, [1.7*cm,3.2*cm,1.8*cm,2*cm,4*cm,2*cm,2*cm,0.8*cm,1.5*cm]))
        else:
            story.append(Paragraph("Sin intervenciones en el período seleccionado.", body))

        story.append(Spacer(1,1*cm))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc")))
        story.append(Paragraph(f"Generado por FireTrace — {datetime.now().strftime('%Y-%m-%d %H:%M')}", footer))
        conn.close()
        doc.build(story)

    def _pdf_intervencion(self, filepath):
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import cm
        from reportlab.lib import colors
        styles, ts, ss, sec, body, footer = self._pdf_estilos()
        doc = SimpleDocTemplate(filepath, pagesize=A4,
                                rightMargin=2*cm, leftMargin=2*cm,
                                topMargin=2*cm, bottomMargin=2*cm)
        story = []
        conn = get_conn()
        row = conn.execute("""
            SELECT i.fecha, i.tipo, i.tipo_falla, i.descripcion_falla,
                   i.accion_tomada, i.materiales, i.tiempo_minutos, i.tecnico,
                   i.estado, i.observaciones,
                   cl.nombre, cl.contacto, cl.telefono,
                   eq.tipo||' '||COALESCE(eq.modelo,''),
                   eq.ubicacion, eq.zona, eq.lazo, eq.numero_serie, i.equipo_id
            FROM intervenciones i
            JOIN clientes cl ON cl.id=i.cliente_id
            JOIN equipos eq ON eq.id=i.equipo_id
            WHERE i.id=?""", (self.seleccion_id,)).fetchone()

        story.append(Paragraph("🔥 FIRETRACE", ts))
        story.append(Paragraph(f"Reporte de Servicio #{self.seleccion_id}", ss))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#e85d04")))
        story.append(Spacer(1, 0.3*cm))
        story.append(Paragraph("DATOS GENERALES", sec))
        data = [
            ["Cliente:", row[10], "Contacto:", row[11] or "—"],
            ["Teléfono:", row[12] or "—", "Fecha:", row[0]],
            ["Equipo:", row[13], "Serie:", row[17] or "—"],
            ["Ubicación:", row[14] or "—", "Zona:", row[15] or "—"],
            ["Lazo:", row[16] or "—", "Técnico:", row[7] or "—"],
            ["Tipo:", row[1], "Estado:", row[8]],
        ]
        t = Table(data, colWidths=[2.5*cm,7*cm,2.5*cm,5*cm])
        t.setStyle(TableStyle([
            ("FONTSIZE",(0,0),(-1,-1),8), ("FONTNAME",(0,0),(0,-1),"Courier-Bold"),
            ("FONTNAME",(2,0),(2,-1),"Courier-Bold"),
            ("TEXTCOLOR",(0,0),(0,-1),colors.HexColor("#e85d04")),
            ("TEXTCOLOR",(2,0),(2,-1),colors.HexColor("#e85d04")),
            ("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#dddddd")),
            ("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.HexColor("#fff8f6"),colors.white]),
            ("PADDING",(0,0),(-1,-1),4),
        ]))
        story.append(t)
        story.append(Spacer(1,0.4*cm))
        for sec_titulo, contenido in [
            ("TIPO DE FALLA", row[2] or "No especificada"),
            ("DESCRIPCIÓN DE LA FALLA", row[3] or "No especificada"),
            ("ACCIÓN TOMADA", row[4] or "No especificada"),
            ("MATERIALES UTILIZADOS", row[5] or "Ninguno"),
            ("OBSERVACIONES", row[9] or "Ninguna"),
        ]:
            story.append(Paragraph(sec_titulo, sec))
            story.append(Paragraph(contenido, body))
            story.append(Spacer(1,0.2*cm))
        story.append(Paragraph(f"Tiempo invertido: {row[6] or '—'} minutos", body))

        # Historial del equipo
        hist = conn.execute("""SELECT fecha, tipo, COALESCE(tipo_falla,'—'),
                                      SUBSTR(COALESCE(accion_tomada,''),1,50), tecnico, estado
                               FROM intervenciones WHERE equipo_id=? ORDER BY fecha DESC""",
                            (row[18],)).fetchall()
        story.append(Spacer(1,0.4*cm))
        story.append(Paragraph(f"HISTORIAL COMPLETO DEL EQUIPO ({len(hist)} intervenciones)", sec))
        if hist:
            h_data = [["Fecha","Tipo","Tipo Falla","Acción","Técnico","Estado"]]
            for h in hist:
                h_data.append([h[0],h[1],h[2],h[3][:40],h[4] or "—",h[5]])
            story.append(self._build_table(h_data, [1.8*cm,2*cm,2.5*cm,5.5*cm,2*cm,1.7*cm]))

        story.append(Spacer(1,1*cm))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc")))
        story.append(Paragraph(f"Generado por FireTrace — {datetime.now().strftime('%Y-%m-%d %H:%M')}", footer))
        conn.close()
        doc.build(story)

    def _pdf_correctivo(self, filepath):
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import cm
        from reportlab.lib import colors
        styles, ts, ss, sec, body, footer = self._pdf_estilos()
        doc = SimpleDocTemplate(filepath, pagesize=A4,
                                rightMargin=2*cm, leftMargin=2*cm,
                                topMargin=2*cm, bottomMargin=2*cm)
        story = []
        conn = get_conn()
        row = conn.execute("""
            SELECT c.fecha_apertura, c.fecha_cierre, c.prioridad, c.descripcion,
                   c.estado, c.tecnico_asignado, c.notas,
                   cl.nombre, cl.contacto, cl.telefono, cl.email,
                   eq.tipo||' '||COALESCE(eq.modelo,''), eq.ubicacion,
                   eq.zona, eq.lazo, eq.numero_serie
            FROM correctivos c
            JOIN clientes cl ON cl.id=c.cliente_id
            JOIN equipos eq ON eq.id=c.equipo_id
            WHERE c.id=?""", (self.seleccion_id,)).fetchone()

        try:
            from datetime import datetime as dt2
            d1 = dt2.strptime(row[0], "%Y-%m-%d")
            d2 = dt2.strptime(row[1], "%Y-%m-%d") if row[1] else dt2.now()
            dias = (d2 - d1).days
        except:
            dias = "—"

        story.append(Paragraph("🔥 FIRETRACE", ts))
        story.append(Paragraph(f"Reporte de Correctivo #{self.seleccion_id}", ss))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#e85d04")))
        story.append(Spacer(1, 0.3*cm))
        story.append(Paragraph("DATOS DEL CORRECTIVO", sec))
        data = [
            ["Cliente:", row[7], "Contacto:", row[8] or "—"],
            ["Teléfono:", row[9] or "—", "Email:", row[10] or "—"],
            ["Equipo:", row[11], "Serie:", row[15] or "—"],
            ["Ubicación:", row[12] or "—", "Zona:", row[13] or "—"],
            ["Lazo:", row[14] or "—", "Técnico:", row[5] or "—"],
            ["Prioridad:", row[2], "Estado:", row[4]],
            ["Fecha apertura:", row[0], "Fecha cierre:", row[1] or "Abierto"],
            ["Días abierto:", str(dias), "", ""],
        ]
        t = Table(data, colWidths=[2.5*cm,7*cm,2.5*cm,5*cm])
        t.setStyle(TableStyle([
            ("FONTSIZE",(0,0),(-1,-1),8), ("FONTNAME",(0,0),(0,-1),"Courier-Bold"),
            ("FONTNAME",(2,0),(2,-1),"Courier-Bold"),
            ("TEXTCOLOR",(0,0),(0,-1),colors.HexColor("#e85d04")),
            ("TEXTCOLOR",(2,0),(2,-1),colors.HexColor("#e85d04")),
            ("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#dddddd")),
            ("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.HexColor("#fff8f6"),colors.white]),
            ("PADDING",(0,0),(-1,-1),4),
        ]))
        story.append(t)
        story.append(Spacer(1,0.4*cm))
        story.append(Paragraph("DESCRIPCIÓN DEL PROBLEMA", sec))
        story.append(Paragraph(row[3] or "No especificada.", body))
        story.append(Paragraph("NOTAS ADICIONALES", sec))
        story.append(Paragraph(row[6] or "Ninguna.", body))
        story.append(Spacer(1,1*cm))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc")))
        story.append(Paragraph(f"Generado por FireTrace — {datetime.now().strftime('%Y-%m-%d %H:%M')}", footer))
        conn.close()
        doc.build(story)

    def _pdf_proyecto(self, filepath):
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import cm
        from reportlab.lib import colors
        styles, ts, ss, sec, body, footer = self._pdf_estilos()
        doc = SimpleDocTemplate(filepath, pagesize=A4,
                                rightMargin=1.5*cm, leftMargin=1.5*cm,
                                topMargin=2*cm, bottomMargin=2*cm)
        story = []
        conn = get_conn()
        proy = conn.execute("""SELECT p.nombre, p.descripcion, p.fecha_inicio, p.fecha_fin,
                                      p.estado, p.notas, cl.nombre
                               FROM proyectos p JOIN clientes cl ON cl.id=p.cliente_id
                               WHERE p.id=?""", (self.seleccion_id,)).fetchone()
        cots = conn.execute("SELECT id,numero,COALESCE(descripcion,'') FROM cotizaciones WHERE proyecto_id=? ORDER BY numero",
                            (self.seleccion_id,)).fetchall()

        story.append(Paragraph("🔥 FIRETRACE", ts))
        story.append(Paragraph(f"Estado de Proyecto: {proy[0]}", ss))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#e85d04")))
        story.append(Spacer(1, 0.3*cm))

        # Info proyecto
        story.append(Paragraph("DATOS DEL PROYECTO", sec))
        all_acts = []
        for c in cots:
            acts = conn.execute("SELECT estado FROM actividades WHERE cotizacion_id=?", (c[0],)).fetchall()
            all_acts.extend([a[0] for a in acts])
        avance_total = calcular_avance(all_acts)
        data = [
            ["Cliente:", proy[6], "Estado:", proy[4]],
            ["Nombre:", proy[0], "Avance total:", f"{avance_total:.1f}%"],
            ["Descripción:", proy[1] or "—", "Inicio:", proy[2] or "—"],
            ["Notas:", proy[5] or "—", "Fin:", proy[3] or "—"],
        ]
        t = Table(data, colWidths=[2.5*cm,8*cm,2.5*cm,4*cm])
        t.setStyle(TableStyle([
            ("FONTSIZE",(0,0),(-1,-1),8), ("FONTNAME",(0,0),(0,-1),"Courier-Bold"),
            ("FONTNAME",(2,0),(2,-1),"Courier-Bold"),
            ("TEXTCOLOR",(0,0),(0,-1),colors.HexColor("#e85d04")),
            ("TEXTCOLOR",(2,0),(2,-1),colors.HexColor("#e85d04")),
            ("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#dddddd")),
            ("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.HexColor("#fff8f6"),colors.white]),
            ("PADDING",(0,0),(-1,-1),4),
        ]))
        story.append(t)
        story.append(Spacer(1,0.4*cm))

        # Resumen de cotizaciones
        story.append(Paragraph("RESUMEN POR COTIZACIÓN", sec))
        res_data = [["Cotización","Descripción","Total","Completadas","Pendientes","Pausadas","% Avance"]]
        for c in cots:
            acts = conn.execute("SELECT estado FROM actividades WHERE cotizacion_id=?", (c[0],)).fetchall()
            estados = [a[0] for a in acts]
            comp = sum(1 for e in estados if e=="Completado")
            pend = sum(1 for e in estados if e=="Pendiente")
            paus = sum(1 for e in estados if e=="Pausado")
            avance = calcular_avance(estados)
            res_data.append([c[1], c[2][:35], len(estados), comp, pend, paus, f"{avance:.0f}%"])
        story.append(self._build_table(res_data, [2*cm,6*cm,1.5*cm,2*cm,2*cm,1.8*cm,2*cm]))
        story.append(Spacer(1,0.4*cm))

        # Detalle por cotización
        for c in cots:
            acts = conn.execute("""SELECT descripcion, COALESCE(estado,'—'),
                                          COALESCE(numero_reporte,'—')
                                   FROM actividades WHERE cotizacion_id=? ORDER BY orden,id""",
                                (c[0],)).fetchall()
            avance = calcular_avance([a[1] for a in acts])
            story.append(Paragraph(f"COTIZACIÓN {c[1]}  —  {c[2]}  —  Avance: {avance:.0f}%", sec))
            if acts:
                act_data = [["Actividad","Estado","Nº Reporte"]]
                for a in acts:
                    act_data.append([a[0][:90], a[1], a[2]])
                story.append(self._build_table(act_data, [12*cm,2.5*cm,3*cm]))
            else:
                story.append(Paragraph("Sin actividades.", body))
            story.append(Spacer(1,0.3*cm))

        story.append(Spacer(1,0.6*cm))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc")))
        story.append(Paragraph(f"Generado por FireTrace — {datetime.now().strftime('%Y-%m-%d %H:%M')}", footer))
        conn.close()
        doc.build(story)


# ─── ENTRY POINT ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = FireTraceApp()
    app.run()
