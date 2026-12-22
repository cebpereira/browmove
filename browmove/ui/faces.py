"""Fotos de perfil."""
import io
import math

import cairo
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, PangoCairo

from .. import avatar
from ..i18n import tr
from .common import message

SIZE = 256
COLORS = [("#1f5fd0", tr("Blue")), ("#1f9d55", tr("Green")), ("#f2b705", tr("Yellow")), ("#f26a1b", tr("Orange")),
          ("#d62839", tr("Red")), ("#d6408f", tr("Pink")), ("#7b2cbf", tr("Purple")), ("#5f6b73", tr("Gray"))]


def initials(name):
    words = name.split()
    return "".join(w[0] for w in words[:2]).upper()


def rgba(text):
    color = Gdk.RGBA()
    color.parse(text)
    return color


def draw_letters(text, color):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SIZE, SIZE)
    context = cairo.Context(surface)
    context.set_source_rgb(color.red, color.green, color.blue)
    context.paint()
    light = color.red * .299 + color.green * .587 + color.blue * .114 > .55
    context.set_source_rgb(*([.08] * 3 if light else [1] * 3))
    layout = PangoCairo.create_layout(context)
    font = Pango.FontDescription("Adwaita Sans, Cantarell, sans-serif Heavy")
    font.set_absolute_size((118 if len(text) > 1 else 160) * Pango.SCALE)
    layout.set_font_description(font)
    layout.set_text(text, -1)
    ink, _ = layout.get_pixel_extents()
    context.move_to((SIZE - ink.width) / 2 - ink.x, (SIZE - ink.height) / 2 - ink.y)
    PangoCairo.show_layout(context, layout)
    out = io.BytesIO()
    surface.write_to_png(out)
    return out.getvalue()


def crop_image(path):
    image = GdkPixbuf.Pixbuf.new_from_file(path).apply_embedded_orientation()
    side = min(image.get_width(), image.get_height())
    image = image.new_subpixbuf((image.get_width() - side) // 2, (image.get_height() - side) // 2, side, side)
    ok, data = image.scale_simple(SIZE, SIZE, GdkPixbuf.InterpType.BILINEAR).save_to_bufferv("png", [], [])
    if not ok:
        raise ValueError(tr("Could not convert this image."))
    return bytes(data)


class FaceEditor(Adw.Dialog):
    def __init__(self, window, profile, position):
        super().__init__(title=tr("Profile picture"), content_width=460)
        self.window, self.profile = window, profile
        self.color, self.image = rgba(COLORS[position % len(COLORS)][0]), None
        self.big = Adw.Avatar(size=128, valign=Gtk.Align.CENTER)
        self.small = Adw.Avatar(size=26, valign=Gtk.Align.END, tooltip_text=tr("Approximate size in the browser toolbar"))
        preview = Gtk.Box(spacing=16, halign=Gtk.Align.CENTER)
        preview.append(self.big)
        preview.append(self.small)

        self.letters = Adw.EntryRow(title=tr("Letters"), text=initials(profile.name), max_length=2)
        self.letters.connect("changed", lambda _: self.use_letters())
        group = Adw.PreferencesGroup()
        group.add(self.letters)

        swatches = Adw.WrapBox(child_spacing=10, line_spacing=10, align=0.5)
        first = None
        for index, (value, name) in enumerate(COLORS):
            button = Gtk.ToggleButton(tooltip_text=name, valign=Gtk.Align.CENTER, css_classes=["browmove-swatch", f"browmove-swatch-{index}"], group=first)
            first = first or button
            button.set_active(index == position % len(COLORS))
            button.connect("clicked", lambda _, v=value: self.use_color(rgba(v)))
            swatches.append(button)
        custom = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False), rgba=self.color, tooltip_text=tr("Another color"))
        custom.connect("notify::rgba", lambda b, _: self.use_color(b.get_rgba()))
        swatches.append(custom)

        pick = Gtk.Button(child=Adw.ButtonContent(label=tr("Choose image"), icon_name="image-x-generic-symbolic"),
                          halign=Gtk.Align.CENTER, css_classes=["pill"])
        pick.connect("clicked", self.on_pick)
        hint = Gtk.Label(label=tr("Or drag an image here. It is cropped at the center."), css_classes=["dim-label", "caption"], wrap=True)
        self.problem = Gtk.Label(css_classes=["error"], wrap=True, visible=False, justify=Gtk.Justification.CENTER)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=12, margin_bottom=24, margin_start=18, margin_end=18)
        for child in (preview, group, swatches, pick, hint, self.problem):
            box.append(child)
        if profile.texture:
            reset = Gtk.Button(label=tr("Go back to the browser icon"), css_classes=["flat"], halign=Gtk.Align.CENTER)
            reset.connect("clicked", lambda _: self.save(None))
            box.append(reset)
        drop = Gtk.DropTarget.new(Gio.File, Gdk.DragAction.COPY)
        drop.connect("drop", lambda _, file, *__: self.use_file(file))
        box.add_controller(drop)

        header = Adw.HeaderBar(show_end_title_buttons=False, title_widget=Adw.WindowTitle(title=profile.name, subtitle=profile.browser))
        cancel = Gtk.Button(label=tr("Cancel"))
        cancel.connect("clicked", lambda _: self.close())
        self.apply = Gtk.Button(label=tr("Use picture"), css_classes=["suggested-action"])
        self.apply.connect("clicked", lambda _: self.save(self.png))
        header.pack_start(cancel)
        header.pack_end(self.apply)
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(
            child=box, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True))
        view.add_top_bar(header)
        self.set_child(view)
        self.redraw()

    def use_letters(self):
        self.image = None
        self.redraw()

    def use_color(self, color):
        self.color = color
        self.use_letters()

    def use_file(self, file):
        try:
            self.image = crop_image(file.get_path())
        except (GLib.Error, ValueError, TypeError):
            self.complain(tr("Could not open this image. Use PNG, JPG or WebP."))
            return False
        self.redraw()
        return True

    def on_pick(self, _):
        images = Gtk.FileFilter(name=tr("Images"))
        images.add_pixbuf_formats()
        filters = Gio.ListStore(item_type=Gtk.FileFilter)
        filters.append(images)

        def chosen(dialog, result):
            try:
                self.use_file(dialog.open_finish(result))
            except GLib.Error:
                pass  # cancelado
        Gtk.FileDialog(title=tr("Choose image"), filters=filters).open(self.window, None, chosen)

    def redraw(self):
        text = self.letters.get_text().strip()
        self.png = self.image or draw_letters(text, self.color)
        texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(self.png))
        self.big.set_custom_image(texture)
        self.small.set_custom_image(texture)
        self.apply.set_sensitive(bool(self.image or text))
        self.problem.set_visible(False)

    def complain(self, text):
        self.problem.set_label(text)
        self.problem.set_visible(True)

    def save(self, png):
        try:
            avatar.set_avatar(self.profile.id, png)
        except (ValueError, KeyError, OSError) as error:
            self.complain(message(error))
            return
        self.close()
        self.window.reload()
        self.window.toast(tr("Picture saved. Open {browser} to see it.").format(browser=self.profile.browser) if png
                          else tr("The profile is back to the browser icon."))


class FacesPage(Gtk.ScrolledWindow):
    def __init__(self, window):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.window = window
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=30, margin_top=24, margin_bottom=36, margin_start=18, margin_end=18)
        self.set_child(Adw.Clamp(child=self.box, maximum_size=860))

    def fill(self, profiles):
        while child := self.box.get_first_child():
            self.box.remove(child)
        groups = {}
        for profile in profiles:
            groups.setdefault(profile.browser, []).append(profile)
        for browser, people in groups.items():
            running = people[0].running
            head = Gtk.Box(spacing=10)
            head.append(Gtk.Label(label=browser, css_classes=["title-3"]))
            head.append(Gtk.Label(label=tr("Close it to change the pictures") if running else "", valign=Gtk.Align.BASELINE_CENTER,
                                  css_classes=["warning", "caption"]))
            flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=8, row_spacing=8,
                               min_children_per_line=2, max_children_per_line=math.ceil(860 / 145))
            for position, profile in enumerate(people):
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
                card.append(profile.face(80))
                card.append(Gtk.Label(label=profile.name, ellipsize=Pango.EllipsizeMode.END, max_width_chars=14))
                button = Gtk.Button(child=card, css_classes=["flat", "browmove-person"], sensitive=not running and not profile.managed,
                                    tooltip_text=tr("The Google account controls this picture") if profile.managed else profile.name)
                button.connect("clicked", lambda _, p=profile, n=position: FaceEditor(self.window, p, n).present(self.window))
                flow.append(button)
            section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            section.append(head)
            section.append(flow)
            self.box.append(section)
