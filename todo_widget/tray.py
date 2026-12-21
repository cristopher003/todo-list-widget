"""System tray indicator."""

import gi
gi.require_version('AyatanaAppIndicator3', '0.1')
from gi.repository import Gtk
from gi.repository import AyatanaAppIndicator3 as AppIndicator3


class TrayIndicator:
    def __init__(
        self, widget, on_show=None, on_hide=None, on_search=None,
        on_screenshot=None, on_clipboard=None,
    ):
        self._widget = widget
        self._on_show = on_show
        self._on_hide = on_hide
        self._on_search = on_search
        self._on_screenshot = on_screenshot
        self._on_clipboard = on_clipboard
        self._indicator = AppIndicator3.Indicator.new(
            "todo-widget", "view-list-symbolic",
            AppIndicator3.IndicatorCategory.APPLICATION_STATUS,
        )
        self._indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self._build_menu()

    def _build_menu(self):
        menu = Gtk.Menu()
        for label, handler in [
            ("Mostrar / Ocultar", self._on_toggle),
            ("Agregar tarea...", self._on_focus_add),
            ("Buscar archivos...", self._on_search_files),
            ("Capturar pantalla...", self._on_screenshot_item),
            ("Historial del portapapeles...", self._on_clipboard_item),
        ]:
            item = Gtk.MenuItem(label=label)
            item.connect("activate", handler)
            menu.append(item)

        menu.append(Gtk.SeparatorMenuItem())
        item_pomo = Gtk.MenuItem(label="Iniciar Pomodoro")
        item_pomo.connect("activate", self._on_pomo)
        menu.append(item_pomo)

        menu.append(Gtk.SeparatorMenuItem())
        item_quit = Gtk.MenuItem(label="Salir")
        item_quit.connect("activate", lambda _: Gtk.main_quit())
        menu.append(item_quit)

        menu.show_all()
        self._indicator.set_menu(menu)

    def _show(self):
        if self._on_show:
            self._on_show()
        else:
            self._widget.show_all()

    def _hide(self):
        if self._on_hide:
            self._on_hide()
        else:
            self._widget.hide()

    def _on_toggle(self, item):
        if self._widget.get_visible():
            self._hide()
        else:
            self._show()

    def _on_focus_add(self, item):
        if not self._widget.get_visible():
            self._show()
        self._widget.focus_entry()

    def _on_pomo(self, item):
        if not self._widget.get_visible():
            self._show()
        self._widget.start_pomodoro()

    def _on_search_files(self, item):
        if self._on_search:
            self._on_search()
        elif hasattr(self._widget, "open_file_search"):
            self._widget.open_file_search()

    def _on_screenshot_item(self, item):
        if self._on_screenshot:
            self._on_screenshot()
        elif hasattr(self._widget, "open_screenshot"):
            self._widget.open_screenshot()

    def _on_clipboard_item(self, item):
        if self._on_clipboard:
            self._on_clipboard()
        elif hasattr(self._widget, "open_clipboard"):
            self._widget.open_clipboard()
