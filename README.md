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
| Alertas del sistema y sonido | `Ctrl+F` en tareas y notas | Dracula, Nord, Catppuccin… |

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

- **Por tarea**: contexto extra sin ensuciar el título  
- **Bloc de notas**: panel lateral (`Ctrl+Shift+N`) con búsqueda propia  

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
| `Ctrl+F` | Buscar tareas |
| `Ctrl+T` | Vista Hoy |
| `Ctrl+Shift+N` | Panel de notas |
| `Alt+N` | Enfocar campo de nueva tarea |
| `Espacio` | Completar / descompletar selección |
| `Supr` | Eliminar tarea seleccionada |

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
sudo apt install ./todo-widget_1.0.0_all.deb
```

Para generarlo desde el código:

```bash
./build-deb.sh          # → dist/todo-widget_1.0.0_all.deb
./test-deb.sh           # valida el paquete (sin sudo)
sudo apt install ./dist/todo-widget_1.0.0_all.deb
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
