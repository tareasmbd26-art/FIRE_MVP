# 🔥 FireTrace — Sistema de Trazabilidad Técnica
### Sistemas de Detección Temprana de Incendios
---

## ¿Qué es esto?
Una aplicación de escritorio para PC, 100% offline, sin internet, sin servidor.
Registra clientes, equipos, intervenciones técnicas, correctivos y agenda.
Genera reportes PDF profesionales por cliente.

Los datos se guardan en un archivo `firetrace.db` en la misma carpeta. Ese archivo ES tu base de datos. Guárdalo como si fuera oro.

---

## INSTALACIÓN — Paso a paso (hazlo una sola vez)

### PASO 1 — Instalar Python
1. Ve a: https://www.python.org/downloads/
2. Descarga la versión más reciente (Python 3.11 o superior)
3. **IMPORTANTE**: Durante la instalación, marca la casilla **"Add Python to PATH"**
4. Instala normalmente

### PASO 2 — Copiar la carpeta FireTrace
Copia la carpeta `firetrace` (la que contiene este archivo) a donde quieras en tu PC.
Por ejemplo: `C:\Usuarios\TuNombre\FireTrace\`

### PASO 3 — Instalar dependencias
1. Abre la carpeta `firetrace`
2. Haz doble clic en `instalar.py`
   - Si no abre, click derecho → "Abrir con" → Python
3. Espera que termine. Verás "✓ Instalación completa."

### PASO 4 — Abrir la aplicación
- Haz doble clic en `firetrace.py`
- O click derecho → "Abrir con" → Python

**Listo.** La app abre directamente.

---

## CÓMO USAR

### Primer día:
1. Ve a **Clientes** → Agrega tus clientes con sus datos
2. En cada cliente, haz clic en **"📋 Ver Equipos"** → Agrega sus equipos
   - Para cada equipo: tipo, marca, modelo, serie, ubicación exacta, lazo, nodo
3. Ve a **Intervenciones** → Registra cualquier trabajo realizado
4. Ve a **Dashboard** → Verás el resumen de todo

### Flujo de trabajo diario:
1. **Agenda** → Revisa las visitas del día
2. **Correctivos** → Revisa pendientes de alta prioridad
3. Al terminar un trabajo → **Intervenciones** → Nueva Intervención
4. Si hay algo que no se resolvió → **Correctivos** → Nuevo Correctivo

### Para generar un reporte PDF:
1. Ve a **Clientes** → Selecciona el cliente → **"📄 Historial"**
2. Opcional: filtra por fechas (Desde / Hasta)
3. Haz clic en **"📄 Exportar PDF"**
4. Elige dónde guardarlo → El PDF se abre automáticamente

---

## MÓDULOS

| Módulo | Qué hace |
|--------|----------|
| Dashboard | KPIs: clientes, equipos, correctivos abiertos, fallas del mes |
| Clientes | Base de clientes con contactos |
| Equipos | Por cliente: detectores, centrales, lazos, nodos, rociadores |
| Intervenciones | Registro completo de cada trabajo: falla, acción, técnico, tiempo |
| Correctivos | Lista de pendientes con prioridad y seguimiento |
| Agenda | Visitas programadas con estado |
| Historial | Timeline por cliente o por equipo individual |
| PDF | Reporte técnico profesional por cliente y período |

---

## RESPALDA TUS DATOS

El archivo `firetrace.db` contiene TODO.
- Cópialo a un USB o Google Drive periódicamente
- Si alguna vez desinstalas y reinstalaas Python, basta con poner el mismo `.db` y todo vuelve

---

## SOLUCIÓN DE PROBLEMAS

**La app no abre al hacer doble clic:**
- Abre una terminal (cmd en Windows)
- Navega a la carpeta: `cd C:\ruta\a\firetrace`
- Ejecuta: `python firetrace.py`
- Lee el error que aparece

**No aparece el botón de exportar PDF:**
- Abre cmd y ejecuta: `pip install reportlab`
- Vuelve a abrir la app

**Perdí los datos:**
- Busca el archivo `firetrace.db` en la carpeta de la app
- Si no está, verifica si tienes una copia de respaldo

---

## TIPOS DE FALLA DISPONIBLES
- Falla eléctrica
- Falla de sensor
- Falla de comunicación
- Falla de software/firmware
- Daño físico
- Suciedad/obstrucción
- Falsa alarma recurrente
- Sin alimentación
- Batería agotada
- Corrosión
- Humedad/agua
- Falla de zona
- Otro

---
*FireTrace v1.0 — Uso personal — 100% offline*
