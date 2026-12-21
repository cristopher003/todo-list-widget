# Implementación de Notas en Tareas - TODO Widget

> **Nota:** este archivo describe el monolito antiguo `todo_widget.py`. La aplicación actual vive en el paquete `todo_widget/` (`python3 -m todo_widget`). El archivo raíz solo reexporta el arranque.

## Resumen

Se implementó la funcionalidad de **notas o descripción adjunta a cada tarea** en el widget de escritorio TODO Widget para Linux.

## Cambios Realizados

### 1. Modelo de Datos (`todo_widget.py`)

#### En la función `load_tasks()` (línea ~347):
Se agregó el campo `notes` con valor por defecto vacío para cada tarea existente:

```python
t.setdefault("notes", "")
```

#### En la función `on_add_task()` (línea ~1024):
Se agregó el campo `notes` al crear nuevas tareas:

```python
self.tasks.append({
    "text": text, "done": False,
    "priority": self.priority_combo.get_active_id() or "none",
    "due": self._parse_due(self.due_entry.get_text().strip()),
    "created": datetime.now().isoformat(),
    "completed_at": None,
    "folder": self.current_folder,
    "notes": "",  # <-- NUEVO CAMPO
})
```

### 2. Interfaz de Usuario (`todo_widget.py`)

#### Menú contextual de tarea (_show_task_menu):
Se añadió la opción "Notas..." al menú que aparece al hacer click derecho en una tarea:

```python
# Notas option
notes_item = Gtk.MenuItem(label="Notas...")
notes_item.connect("activate", self._edit_notes, index)
menu.append(notes_item)
```

#### Método `_edit_notes()` (líneas ~1178-1209):
Se implementó el método que abre un diálogo para editar notas:

```python
def _edit_notes(self, item, index):
    """Edit notes for a task via a simple dialog."""
    if index >= len(self.tasks):
        return

    task = self.tasks[index]
    current_notes = task.get("notes", "")

    dialog = Gtk.Dialog(
        title=f"Notas: {task['text'][:30]}{'...' if len(task['text']) > 30 else ''}",
        transient_for=self,
        flags=0,
    )
    dialog.add_buttons(
        Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
        Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
    )
    dialog.set_default_size(400, 300)

    textview = Gtk.TextView()
    textview.set_wrap_mode(Gtk.WrapMode.WORD)
    textbuffer = textview.get_buffer()
    textbuffer.set_text(current_notes, -1)

    box = dialog.get_content_area()
    box.add(Gtk.Label(label="Notas adicionales (opcional):"))
    box.add(textview)
    box.show_all()

    respuesta = dialog.run()
    if respuesta == Gtk.ResponseType.OK:
        start, end = textbuffer.get_bounds()
        new_notes = textbuffer.get_text(start, end, False).strip()
        task["notes"] = new_notes
        save_tasks(self.tasks)

    dialog.destroy()
```

### 3. Documentación (`README.md`)

Se actualizó la sección de **Tareas** para incluir la nueva funcionalidad:

```markdown
### Tareas

| Accion | Como |
|---|---|
| **Agregar tarea** | Escribe en el campo y presiona `Enter` |
| **Completar tarea** | Click en el checkbox |
| **Editar tarea** | Doble click en el texto o click derecho > Editar |
| **Eliminar tarea** | Click derecho > Eliminar |
| **Limpiar completadas** | Boton "Limpiar completadas" |
| **Notas de tarea** | Click derecho > Notas... (agregar o editar notas adicionales) |
```

## Persistencia

Las notas se almacenan en el archivo `~/.local/share/todo-widget/tasks.json` junto con los demás datos de las tareas. Cada tarea ahora tiene el formato:

```json
{
  "text": "Tarea de ejemplo",
  "done": false,
  "priority": "high",
  "due": "2025-06-15",
  "created": "2025-06-07T10:30:00",
  "completed_at": null,
  "folder": "General",
  "notes": "Esta es una nota adicional para la tarea"
}
```

## Compatibilidad

- Las tareas existentes reciben automáticamente el campo `notes` vacío al cargarse (`load_tasks` usa `setdefault`).
- No se requiere migración de datos.
- El widget funciona igual que antes para usuarios que no usen notas.

## Cómo Usar

1. **Agregar notas a una tarea**:
   - Crear o seleccionar una tarea
   - Hacer click derecho sobre la tarea
   - Seleccionar **Notas...**
   - Escribir las notas en el campo de texto
   - Click en **Guardar**

2. **Editar notas**:
   - Click derecho en la tarea > **Notas...**
   - Modificar el texto
   - Guardar o cancelar

3. **Eliminar notas**:
   - Abrir las notas de la tarea
   - Borrar todo el texto
   - Guardar (guardará una cadena vacía)

## Verificación

Para verificar que el código está correcto:

```bash
python3 -m py_compile todo_widget.py
```

Para ejecutar el widget:

```bash
python3 todo_widget.py
```

## Notas Técnicas

- El campo `notes` es una cadena de texto que puede contener múltiples líneas.
- El diálogo de notas usa `Gtk.TextView` con ajuste de línea automático (`Gtk.WrapMode.WORD`).
- El título del diálogo muestra los primeros 30 caracteres del texto de la tarea para contexto.
- Las notas se guardan automáticamente al presionar "Guardar" en el diálogo.