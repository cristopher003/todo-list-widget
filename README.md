<p align="center">
  <img src="https://img.shields.io/badge/Python-3-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3" />
  <img src="https://img.shields.io/badge/GTK-3-7C3AED?style=for-the-badge&logo=gnome&logoColor=white" alt="GTK 3" />
  <img src="https://img.shields.io/badge/Linux-Desktop-FCC624?style=for-the-badge&logo=linux&logoColor=black" alt="Linux" />
  <img src="https://img.shields.io/badge/Local--first-JSON-0A7EA4?style=for-the-badge" alt="Local first" />
</p>

<h1 align="center">TODO Widget</h1>

<p align="center">
  <strong>Tu lista de tareas, siempre visible en el escritorio.</strong><br/>
  Un widget nativo para Linux pensado para enfocarte, no para distraerte.
</p>

<p align="center">
  <a href="#-vista-previa"><strong>Vista previa</strong></a> ·
  <a href="#-inicio-rápido"><strong>Inicio rápido</strong></a> ·
  <a href="#-funcionalidades"><strong>Funcionalidades</strong></a> ·
  <a href="#-atajos-de-teclado"><strong>Atajos</strong></a> ·
  <a href="#-instalación"><strong>Instalación</strong></a>
</p>

---

## Vista previa

<p align="center">
  <img src="docs/assets/todo-widget-flotante.png" alt="TODO Widget flotante sobre el escritorio Linux" width="720" />
</p>

<p align="center">
  <img src="docs/assets/todo-widget-tasks.png" alt="TODO Widget — lista de tareas, carpetas, prioridades y Pomodoro" width="360" />
  &nbsp;&nbsp;
  <img src="docs/assets/todo-widget-notes.png" alt="TODO Widget — panel de notas con búsqueda" width="360" />
</p>

<p align="center">
  <sub>Siempre encima · Carpetas y prioridades · Pomodoro · Bloc de notas</sub>
</p>

---

## ¿Por qué existe?

La mayoría de apps de tareas viven en el navegador o en una ventana más.  
**TODO Widget** se queda en tu escritorio: encima de todo, ligero, con Pomodoro, recordatorios y temas — sin cuenta, sin nube, sin ruido.

Ideal si trabajas en Linux y quieres un *second brain* mínimo, local y siempre a la vista.

---

## Destacados

| | | |
|:---:|:---:|:---:|
| **Siempre visible** | **Pomodoro** | **Vista Hoy** |
| Ventana flotante, encima de las apps | 25 / 5 / 15 con notificaciones | Filtra lo que vence hoy (`Ctrl+T`) |
| **Prioridades** | **Carpetas** | **Notas** |
| Alta · Media · Baja · Ninguna | Organiza por proyecto o contexto | Notas por tarea + bloc global |
| **Recordatorios** | **Búsqueda** | **7 temas** |
| Alertas del sistema y sonido | `Ctrl+F` en tareas y notas; archivos dentro del widget | Dracula, Nord, Catppuccin… |
| **Captura** | **Recorte y marcas** | **PNG local** |
| Oculta el widget y el FAB, luego captura | Editor con recorte, rectángulo, trazo y resaltado | Se guarda en `~/.local/share/todo-widget/screenshots/` |
| **Portapapeles** | **Texto e imagen** | **Historial privado** |
| Se vigila aunque el widget esté oculto | Buscar, fijar, copiar y borrar | `~/.local/share/todo-widget/clipboard/` |

---

## Funcionalidades

### Tareas

| Acción | Cómo |
|---|---|
| Agregar | Escribe y presiona `Enter` |
| Completar | Checkbox o `Espacio` |
| Editar | Doble click o click derecho → Editar |
| Eliminar | Click derecho → Eliminar, o `Supr` |
| Notas de tarea | Click derecho → Notas… |
| Recordatorio | Click derecho → Recordatorio |
| Limpiar completadas | Botón en la barra |

### Carpetas y vista Hoy

- **+ Carpeta** para crear · click para seleccionar · doble click para renombrar  
- Click derecho para eliminar (excepto *General*)  
- Carpeta **Hoy**: tareas con vencimiento de hoy  
- Atajo: `Ctrl+T`

### Prioridades y filtros

Al agregar una tarea, elige el color a la izquierda del campo:

| Color | Prioridad |
|---|---|
| Rojo | Alta |
| Naranja | Media |
| Verde | Baja |
| Gris | Sin prioridad |

Las tareas se ordenan solas (alta primero). Filtra con **Todas / Alta / Media / Baja**.

### Fechas de vencimiento

En el campo *Fecha:* acepta:

- `hoy` / `mañana`
- Día de la semana: `lunes`, `martes`…
- Fecha: `dd/mm` o `dd/mm/yyyy`

Las vencidas se marcan en rojo. También puedes asignar fecha desde el menú contextual.

### Pomodoro integrado

```
▶ Trabajo 25 min  →  ■ Descanso 5 min  →  cada 4 ciclos: descanso largo 15 min
```

Notificaciones del sistema al cerrar cada ciclo. También desde la bandeja: *Iniciar Pomodoro*.

### Notas

- **Detalle de la tarea**: click derecho → *Detalle de la tarea...* (texto corto en la propia tarea)  
- **Bloc de notas**: botón 📝 / `Ctrl+Shift+N` — libretas con título, pins, filtro y export Markdown  
- **Abrir en el bloc**: desde la tarea crea/abre una nota **ligada** (no mezcla el detalle corto)  
- Carpetas del bloc = mismas carpetas de tareas (+ General)  
  - Monitor ancho (≥1366px): split tareas \| notas  
  - Pantalla angosta: el bloc ocupa la ventana y se restaura al cerrar  

### Búsqueda de archivos

Se abre dentro del widget, agrandándolo como el bloc de notas. Indexa nombres y rutas de tu carpeta personal, omite directorios ocultos y carpetas pesadas como `node_modules`, y consulta el índice fuera del hilo GTK.

| Acción | Cómo |
|---|---|
| Abrir | Atajo global `Ctrl+Alt+Espacio` (sesión X11) · botón 🔍 · `Ctrl+Shift+F` · bandeja *Buscar archivos...* · `python3 -m todo_widget --search` |
| Elegir | Flechas o clic; la ruta aparece debajo de la lista |
| Abrir archivo | `Enter` o doble clic, con la aplicación predeterminada |
| Volver | `Esc` o **Volver**: restaura el tamaño anterior y las tareas |

### Captura de pantalla

Herramienta aparte del widget de 300 px. En sesión X11 lee la pantalla completa, abre un editor y guarda PNG. En Wayland/GNOME usa el portal de escritorio (`xdg-desktop-portal`); si GNOME pide autorización, el aviso lo indica y hay que aceptarla. Antes de disparar oculta el widget de tareas, el FAB y el editor anterior para que no salgan en la foto. Al terminar restaura el widget, trae el editor al frente y avisa si la captura quedó lista o si falló.

| Acción | Cómo |
|---|---|
| Abrir | Atajo global `Ctrl+Alt+S` (sesión X11) · botón 📷 · `Ctrl+Shift+S` · bandeja *Capturar pantalla...* · `python3 -m todo_widget --screenshot` |
| Recortar | Herramienta **Recortar**: arrastra un rectángulo |
| Marcar | **Rectángulo**, **Trazo** a mano alzada o **Resaltar** |
| Copiar | **Copiar** o `Ctrl+C` en el editor: copia la imagen visible, también después de recortar o marcar |
| Guardar | **Guardar PNG** (carpeta de capturas) o **Guardar como…** |
| Cerrar | `Esc` |

La captura y el guardado corren fuera del hilo GTK. `Ctrl+C` solo copia cuando el editor está enfocado. `Ctrl+Alt+Espacio` sigue abriendo la búsqueda de archivos.

### Historial del portapapeles

Panel dentro del widget. Vigila el portapapeles mientras la app está en marcha, también con el widget de tareas oculto o minimizado. Guarda texto e imágenes con un tope de 50 elementos no fijados. Los fijados no se recortan. El historial no se escribe en `tasks.json` ni en `notes.json`. Al ver una imagen el widget se agranda para la vista previa.

| Acción | Cómo |
|---|---|
| Abrir | Atajo global `Ctrl+Alt+V` (sesión X11) · botón 📋 · `Ctrl+Shift+H` · bandeja *Historial del portapapeles...* · `python3 -m todo_widget --clipboard` |
| Buscar | Escribe en el campo superior |
| Copiar de nuevo | `Enter`, doble clic o **Copiar** |
| Fijar | **Fijar** / **Quitar pin** |
| Borrar una entrada | **Borrar** en la fila, **Borrar** abajo o `Supr` |
| Vaciar | **Vaciar historial**: quita las no fijadas y conserva las fijadas |
| Volver | `Esc` o **Volver** |

Las imágenes se codifican y se escriben fuera del hilo GTK. La carpeta queda en modo `0700` y los archivos en `0600`. `Ctrl+Alt+Espacio` y `Ctrl+Alt+S` siguen abriendo la búsqueda y la captura.

### Temas

Cambia con el botón de tema en el encabezado. Se guarda solo.

| Tema | Estilo |
|---|---|
| **Dracula** | Oscuro con acentos púrpura *(default)* |
| **Nord** | Azules fríos |
| **Monokai** | Oscuro cálido |
| **Gruvbox** | Retro / tierra |
| **Solarized** | Oscuro azul |
| **Catppuccin** | Pasteles suaves |
| **Light** | Claro |

### Bandeja del sistema

Click derecho en el icono:

- Mostrar / Ocultar  
- Agregar tarea…  
- Buscar archivos…  
- Capturar pantalla…  
- Historial del portapapeles…  
- Iniciar Pomodoro  
- Salir  

### UX de escritorio

- Arrastra desde el encabezado **TODO** para mover  
- Redimensiona desde la esquina inferior derecha  
- Posición y tamaño se persisten  
- Barra de progreso: % completado, hechas hoy, vencidas  

---

## Atajos de teclado

| Atajo | Acción |
|---|---|
| `Ctrl+F` | Buscar tareas (o notas en el bloc) |
| `Ctrl+Shift+F` | Abrir búsqueda de archivos |
| `Ctrl+Alt+Espacio` | Búsqueda de archivos desde cualquier ventana (X11) |
| `Ctrl+Shift+S` | Capturar pantalla |
| `Ctrl+Alt+S` | Captura de pantalla desde cualquier ventana (X11) |
| `Ctrl+Shift+H` | Abrir historial del portapapeles |
| `Ctrl+Alt+V` | Historial del portapapeles desde cualquier ventana (X11) |
| `Ctrl+T` | Vista Hoy |
| `Ctrl+Shift+N` | Abrir / cerrar bloc de notas |
| `Ctrl+N` | Nueva nota *(en el bloc)* |
| `↑` / `↓` | Navegar notas *(en el bloc, fuera del editor)* |
| `Alt+N` | Enfocar campo de nueva tarea |
| `Espacio` | Completar / descompletar selección |
| `Supr` | Eliminar tarea o nota seleccionada |

---

## Inicio rápido

### Requisitos

- Python 3  
- GTK 3 (`python3-gi`, `gir1.2-gtk-3.0`)  
- AyatanaAppIndicator3 (`gir1.2-ayatanaappindicator3-0.1`)  

```bash
# Ubuntu / Debian
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
```

### Ejecutar

```bash
python3 todo_widget.py
# o
python3 -m todo_widget
```

---

## Instalación

### Sin clonar el repo *(recomendado)*

Un solo comando (descarga el `.deb` del Release, o el código en tarball si aún no hay Release):

```bash
curl -fsSL https://raw.githubusercontent.com/cristopher003/todo-list-widget/master/install-remote.sh | bash
```

Luego:

```bash
todo-widget
```

Desinstalar:

```bash
sudo apt remove todo-widget
```

### Paquete `.deb` (Ubuntu / Debian)

Si ya tienes el archivo:

```bash
sudo apt install ./todo-widget_1.1.2_all.deb
```

Para generarlo desde el código:

```bash
./build-deb.sh          # → dist/todo-widget_1.1.2_all.deb
./test-deb.sh           # valida el paquete (sin sudo)
sudo apt install ./dist/todo-widget_1.1.2_all.deb
```

Publicar en GitHub Releases el `.deb` hace que `install-remote.sh` lo instale solo.

### Desde el código (clon o carpeta)

```bash
chmod +x install.sh
./install.sh
```

O solo ejecutar:

```bash
python3 todo_widget.py
# o
python3 -m todo_widget
```

### Inicio automático

```bash
# Con paquete .deb instalado:
mkdir -p ~/.config/autostart
cp /usr/share/applications/todo-widget.desktop ~/.config/autostart/

# Desde el repo:
ln -s "$(pwd)/todo-widget.desktop" ~/.config/autostart/todo-widget.desktop
```

Quitar:

```bash
rm ~/.config/autostart/todo-widget.desktop
```

---

## Datos locales

Todo vive en tu máquina, en `~/.local/share/todo-widget/`:

| Archivo | Contenido |
|---|---|
| `tasks.json` | Tareas, prioridades, fechas, notas, recordatorios |
| `config.json` | Posición, tamaño, tema, carpetas |
| `notes.json` | Bloc de notas global |
| `screenshots/` | Capturas PNG editadas |

El índice de archivos vive en `~/.cache/todo-widget/file-index.sqlite`. No forma parte de las tareas ni de las notas.

Sin cuenta. Sin sync forzada. Tus datos, tu disco.

---

## Stack

```
Python 3  ·  GTK 3 (PyGObject)  ·  Ayatana AppIndicator  ·  JSON local
```

Arquitectura modular en `todo_widget/`:

```
todo_widget/
├── window.py              # Orquestación de la UI
├── models.py              # Task / Note
├── persistence.py         # Stores JSON
├── file_index.py          # Índice SQLite de nombres y rutas
├── search_window.py       # Panel de búsqueda de archivos
├── screenshot.py          # Captura X11/Wayland y edición de píxeles
├── screenshot_editor.py   # Editor de recorte y marcas
├── hotkey.py              # Atajo global X11
├── pomodoro.py            # Timer
├── notification_scheduler.py
├── themes.py
└── components/            # Header, listas, carpetas, notas…
```

---

## Tests

```bash
python3 -m pytest tests/
./test-deb.sh            # valida el .deb (estructura + imports)
```

---

<p align="center">
  Hecho para Linux · Enfoque local · Productividad sin fricción<br/>
  <sub>Si te sirve, deja una ⭐ — ayuda a que más gente lo encuentre.</sub>
</p>
