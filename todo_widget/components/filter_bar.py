"""Priority filter buttons."""

from gi.repository import Gtk


FILTERS = [
    ("all", "Todas"),
    ("high", "\u25cf Alta"),
    ("medium", "\u25cf Media"),
    ("low", "\u25cf Baja"),
]


class FilterBar(Gtk.Box):
    def __init__(self, on_filter_change):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.set_margin_bottom(2)
        self._on_change = on_filter_change
        self._buttons = {}
        self._active = "all"

        for fid, label in FILTERS:
            btn = Gtk.Button(label=label)
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.get_style_context().add_class("small-btn")
            if fid != "all":
                btn.get_style_context().add_class(f"priority-{fid}")
            if fid == "all":
                btn.get_style_context().add_class("filter-active")
            btn.connect("clicked", self._on_click, fid)
            self.pack_start(btn, False, False, 0)
            self._buttons[fid] = btn

    def _on_click(self, btn, filter_id):
        self._active = filter_id
        for fid, fbtn in self._buttons.items():
            ctx = fbtn.get_style_context()
            if fid == filter_id:
                ctx.add_class("filter-active")
            else:
                ctx.remove_class("filter-active")
        self._on_change(filter_id)
