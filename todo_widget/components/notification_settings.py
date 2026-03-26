"""Global notification settings dialog."""

from gi.repository import Gtk

from ..constants import DEFAULT_NOTIFICATION_CONFIG


SOUND_OPTIONS = [
    ("dialog-information", "Información"),
    ("dialog-warning", "Advertencia"),
    ("alarm-clock-elapsed", "Alarma"),
    ("message-new-instant", "Mensaje"),
    ("complete", "Completado"),
]

THRESHOLD_OPTIONS = [
    (15, "15 minutos"),
    (30, "30 minutos"),
    (60, "1 hora"),
    (120, "2 horas"),
    (360, "6 horas"),
    (720, "12 horas"),
    (1440, "1 día"),
]


class NotificationSettingsDialog(Gtk.Dialog):
    def __init__(self, parent, config_store, on_save):
        super().__init__(
            title="Notificaciones",
            transient_for=parent,
            modal=True,
        )
        self._config = config_store
        self._on_save = on_save
        self.set_default_size(320, 480)
        self.add_button("Cerrar", Gtk.ResponseType.CLOSE)

        cfg = self._load_config()
        box = self.get_content_area()
        box.set_margin_start(16)
        box.set_margin_end(16)
        box.set_margin_top(12)
        box.set_margin_bottom(8)
        box.set_spacing(8)

        # Master switch
        self._master_switch = self._add_switch_row(
            box, "Activar notificaciones", cfg["enabled"],
        )

        box.pack_start(Gtk.Separator(), False, False, 4)

        # --- Upcoming tasks ---
        self._add_section_title(box, "Tareas próximas a vencer")
        self._upcoming_switch = self._add_switch_row(
            box, "Alertar antes del vencimiento", cfg["upcoming_enabled"],
        )

        # Threshold checkboxes
        thresholds_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        thresholds_box.set_margin_start(24)
        current_thresholds = set(cfg.get("upcoming_minutes", [60, 1440]))
        self._threshold_checks = {}
        for minutes, label in THRESHOLD_OPTIONS:
            cb = Gtk.CheckButton(label=label)
            cb.set_active(minutes in current_thresholds)
            thresholds_box.pack_start(cb, False, False, 0)
            self._threshold_checks[minutes] = cb
        box.pack_start(thresholds_box, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 4)

        # --- Periodic reminders ---
        self._add_section_title(box, "Recordatorios periódicos")
        self._periodic_switch = self._add_switch_row(
            box, "Resumen periódico de tareas", cfg["periodic_enabled"],
        )

        interval_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        interval_box.set_margin_start(24)
        interval_box.pack_start(Gtk.Label(label="Cada"), False, False, 0)
        self._interval_spin = Gtk.SpinButton.new_with_range(10, 480, 10)
        self._interval_spin.set_value(cfg["periodic_interval_minutes"])
        interval_box.pack_start(self._interval_spin, False, False, 0)
        interval_box.pack_start(Gtk.Label(label="minutos"), False, False, 0)
        box.pack_start(interval_box, False, False, 0)

        # Morning summary
        self._morning_switch = self._add_switch_row(
            box, "Resumen matutino", cfg["morning_enabled"],
        )
        morning_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        morning_box.set_margin_start(24)
        morning_box.pack_start(Gtk.Label(label="Hora:"), False, False, 0)
        self._morning_entry = Gtk.Entry()
        self._morning_entry.set_text(cfg.get("morning_time", "09:00"))
        self._morning_entry.set_max_length(5)
        self._morning_entry.set_width_chars(6)
        morning_box.pack_start(self._morning_entry, False, False, 0)
        box.pack_start(morning_box, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 4)

        # --- Sound ---
        self._add_section_title(box, "Sonido")
        self._sound_switch = self._add_switch_row(
            box, "Reproducir sonido", cfg["sound_enabled"],
        )
        sound_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        sound_box.set_margin_start(24)
        sound_box.pack_start(Gtk.Label(label="Sonido:"), False, False, 0)
        self._sound_combo = Gtk.ComboBoxText()
        current_sound = cfg.get("sound_name", "dialog-information")
        active_idx = 0
        for i, (sid, slabel) in enumerate(SOUND_OPTIONS):
            self._sound_combo.append_text(slabel)
            if sid == current_sound:
                active_idx = i
        self._sound_combo.set_active(active_idx)
        sound_box.pack_start(self._sound_combo, False, False, 0)

        preview_btn = Gtk.Button(label="▶")
        preview_btn.set_tooltip_text("Probar sonido")
        preview_btn.connect("clicked", self._on_preview_sound)
        sound_box.pack_start(preview_btn, False, False, 0)
        box.pack_start(sound_box, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 4)

        # --- Visual ---
        self._add_section_title(box, "Efectos visuales")
        self._visual_switch = self._add_switch_row(
            box, "Parpadeo en widget", cfg["visual_enabled"],
        )
        dur_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        dur_box.set_margin_start(24)
        dur_box.pack_start(Gtk.Label(label="Duración:"), False, False, 0)
        self._duration_spin = Gtk.SpinButton.new_with_range(1000, 10000, 500)
        self._duration_spin.set_value(cfg["visual_duration_ms"])
        dur_box.pack_start(self._duration_spin, False, False, 0)
        dur_box.pack_start(Gtk.Label(label="ms"), False, False, 0)
        box.pack_start(dur_box, False, False, 0)

        self.connect("response", self._on_response)
        self.show_all()

    def _load_config(self):
        stored = self._config.get("notifications", {})
        cfg = dict(DEFAULT_NOTIFICATION_CONFIG)
        cfg.update(stored)
        return cfg

    def _add_section_title(self, box, text):
        lbl = Gtk.Label(label=text, xalign=0)
        lbl.get_style_context().add_class("notif-section-title")
        box.pack_start(lbl, False, False, 2)

    def _add_switch_row(self, box, label_text, active):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl = Gtk.Label(label=label_text, xalign=0)
        lbl.get_style_context().add_class("notif-switch-label")
        row.pack_start(lbl, True, True, 0)
        switch = Gtk.Switch()
        switch.set_active(active)
        row.pack_end(switch, False, False, 0)
        box.pack_start(row, False, False, 0)
        return switch

    def _on_preview_sound(self, btn):
        from ..sound import play_sound
        idx = self._sound_combo.get_active()
        if 0 <= idx < len(SOUND_OPTIONS):
            play_sound(SOUND_OPTIONS[idx][0])

    def _on_response(self, dialog, response_id):
        self._save_config()
        self.destroy()

    def _save_config(self):
        thresholds = [
            mins for mins, cb in self._threshold_checks.items()
            if cb.get_active()
        ]
        idx = self._sound_combo.get_active()
        sound_name = SOUND_OPTIONS[idx][0] if 0 <= idx < len(SOUND_OPTIONS) else "dialog-information"

        cfg = {
            "enabled": self._master_switch.get_active(),
            "upcoming_enabled": self._upcoming_switch.get_active(),
            "upcoming_minutes": sorted(thresholds),
            "periodic_enabled": self._periodic_switch.get_active(),
            "periodic_interval_minutes": int(self._interval_spin.get_value()),
            "morning_enabled": self._morning_switch.get_active(),
            "morning_time": self._morning_entry.get_text().strip() or "09:00",
            "sound_enabled": self._sound_switch.get_active(),
            "sound_name": sound_name,
            "visual_enabled": self._visual_switch.get_active(),
            "visual_duration_ms": int(self._duration_spin.get_value()),
        }
        self._config.set("notifications", cfg)
        if self._on_save:
            self._on_save()
