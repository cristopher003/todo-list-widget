# TODO Widget

Widget de escritorio para Linux que muestra una lista de tareas siempre visible en la pantalla, orientado a productividad.

## Requisitos

- Python 3
- GTK 3 (`python3-gi`, `gir1.2-gtk-3.0`)
- AyatanaAppIndicator3 (`gir1.2-ayatanaappindicator3-0.1`)

En Ubuntu/Debian:

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
```

## Iniciar

```bash
python3 todo_widget.py
```

## Funcionalidades

### Tareas

| Accion | Como |
|---|---|
| **Agregar tarea** | Escribe en el campo y presiona `Enter` |
| **Completar tarea** | Click en el checkbox |
| **Editar tarea** | Doble click en el texto o click derecho > Editar |
| **Eliminar tarea** | Click derecho > Eliminar |
| **Limpiar completadas** | Boton "Limpiar completadas" |
| **Notas de tarea** | Click derecho > Notas... (agregar o editar notas adicionales) |

### Carpetas

Organiza tus tareas en carpetas:

- Click en **+ Carpeta** para crear una nueva
- Click en el nombre de la carpeta para seleccionarla
- Doble click en el nombre para renombrar
- Click derecho en la carpeta para eliminarla
- La carpeta "General" no se puede eliminar

### Prioridades

Al agregar una tarea, selecciona la prioridad con el selector de color a la izquierda del campo de texto:

- **Rojo** - Alta
- **Naranja** - Media
- **Verde** - Baja
- **Gris** - Sin prioridad

Las tareas se ordenan automaticamente por prioridad (alta primero).
Tambien puedes cambiar la prioridad con click derecho > Prioridad.

### Filtros

Usa los botones de filtro (Todas / Alta / Media / Baja) para ver solo tareas de cierta prioridad.

### Fechas de vencimiento

Al agregar una tarea, escribe la fecha en el campo "Fecha:". Formatos aceptados:

- `hoy` / `mañana`
- Dia de la semana: `lunes`, `martes`, etc.
- Fecha: `dd/mm` o `dd/mm/yyyy`

Las tareas vencidas se muestran en rojo. Tambien puedes asignar fecha con click derecho.

### Pomodoro

Timer integrado con la tecnica Pomodoro:

- **25 min** de trabajo enfocado
- **5 min** de descanso (15 min cada 4 ciclos)
- Click en ▶ para iniciar, ■ para detener
- Notificaciones del sistema al terminar cada ciclo

### Barra de progreso

Muestra el porcentaje de tareas completadas y estadisticas:
- Total completadas
- Completadas hoy
- Tareas vencidas

### Temas de color

Click en el boton 🎨 en el encabezado para cambiar el tema. Temas disponibles:

| Tema | Descripcion |
|---|---|
| **Dracula** | Oscuro con acentos purpura (por defecto) |
| **Nord** | Tonos azules frios |
| **Monokai** | Oscuro con acentos calidos |
| **Gruvbox** | Retro con tonos tierra |
| **Solarized** | Oscuro con base azul |
| **Catppuccin** | Pasteles suaves oscuros |
| **Light** | Tema claro |

El tema seleccionado se guarda automaticamente.

### Redimensionar

Arrastra desde la esquina inferior derecha (◢) para cambiar el tamaño del widget.

### Mover el widget

Arrastra desde el encabezado "TODO" para moverlo. La posicion se guarda automaticamente.

### Bandeja del sistema

Click derecho en el icono de la bandeja:

- **Mostrar / Ocultar** - alterna visibilidad
- **Agregar tarea...** - muestra el widget y enfoca el campo de texto
- **Iniciar Pomodoro** - inicia un ciclo de trabajo
- **Salir** - cierra la aplicacion

## Distribuir a otro equipo

### Opcion 1: Script instalador (recomendado)

Copia toda la carpeta del proyecto y ejecuta:

```bash
chmod +x install.sh
./install.sh
```

Esto instala las dependencias, copia el widget y crea un acceso directo en el menu de aplicaciones.

### Opcion 2: Ejecutable con PyInstaller

Genera un binario standalone:

```bash
pip3 install pyinstaller
chmod +x build.sh
./build.sh
```

El ejecutable se genera en `dist/todo-widget`. Tu compañero aun necesita las librerias GTK del sistema:

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
```

> **Nota:** PyInstaller empaqueta Python pero no las librerias nativas de GTK, por lo que siempre se necesitan los paquetes del sistema.

### Opcion 3: Copiar directo

Si tu compañero ya tiene Python 3 y las dependencias GTK instaladas, solo necesita el archivo `todo_widget.py`:

```bash
python3 todo_widget.py
```

## Inicio automatico

```bash
ln -s "$(pwd)/todo-widget.desktop" ~/.config/autostart/todo-widget.desktop
```

Para desactivar:

```bash
rm ~/.config/autostart/todo-widget.desktop
```

## Archivos de datos

Los datos se guardan en `~/.local/share/todo-widget/`:

- `tasks.json` - lista de tareas con prioridades, fechas y estado
- `config.json` - posicion, tamaño, tema y carpetas del widget
