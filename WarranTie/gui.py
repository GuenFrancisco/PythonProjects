import json
import math
import os
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont
from datetime import datetime, timedelta

from PIL import Image, ImageTk, ImageDraw, ImageFilter, ImageChops, ImageOps

import claims
import purchases
import reports
from claims import CLAIM_STATUSES, RESOLUTION_TYPES
from helpers import (
    WarrantyError, pretty_date, parse_purchase_date, parse_positive_integer
)

BG = SURFACE = RAISED = FIELD = BORDER = STRIPE = "#000000"
ACCENT = ACCENT_BRIGHT = ACCENT_DIM = ACCENT_TINT = ON_ACCENT = "#000000"
TEXT = MUTED = FAINT = SAGE = BRICK = ERROR_FG = DANGER_TINT = "#000000"
AMBER = BLUE = "#000000"
HERO = ("#000000", "#000000", "#000000")
GLOW = ()
THEME = "dark"
STATUS_COLORS = {}

THEMES = {
    "dark": dict(
        BG="#07060F", SURFACE="#12102A", RAISED="#1B1838", FIELD="#0D0B20",
        BORDER="#2B2752", STRIPE="#161331", ACCENT="#8B5CF6",
        ACCENT_BRIGHT="#B79CFF", ACCENT_DIM="#5B46A8", ACCENT_TINT="#241D4D",
        ON_ACCENT="#FFFFFF", TEXT="#F4F2FF", MUTED="#9B96C2", FAINT="#615C8C",
        SAGE="#9BE26B", BRICK="#F0707E", ERROR_FG="#FF8E9B",
        DANGER_TINT="#2E1523", AMBER="#F7B84B", BLUE="#86A8FF",
        HERO=("#6D3BF0", "#C13BE0", "#3B82F6"),
        GLOW=(
            ("ellipse", (0.74, -0.30, 1.20, 0.50), "#7C3AED", 200, 70),
            ("ellipse", (0.88, -0.25, 1.30, 0.35), "#EC4899", 150, 60),
            ("ellipse", (0.60, -0.40, 0.92, 0.18), "#2563EB", 170, 60),
            ("beam", ((0.97, -0.05), (0.55, 1.0), (0.78, 1.0)),
             "#22D3EE", 55, 28),
            ("beam", ((0.99, -0.05), (0.80, 1.0), (0.97, 1.0)),
             "#A78BFA", 70, 24),
            ("beam", ((0.93, -0.05), (0.38, 0.95), (0.52, 1.0)),
             "#EC4899", 40, 30),
        )),
    "light": dict(
        BG="#F8F7FD", SURFACE="#FFFFFF", RAISED="#ECE8FA", FIELD="#F3F0FC",
        BORDER="#CFC9EA", STRIPE="#F1EEFB", ACCENT="#7C4DFF",
        ACCENT_BRIGHT="#5B2FE3", ACCENT_DIM="#B3A4F2", ACCENT_TINT="#E9E1FF",
        ON_ACCENT="#FFFFFF", TEXT="#120E2B", MUTED="#4F4A75", FAINT="#7C779E",
        SAGE="#1E8556", BRICK="#C93A54", ERROR_FG="#B8304A",
        DANGER_TINT="#FDECF0", AMBER="#B86E00", BLUE="#2F5BC9",
        HERO=("#7B5CF5", "#B05CE8", "#4F8DF0"),
        GLOW=(
            ("ellipse", (0.74, -0.30, 1.20, 0.50), "#C4B5FD", 210, 70),
            ("ellipse", (0.88, -0.25, 1.30, 0.35), "#F9A8D4", 170, 60),
            ("ellipse", (0.60, -0.40, 0.92, 0.18), "#9CCBFF", 190, 60),
            ("ellipse", (0.95, 0.10, 1.30, 0.60), "#FFC9A8", 120, 60),
            ("beam", ((0.97, -0.05), (0.55, 1.0), (0.78, 1.0)),
             "#E9D5FF", 110, 28),
            ("beam", ((0.99, -0.05), (0.80, 1.0), (0.97, 1.0)),
             "#BFDBFE", 90, 24),
        )),
}

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "warrantie_settings.json")
SHOW_WELCOME = True
TOPBAR_H = 84
CARD_RADIUS = 22
SS = 4


def apply_theme(name):
    spec = THEMES[name]
    globals().update(spec)
    globals()["THEME"] = name
    STATUS_COLORS.clear()
    STATUS_COLORS.update({
        "Pending": spec["AMBER"], "Approved": spec["SAGE"],
        "Completed": spec["BLUE"], "Rejected": spec["BRICK"],
        "ACTIVE": spec["SAGE"], "EXPIRED": spec["BRICK"],
    })


def load_theme():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as handle:
            name = json.load(handle).get("theme")
        return name if name in THEMES else "dark"
    except (OSError, ValueError, AttributeError):
        return "dark"


def save_theme(name):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as handle:
            json.dump({"theme": name}, handle)
    except OSError:
        pass


apply_theme("dark")

SERIF = "TkDefaultFont"
SANS = "TkDefaultFont"
SERIF_SCALE = 1.0
SANS_SHRINK = 0


def pick_fonts(root):
    global SERIF, SANS, SERIF_SCALE, SANS_SHRINK
    available = set(tkfont.families(root))
    serif_choices = ("Cormorant Garamond", "Cormorant Garamond Medium",
                     "Cormorant", "Georgia", "Palatino Linotype", "Cambria",
                     "Times New Roman", "DejaVu Serif")
    sans_choices = ("Montserrat", "Lato", "Segoe UI", "SF Pro Text",
                    "Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans")
    SERIF = next((f for f in serif_choices if f in available), "TkDefaultFont")
    SANS = next((f for f in sans_choices if f in available), "TkDefaultFont")
    SERIF_SCALE = 1.2 if SERIF.startswith("Cormorant") else 1.0
    SANS_SHRINK = 1 if SANS.startswith("Montserrat") else 0


def font(size=10, weight="normal", serif=False):
    if serif:
        return (SERIF, round(size * SERIF_SCALE), weight)
    if SANS_SHRINK and size <= 12:
        size = max(8, size - SANS_SHRINK)
    return (SANS, size, weight)


def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def mix(color_a, color_b, amount):
    a, b = rgb(color_a), rgb(color_b)
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * amount)
                                   for x, y in zip(a, b))


def short(text, limit):
    text = str(text)
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def days_text(days_left):
    if days_left > 1:
        return f"{days_left} days left"
    if days_left == 1:
        return "1 day left"
    if days_left == 0:
        return "ends today"
    return f"expired {abs(days_left)} days ago"


def pointer_inside(widget):
    try:
        x, y = widget.winfo_pointerxy()
        found = widget.winfo_containing(x, y)
    except (tk.TclError, KeyError):
        return False
    while found is not None:
        if found is widget:
            return True
        found = found.master
    return False


def bind_tree(widget, sequence, func):
    widget.bind(sequence, func, add="+")
    for child in widget.winfo_children():
        bind_tree(child, sequence, func)


def set_bg(widget, color):
    try:
        widget.configure(bg=color)
    except tk.TclError:
        pass
    for child in widget.winfo_children():
        set_bg(child, color)


def make_clickable(widget, command):
    def set_cursor(w):
        try:
            w.configure(cursor="hand2")
        except tk.TclError:
            pass
        for child in w.winfo_children():
            set_cursor(child)

    set_cursor(widget)
    bind_tree(widget, "<Button-1>", lambda event: command())


def hover_row(row, normal, hover):
    bind_tree(row, "<Enter>", lambda event: set_bg(row, hover))
    bind_tree(row, "<Leave>", lambda event: None if pointer_inside(row)
              else set_bg(row, normal))


_mask_cache = {}


def shape_mask(w, h, radius, inset=0):
    radius = max(0, min(radius, w / 2, h / 2) - inset)
    key = (w, h, round(radius * 2), inset)
    if key not in _mask_cache:
        if len(_mask_cache) > 400:
            _mask_cache.clear()
        big = Image.new("L", (w * SS, h * SS), 0)
        ImageDraw.Draw(big).rounded_rectangle(
            (inset * SS, inset * SS, (w - inset) * SS - 1,
             (h - inset) * SS - 1), radius=int(radius * SS), fill=255)
        _mask_cache[key] = big.resize((w, h), Image.Resampling.LANCZOS)
    return _mask_cache[key]


def shape_over(back, radius, fill=None, outline=None, alpha=1.0):
    w, h = back.size
    out = back.copy()
    outer = shape_mask(w, h, radius)
    if fill is not None:
        mask = outer if alpha >= 1 else outer.point(lambda v: int(v * alpha))
        out.paste(rgb(fill), mask=mask)
    if outline is not None:
        ring = ImageChops.subtract(outer, shape_mask(w, h, radius, 1))
        out.paste(rgb(outline), mask=ring)
    return out


def crop_image(image, x, y, w, h, fallback):
    out = Image.new("RGB", (w, h), rgb(fallback))
    left, top = max(x, 0), max(y, 0)
    right, bottom = min(x + w, image.width), min(y + h, image.height)
    if right > left and bottom > top:
        out.paste(image.crop((left, top, right, bottom)),
                  (left - x, top - y))
    return out


def crop_behind(widget, x, y, w, h):
    node = widget
    try:
        while node is not None:
            if hasattr(node, "scene_crop"):
                return node.scene_crop(x, y, w, h)
            solid = getattr(node, "solid", None)
            if solid:
                return Image.new("RGB", (w, h), rgb(solid))
            x += node.winfo_x()
            y += node.winfo_y()
            node = node.master
    except tk.TclError:
        pass
    return Image.new("RGB", (w, h), rgb(BG))


def gradient_image(w, h, stops):
    horizontal = Image.linear_gradient("L").transpose(
        Image.Transpose.ROTATE_90).resize((w, h))
    vertical = Image.linear_gradient("L").resize((w, h))
    diagonal = ImageChops.add(horizontal, vertical, scale=2)
    return ImageOps.colorize(diagonal, black=stops[0], mid=stops[1],
                             white=stops[2])


def build_base(width=960, height=540):
    plain = Image.new("RGB", (width, height), rgb(BG))
    glow = plain.copy()
    for kind, coords, color, alpha, blur in GLOW:
        mask = Image.new("L", (width, height), 0)
        draw = ImageDraw.Draw(mask)
        if kind == "ellipse":
            x0, y0, x1, y1 = coords
            draw.ellipse((x0 * width, y0 * height, x1 * width, y1 * height),
                         fill=alpha)
        else:
            draw.polygon([(px * width, py * height) for px, py in coords],
                         fill=alpha)
        mask = mask.filter(ImageFilter.GaussianBlur(blur))
        glow = Image.composite(Image.new("RGB", (width, height), rgb(color)),
                               glow, mask)
    ramp = Image.linear_gradient("L").transpose(
        Image.Transpose.ROTATE_90).resize((width, height))
    ramp = ramp.point(lambda v: max(0, min(255, int((v - 115) * 255 / 64))))
    return Image.composite(glow, plain, ramp)


class Scene:
    def __init__(self, size):
        self.listeners = []
        self.size = size
        self.base = build_base()
        self.image = self.base.resize(size, Image.Resampling.BILINEAR)

    def rebuild(self):
        self.base = build_base()
        self.resize(self.size)

    def resize(self, size):
        self.size = size
        self.image = self.base.resize(size, Image.Resampling.BILINEAR)
        for listener in list(self.listeners):
            try:
                listener()
            except tk.TclError:
                pass

    def crop(self, x, y, w, h):
        return crop_image(self.image, x, y, w, h, BG)


def scene_of(widget):
    try:
        return getattr(widget.winfo_toplevel(), "scene", None)
    except tk.TclError:
        return None


class Repainter:
    def start_repaint(self, widget):
        self._widget = widget
        self._pending = None
        self._scene = scene_of(widget)
        if self._scene is not None:
            self._scene.listeners.append(self.schedule)
        widget.bind("<Map>", lambda event: self.schedule(), add="+")
        widget.bind("<Destroy>", self._gone, add="+")

    def schedule(self, event=None):
        if self._pending is None:
            try:
                self._pending = self._widget.after_idle(self._run)
            except tk.TclError:
                self._pending = None

    def _gone(self, event):
        if event.widget is not self._widget:
            return
        if self._scene is not None and self.schedule in self._scene.listeners:
            self._scene.listeners.remove(self.schedule)

    def _run(self):
        self._pending = None
        try:
            self.repaint()
        except tk.TclError:
            pass

    def repaint(self):
        pass


class Air(tk.Frame, Repainter):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, bg=BG, **kwargs)
        self.layer = tk.Label(self, bd=0, highlightthickness=0, bg=BG)
        self.layer.place(x=0, y=0, relwidth=1, relheight=1)
        self.layer.lower()
        self.photo = None
        self.start_repaint(self)
        self.bind("<Configure>", self.schedule, add="+")

    def repaint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 2 or h < 2:
            return
        image = crop_behind(self.master, self.winfo_x(), self.winfo_y(), w, h)
        self.photo = ImageTk.PhotoImage(image)
        self.layer.configure(image=self.photo)


class Surface(tk.Canvas, Repainter):
    def __init__(self, parent, width, height):
        super().__init__(parent, width=width, height=height, bd=0,
                         highlightthickness=0, bg=BG)
        self.req_w = width
        self.req_h = height
        self.photo = None
        self.start_repaint(self)
        self.bind("<Configure>", self.schedule, add="+")

    def size_now(self):
        w, h = self.winfo_width(), self.winfo_height()
        return (w if w > 2 else self.req_w), (h if h > 2 else self.req_h)

    def back(self, w, h):
        return crop_behind(self.master, self.winfo_x(), self.winfo_y(), w, h)


_corner_cache = {}


def corner_masks(radius):
    if radius not in _corner_cache:
        big = radius * SS
        inside = Image.new("L", (big, big), 0)
        ImageDraw.Draw(inside).ellipse((0, 0, 2 * big - 1, 2 * big - 1),
                                       fill=255)
        edge = Image.new("L", (big, big), 0)
        ImageDraw.Draw(edge).ellipse((0, 0, 2 * big - 1, 2 * big - 1),
                                     outline=255, width=SS)
        size = (radius, radius)
        inside = inside.resize(size, Image.Resampling.LANCZOS)
        edge = edge.resize(size, Image.Resampling.LANCZOS)
        flips = (None, Image.Transpose.FLIP_LEFT_RIGHT,
                 Image.Transpose.FLIP_TOP_BOTTOM, Image.Transpose.ROTATE_180)
        _corner_cache[radius] = [
            (inside, edge) if f is None
            else (inside.transpose(f), edge.transpose(f)) for f in flips]
    return _corner_cache[radius]


class Corners(Repainter):
    SPOTS = ({"relx": 0, "rely": 0, "anchor": "nw"},
             {"relx": 1, "rely": 0, "anchor": "ne"},
             {"relx": 0, "rely": 1, "anchor": "sw"},
             {"relx": 1, "rely": 1, "anchor": "se"})

    def __init__(self, box, radius=CARD_RADIUS, border=None):
        self.box = box
        self.radius = radius
        self.border = border or BORDER
        self.photos = [None] * 4
        self.labels = []
        for spot in self.SPOTS:
            piece = tk.Label(box.master, bd=0, highlightthickness=0,
                             padx=0, pady=0)
            piece.place(in_=box, bordermode="outside", **spot)
            self.labels.append(piece)
        self.start_repaint(box)
        box.bind("<Configure>", self.schedule, add="+")

    def set_border(self, color):
        self.border = color
        self.schedule()

    def _gone(self, event):
        if event.widget is not self.box:
            return
        super()._gone(event)
        for piece in self.labels:
            try:
                piece.destroy()
            except tk.TclError:
                pass

    def repaint(self):
        box, r = self.box, self.radius
        w, h = box.winfo_width(), box.winfo_height()
        if w < 2 * r or h < 2 * r:
            return
        x, y = box.winfo_x(), box.winfo_y()
        spots = ((x, y), (x + w - r, y), (x, y + h - r), (x + w - r, y + h - r))
        fill, border = rgb(box.cget("bg")), rgb(self.border)
        for i, ((sx, sy), (inside, edge)) in enumerate(
                zip(spots, corner_masks(r))):
            tile = crop_behind(box.master, sx, sy, r, r)
            tile.paste(fill, mask=inside)
            tile.paste(border, mask=edge)
            self.photos[i] = ImageTk.PhotoImage(tile)
            self.labels[i].configure(image=self.photos[i])


def card(parent, radius=CARD_RADIUS, fill=None, border=None, **kwargs):
    fill = fill or SURFACE
    box = tk.Frame(parent, bg=fill, highlightthickness=1,
                   highlightbackground=border or BORDER, **kwargs)
    box.solid = fill
    box.round = Corners(box, radius, border)
    return box


def body(box, padx=22, pady=18):
    inner = tk.Frame(box, bg=box.cget("bg"), padx=padx, pady=pady)
    inner.pack(fill="both", expand=True)
    return inner


def label(parent, text, size=10, weight="normal", fg=None, bg=None,
          serif=False, **kwargs):
    return tk.Label(parent, text=text, font=font(size, weight, serif),
                    fg=fg or TEXT, bg=bg or parent.cget("bg"), **kwargs)


def hairline(parent, color=None):
    return tk.Frame(parent, bg=color or BORDER, height=1)


def section_title(parent, text, bg=None):
    return label(parent, text.upper(), 8, "bold", MUTED, bg)


class Field(tk.Frame):
    def __init__(self, parent, caption, bg=None):
        bg = bg or SURFACE
        super().__init__(parent, bg=bg)
        self.solid = bg
        label(self, caption.upper(), 8, "bold", MUTED, bg).pack(anchor="w")
        self.var = tk.StringVar()
        self.wrap = tk.Frame(self, bg=FIELD, highlightthickness=1,
                             highlightbackground=BORDER)
        self.wrap.pack(fill="x", pady=(5, 0))
        self.entry = tk.Entry(
            self.wrap, textvariable=self.var, font=font(11), bg=FIELD,
            fg=TEXT, insertbackground=ACCENT_BRIGHT, relief="flat",
            highlightthickness=0, selectbackground=ACCENT_DIM,
            selectforeground=TEXT)
        self.entry.pack(fill="x", padx=14, pady=8)
        self.round = Corners(self.wrap, 14)
        self.entry.bind("<FocusIn>", lambda event: self._focus(True))
        self.entry.bind("<FocusOut>", lambda event: self._focus(False))

    def _focus(self, on):
        color = ACCENT if on else BORDER
        self.wrap.configure(highlightbackground=color)
        self.round.set_border(color)

    def get(self):
        return self.var.get()

    def set(self, value):
        self.var.set(value)

    def clear(self):
        self.var.set("")

    def focus_field(self):
        self.entry.focus_set()


def make_text(parent, height=5):
    wrap = tk.Frame(parent, bg=FIELD, highlightthickness=1,
                    highlightbackground=BORDER)
    text = tk.Text(wrap, height=height, font=font(11), bg=FIELD, fg=TEXT,
                   insertbackground=ACCENT_BRIGHT, relief="flat", wrap="word",
                   padx=8, pady=6, highlightthickness=0,
                   selectbackground=ACCENT_DIM, selectforeground=TEXT)
    text.pack(fill="both", expand=True, padx=8, pady=6)
    wrap.round = Corners(wrap, 14)

    def focus(on):
        color = ACCENT if on else BORDER
        wrap.configure(highlightbackground=color)
        wrap.round.set_border(color)

    text.bind("<FocusIn>", lambda event: focus(True))
    text.bind("<FocusOut>", lambda event: focus(False))
    text.pack_outer = wrap.pack
    text.pack = lambda *args, **kwargs: wrap.pack(*args, **kwargs)
    text.grid = lambda *args, **kwargs: wrap.grid(*args, **kwargs)
    return text


def style_ttk(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Treeview", background=SURFACE, fieldbackground=SURFACE,
                    foreground=TEXT, rowheight=44, borderwidth=0,
                    relief="flat", font=font(10))
    style.configure("Treeview.Heading", background=SURFACE,
                    foreground=ACCENT_BRIGHT, relief="flat", borderwidth=0,
                    font=font(8, "bold"), padding=(10, 12))
    style.map("Treeview", background=[("selected", ACCENT_TINT)],
              foreground=[("selected", ACCENT_BRIGHT)])
    style.map("Treeview.Heading", background=[("active", SURFACE)])
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.configure("Vertical.TScrollbar", background=BORDER,
                    troughcolor=SURFACE, bordercolor=SURFACE,
                    arrowcolor=MUTED, lightcolor=BORDER, darkcolor=BORDER,
                    relief="flat", gripcount=0)
    style.map("Vertical.TScrollbar", background=[("active", ACCENT_DIM)])


def make_tree(parent, columns):
    box = card(parent)
    inner = tk.Frame(box, bg=SURFACE)
    inner.pack(fill="both", expand=True, padx=12, pady=12)
    tree = ttk.Treeview(inner, columns=[c[0] for c in columns],
                        show="headings", selectmode="browse")
    for column_id, title, width, anchor in columns:
        tree.heading(column_id, text=title.upper(), anchor=anchor)
        tree.column(column_id, width=width, minwidth=50, anchor=anchor,
                    stretch=True)
    scrollbar = ttk.Scrollbar(inner, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    tree.pack(side="left", fill="both", expand=True)
    for tag, color in STATUS_COLORS.items():
        tree.tag_configure(tag, foreground=color)
    tree.tag_configure("even", background=SURFACE)
    tree.tag_configure("odd", background=STRIPE)
    return box, tree


def button_palette(kind, hover, enabled, selected=False):
    if not enabled:
        return None, 1.0, BORDER, FAINT
    if kind == "primary":
        return (ACCENT_BRIGHT if hover else ACCENT), 1.0, None, ON_ACCENT
    if kind == "ghost":
        return ((ACCENT_TINT if hover else None), 1.0,
                (ACCENT if hover else ACCENT_DIM), ACCENT_BRIGHT)
    if kind == "danger":
        return (DANGER_TINT if hover else None), 1.0, BRICK, ERROR_FG
    if kind == "light":
        return ("#EDE7FF" if hover else "#FFFFFF"), 1.0, None, "#3A1E9E"
    if kind == "glass":
        return "#FFFFFF", (0.34 if hover else 0.2), "#E3D8FF", "#FFFFFF"
    if selected:
        return ACCENT_TINT, 1.0, ACCENT, ACCENT_BRIGHT
    return ((RAISED if hover else None), 1.0, BORDER,
            (TEXT if hover else MUTED))


class Button(Surface):
    def __init__(self, parent, text, command=None, kind="primary",
                 height=42, padx=26):
        self.pad = padx
        measure = tkfont.Font(font=font(10, "bold"))
        super().__init__(parent, measure.measure(text) + 2 * padx, height)
        self.measure = measure
        self.text = text
        self.action = command
        self.kind = kind
        self.enabled = True
        self.hover = False
        self.selected = False
        self.image_item = self.create_image(0, 0, anchor="nw")
        self.text_item = self.create_text(0, 0, text=text,
                                          font=font(10, "bold"))
        self.bind("<Enter>", lambda event: self._set_hover(True))
        self.bind("<Leave>", lambda event: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._clicked)
        self.schedule()

    def configure(self, cnf=None, **kwargs):
        if "text" in kwargs:
            self.text = kwargs.pop("text")
            self.req_w = self.measure.measure(self.text) + 2 * self.pad
            kwargs["width"] = self.req_w
            self.schedule()
        if cnf is None and not kwargs:
            return None
        return super().configure(cnf, **kwargs)

    config = configure

    def _set_hover(self, on):
        self.hover = on
        self.schedule()

    def _clicked(self, event):
        if not self.enabled or self.action is None:
            return
        if 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height():
            self.action()

    def enable(self, on=True):
        self.enabled = on
        self.hover = False
        self.schedule()

    def repaint(self):
        w, h = self.size_now()
        fill, alpha, outline, text_color = button_palette(
            self.kind, self.hover, self.enabled, self.selected)
        image = shape_over(self.back(w, h), h / 2, fill, outline, alpha)
        self.photo = ImageTk.PhotoImage(image)
        self.itemconfigure(self.image_item, image=self.photo)
        self.coords(self.text_item, w / 2, h / 2)
        self.itemconfigure(self.text_item, text=self.text, fill=text_color)
        super().configure(cursor="hand2" if self.enabled else "arrow")


class Chip(Button):
    def __init__(self, parent, text, command, selected=False):
        super().__init__(parent, text, command, "chip", height=36, padx=18)
        self.selected = selected

    def select(self, on):
        self.selected = on
        self.schedule()


class NavPill(Surface):
    def __init__(self, parent, names, command):
        measure = tkfont.Font(font=font(10, "bold"))
        self.names = list(names)
        self.widths = [measure.measure(n) + 46 for n in self.names]
        super().__init__(parent, sum(self.widths) + 12, 48)
        self.command = command
        self.active = None
        self.hover = None
        self.texts = []
        self.image_item = self.create_image(0, 0, anchor="nw")
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda event: self._hover(None))
        self.bind("<Button-1>", self._click)

    def index_at(self, x):
        left = 6
        for i, width in enumerate(self.widths):
            if left <= x < left + width:
                return i
            left += width
        return None

    def _motion(self, event):
        index = self.index_at(event.x)
        self.configure(cursor="hand2" if index is not None else "arrow")
        self._hover(index)

    def _hover(self, index):
        self.hover = index
        self._colors()

    def _click(self, event):
        index = self.index_at(event.x)
        if index is not None:
            self.command(self.names[index])

    def set_active(self, name):
        self.active = self.names.index(name)
        self.schedule()

    def _colors(self):
        for i, item in enumerate(self.texts):
            color = (ON_ACCENT if i == self.active
                     else TEXT if i == self.hover else MUTED)
            self.itemconfigure(item, fill=color)

    def repaint(self):
        w, h = self.size_now()
        image = shape_over(self.back(w, h), h / 2, SURFACE, BORDER, 0.92)
        if self.active is not None:
            left = 6 + sum(self.widths[:self.active])
            width = self.widths[self.active]
            image.paste(rgb(ACCENT), (left, 6),
                        mask=shape_mask(width, h - 12, (h - 12) / 2))
        self.photo = ImageTk.PhotoImage(image)
        self.itemconfigure(self.image_item, image=self.photo)
        for item in self.texts:
            self.delete(item)
        self.texts = []
        left = 6
        for name, width in zip(self.names, self.widths):
            self.texts.append(self.create_text(
                left + width / 2, h / 2, text=name, font=font(10, "bold")))
            left += width
        self._colors()


class SearchPill(Surface):
    PLACEHOLDER = "Search receipt #"

    def __init__(self, parent, app):
        super().__init__(parent, 250, 48)
        self.app = app
        self.focused = False
        self.placeholder_on = True
        self.image_item = self.create_image(0, 0, anchor="nw")
        self.ring = self.create_oval(20, 14, 31, 25, outline=MUTED, width=2)
        self.handle = self.create_line(30, 24, 35, 29, fill=MUTED, width=2,
                                       capstyle="round")
        self.entry = tk.Entry(self, font=font(10), bg=SURFACE, fg=MUTED,
                              insertbackground=ACCENT_BRIGHT, relief="flat",
                              highlightthickness=0,
                              selectbackground=ACCENT_DIM)
        self.create_window(46, 24, window=self.entry, anchor="w", width=190,
                           height=26)
        self.entry.insert(0, self.PLACEHOLDER)
        self.entry.bind("<FocusIn>", self._focus_in)
        self.entry.bind("<FocusOut>", self._focus_out)
        self.entry.bind("<Return>", self._search)

    def repaint(self):
        w, h = self.size_now()
        image = shape_over(self.back(w, h), h / 2, SURFACE,
                           ACCENT if self.focused else BORDER, 0.92)
        self.photo = ImageTk.PhotoImage(image)
        self.itemconfigure(self.image_item, image=self.photo)
        color = ACCENT_BRIGHT if self.focused else MUTED
        self.itemconfigure(self.ring, outline=color)
        self.itemconfigure(self.handle, fill=color)

    def _focus_in(self, event):
        if self.placeholder_on:
            self.entry.delete(0, "end")
            self.entry.configure(fg=TEXT)
            self.placeholder_on = False
        self.focused = True
        self.schedule()

    def _focus_out(self, event):
        if not self.entry.get().strip():
            self.entry.delete(0, "end")
            self.entry.insert(0, self.PLACEHOLDER)
            self.entry.configure(fg=MUTED)
            self.placeholder_on = True
        self.focused = False
        self.schedule()

    def _search(self, event):
        if self.placeholder_on:
            return
        receipt = self.entry.get().strip()
        self.entry.delete(0, "end")
        self.app.focus_set()
        self.app.open_search(receipt)


class ThemeToggle(Surface):
    def __init__(self, parent, command):
        super().__init__(parent, 96, 48)
        self.command = command
        self.image_item = self.create_image(0, 0, anchor="nw")
        self.configure(cursor="hand2")
        self.bind("<Button-1>", lambda event: self.command())

    def repaint(self):
        w, h = self.size_now()
        dark = THEME == "dark"
        image = shape_over(self.back(w, h), h / 2, SURFACE, BORDER, 0.92)
        layer = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        knob = h - 10
        left = 5 if dark else w - 5 - knob
        draw.ellipse((left * SS, 5 * SS, (left + knob) * SS,
                      (5 + knob) * SS), fill=rgb(ACCENT) + (255,))
        moon_x, sun_x, cy = 5 + knob / 2, w - 5 - knob / 2, h / 2
        circle = Image.new("L", layer.size, 0)
        ImageDraw.Draw(circle).ellipse(
            ((moon_x - 8) * SS, (cy - 8) * SS, (moon_x + 8) * SS,
             (cy + 8) * SS), fill=255)
        cut = Image.new("L", layer.size, 0)
        ImageDraw.Draw(cut).ellipse(
            ((moon_x + 0) * SS, (cy - 10.5) * SS, (moon_x + 14) * SS,
             (cy + 3.5) * SS), fill=255)
        moon = ImageChops.subtract(circle, cut)
        layer.paste(rgb(ON_ACCENT if dark else MUTED) + (255,), mask=moon)
        sun_color = rgb(MUTED if dark else ON_ACCENT) + (255,)
        draw.ellipse(((sun_x - 4.5) * SS, (cy - 4.5) * SS, (sun_x + 4.5) * SS,
                      (cy + 4.5) * SS), fill=sun_color)
        for step in range(8):
            angle = step * math.pi / 4
            dx, dy = math.cos(angle), math.sin(angle)
            draw.line(((sun_x + dx * 7.5) * SS, (cy + dy * 7.5) * SS,
                       (sun_x + dx * 10) * SS, (cy + dy * 10) * SS),
                      fill=sun_color, width=int(1.8 * SS))
        layer = layer.resize((w, h), Image.Resampling.LANCZOS)
        base = image.convert("RGBA")
        base.alpha_composite(layer)
        self.photo = ImageTk.PhotoImage(base.convert("RGB"))
        self.itemconfigure(self.image_item, image=self.photo)


STROKE = 0.85


def arc_points(cx, cy, r, a0, a1, steps=14):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
            for i in range(steps + 1)]


LETTERS = {
    "W": (6.0, [[(0.45, 0.45), (1.75, 6.55), (3.0, 2.5), (4.25, 6.55),
                 (5.55, 0.45)]]),
    "A": (5.4, [[(0.45, 6.55), (2.7, 0.45), (4.95, 6.55)],
                [(1.4, 4.6), (4.0, 4.6)]]),
    "R": (5.05, [[(0.45, 6.55), (0.45, 0.45), (2.9, 0.45)]
                 + arc_points(2.9, 2.3, 1.85, -90, 90) + [(1.85, 4.15)],
                 [(2.4, 4.15), (4.6, 6.55)]]),
    "N": (5.0, [[(0.45, 6.55), (0.45, 0.45), (4.55, 6.55), (4.55, 0.45)]]),
    "T": (5.0, [[(0.45, 0.45), (4.55, 0.45)],
                [(2.5, 1.85), (2.5, 5.6)]
                + arc_points(3.4, 5.6, 0.9, 180, 90) + [(3.9, 6.5)]]),
    "I": (0.86, [[(0.43, 0.45), (0.43, 2.9)], [(0.43, 4.3), (0.43, 6.55)]]),
    "E": (4.6, [[(4.15, 0.45), (1.4, 0.45)]
                + arc_points(1.4, 1.4, 0.95, -90, -180)
                + [(0.45, 5.6)] + arc_points(1.4, 5.6, 0.95, 180, 90)
                + [(4.15, 6.55)],
                [(1.7, 3.5), (3.3, 3.5)]]),
}

_wordmark_cache = {}


def wordmark(height, text="WARRANTIE", accent_from=6):
    key = (height, THEME)
    if key not in _wordmark_cache:
        unit = height / 7.0
        gap = 0.9
        units = sum(LETTERS[c][0] for c in text) + gap * (len(text) - 1)
        width = int(round(units * unit)) + 2
        big = Image.new("RGBA", (width * SS, height * SS), (0, 0, 0, 0))
        draw = ImageDraw.Draw(big)
        scale = unit * SS
        thick = max(2, int(round(STROKE * scale)))
        cap = thick / 2.0
        left = 0.0
        for i, char in enumerate(text):
            span, strokes = LETTERS[char]
            color = rgb(ACCENT_BRIGHT if i >= accent_from else TEXT) + (255,)
            for points in strokes:
                pts = [((left + px) * scale, py * scale) for px, py in points]
                draw.line(pts, fill=color, width=thick, joint="curve")
                for px, py in (pts[0], pts[-1]):
                    draw.ellipse((px - cap, py - cap, px + cap, py + cap),
                                 fill=color)
            left += span + gap
        _wordmark_cache[key] = big.resize((width, height),
                                          Image.Resampling.LANCZOS)
    return _wordmark_cache[key]


class Logo(Surface):
    CAPTION = "PRODUCT WARRANTY MANAGEMENT"

    def __init__(self, parent, scale=1.0, tagline=False):
        self.tagline = tagline
        self.ratio = scale
        self.mark_h = round(22 * scale)
        self.picture = wordmark(self.mark_h)
        self.caption_font = tkfont.Font(font=font(8, "bold"))
        self.caption_width = (
            sum(self.caption_font.measure(c) for c in self.CAPTION)
            + 2 * (len(self.CAPTION) - 1))
        width = self.picture.width + 4
        height = self.mark_h + 6
        if tagline:
            width = max(width, self.caption_width + 4)
            height = self.mark_h + round(30 * scale) + 22
        super().__init__(parent, width, height)
        self.image_item = self.create_image(0, 0, anchor="nw")

    def repaint(self):
        w, h = self.size_now()
        image = self.back(w, h).convert("RGBA")
        image.alpha_composite(self.picture,
                              ((w - self.picture.width) // 2 if self.tagline
                               else 2, 3))
        self.photo = ImageTk.PhotoImage(image.convert("RGB"))
        self.itemconfigure(self.image_item, image=self.photo)
        self.delete("txt")
        if not self.tagline:
            return
        y = self.mark_h + round(24 * self.ratio)
        x = (w - self.caption_width) / 2
        for char in self.CAPTION:
            self.create_text(x, y, text=char, anchor="w", fill=MUTED,
                             font=font(8, "bold"), tags="txt")
            x += self.caption_font.measure(char) + 2
        cx = w / 2 - 21
        dy = y + 24
        for color in (ACCENT_BRIGHT, HERO[1], HERO[2], "#22D3EE"):
            self.create_oval(cx, dy - 3, cx + 6, dy + 3, fill=color,
                             outline="", tags="txt")
            cx += 14


_decor_cache = {}


def decor_mask(w, h):
    key = (w, h)
    if key in _decor_cache:
        return _decor_cache[key]
    k = 2
    layer = Image.new("L", (w * k, h * k), 0)
    draw = ImageDraw.Draw(layer)
    cx, cy = w * 0.90 * k, -h * 0.08 * k
    for i in range(6):
        r = (w * 0.16 + i * w * 0.075) * k
        draw.ellipse((cx - r, cy - r, cx + r, cy + r),
                     outline=70 if i % 2 == 0 else 40, width=2)
    step = 30 * k
    for gx in range(int(w * 0.5 * k), w * k, step):
        for gy in range(int(h * 0.04 * k), int(h * 0.7 * k), step):
            draw.ellipse((gx - 1.5, gy - 1.5, gx + 1.5, gy + 1.5), fill=90)
    for fx, fy in ((0.62, 0.22), (0.78, 0.52), (0.93, 0.33), (0.70, 0.78)):
        x, y, a = fx * w * k, fy * h * k, 7 * k
        draw.line((x - a, y, x + a, y), fill=130, width=2)
        draw.line((x, y - a, x, y + a), fill=130, width=2)
    for off in (0, 0.06, 0.12):
        draw.line(((0.98 - off) * w * k, 0, (0.52 - off) * w * k, h * k),
                  fill=45, width=2)
    layer = layer.resize((w, h), Image.Resampling.LANCZOS)
    across = Image.linear_gradient("L").transpose(
        Image.Transpose.ROTATE_90).resize((w, h))
    across = across.point(lambda v: max(0, min(255, int((v - 100) * 255 / 110))))
    down = ImageOps.invert(Image.linear_gradient("L").resize((w, h)))
    down = down.point(lambda v: min(255, int(v * 1.3)))
    mask = ImageChops.multiply(layer, ImageChops.multiply(across, down))
    if len(_decor_cache) > 6:
        _decor_cache.clear()
    _decor_cache[key] = mask
    return mask


class Hero(tk.Canvas, Repainter):
    def __init__(self, parent, on_register, on_claim):
        super().__init__(parent, width=10, height=230, bd=0,
                         highlightthickness=0, bg=BG)
        self.gradient = None
        self.photo = None
        self.image_item = self.create_image(0, 0, anchor="nw")
        self.greeting = self.create_text(34, 44, anchor="w", fill="#FFFFFF",
                                         font=font(26, "normal", True))
        self.date = self.create_text(34, 88, anchor="w", fill="#EDE5FF",
                                     font=font(10))
        self.clock = self.create_text(0, 44, anchor="e", fill="#FFFFFF",
                                      font=font(20, "normal", True))
        self.first = Button(self, "+  Register purchase", on_register, "light")
        self.second = Button(self, "Submit claim", on_claim, "glass")
        self.first_item = self.create_window(34, 0, window=self.first,
                                             anchor="sw")
        self.second_item = self.create_window(
            34 + self.first.req_w + 12, 0, window=self.second, anchor="sw")
        self.start_repaint(self)
        self.bind("<Configure>", self.schedule, add="+")
        self.update_time()

    def scene_crop(self, x, y, w, h):
        if self.gradient is None:
            return Image.new("RGB", (w, h), rgb(HERO[0]))
        return crop_image(self.gradient, x, y, w, h, HERO[0])

    def update_time(self):
        now = datetime.now()
        part = ("morning" if now.hour < 12
                else "afternoon" if now.hour < 18 else "evening")
        self.itemconfigure(self.greeting, text=f"Good {part}")
        self.itemconfigure(self.date, text=now.strftime("%A, %d %B %Y"))
        self.itemconfigure(self.clock,
                           text=now.strftime("%I:%M:%S %p").lstrip("0"))

    def repaint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        gradient = gradient_image(w, h, HERO)
        light = Image.new("L", (w, h), 0)
        ImageDraw.Draw(light).ellipse(
            (w * 0.55, -h * 0.9, w * 1.15, h * 0.6), fill=95)
        light = light.filter(ImageFilter.GaussianBlur(40))
        gradient = Image.composite(Image.new("RGB", (w, h), (255, 255, 255)),
                                   gradient, light)
        self.gradient = gradient
        image = crop_behind(self.master, self.winfo_x(), self.winfo_y(), w, h)
        image.paste(gradient, mask=shape_mask(w, h, CARD_RADIUS))
        self.photo = ImageTk.PhotoImage(image)
        self.itemconfigure(self.image_item, image=self.photo)
        self.coords(self.clock, w - 34, 44)
        self.coords(self.first_item, 34, h - 32)
        self.coords(self.second_item, 34 + self.first.req_w + 12, h - 32)
        self.first.schedule()
        self.second.schedule()


class TopBar(Air):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.logo = Logo(self, 1.1)
        self.logo.pack(side="left", padx=(32, 30))
        self.nav = NavPill(self, App.PAGES, app.show)
        self.nav.pack(side="left")
        self.toggle = ThemeToggle(self, app.toggle_theme)
        self.toggle.pack(side="right", padx=(14, 32))
        self.search = SearchPill(self, app)
        self.search.pack(side="right")

    def set_active(self, name):
        self.nav.set_active(name)


class DashboardPage(Air):
    TABS = ("Needs review", "Ending soon", "Recent activity")
    ORDER = ("Pending", "Approved", "Completed", "Rejected")

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.tab = self.TABS[0]
        self.data = {name: [] for name in self.TABS}
        self.pipe_counts = {}
        self.legend = {}
        self.tile_values = {}
        self.tile_notes = {}

        for col in (0, 13):
            self.columnconfigure(col, minsize=30)
        for col in range(1, 13):
            self.columnconfigure(col, weight=1, uniform="dash")
        self.rowconfigure(0, minsize=10)
        self.rowconfigure(3, weight=1)
        self.rowconfigure(4, minsize=24)

        self.hero = Hero(self, self._go_register,
                         lambda: SubmitClaimDialog(app))
        self.hero.grid(row=1, column=1, columnspan=7, sticky="nsew",
                       padx=7, pady=7)

        box = card(self)
        box.grid(row=1, column=8, columnspan=5, sticky="nsew", padx=7, pady=7)
        inner = body(box, 24, 20)
        section_title(inner, "Claim pipeline", SURFACE).pack(anchor="w")
        self.pipe_bar = tk.Canvas(inner, height=16, bg=SURFACE,
                                  highlightthickness=0, width=10)
        self.pipe_bar.pack(fill="x", pady=(14, 12))
        self.pipe_item = self.pipe_bar.create_image(0, 0, anchor="nw")
        self.pipe_photo = None
        self.pipe_bar.bind("<Configure>", lambda event: self._draw_pipe_bar())
        for status in self.ORDER:
            self._legend_row(inner, status)

        for key, title, column in (("customers", "Customers", 1),
                                   ("purchases", "Purchases", 4),
                                   ("claims", "Claims", 7),
                                   ("awaiting", "Awaiting review", 10)):
            box = card(self)
            box.grid(row=2, column=column, columnspan=3, sticky="nsew",
                     padx=7, pady=7)
            inner = body(box, 22, 18)
            section_title(inner, title, SURFACE).pack(anchor="w")
            value = label(inner, "0", 30, "normal", ACCENT_BRIGHT, SURFACE,
                          serif=True)
            value.pack(anchor="w", pady=(4, 0))
            note = label(inner, " ", 9, "normal", MUTED, SURFACE)
            note.pack(anchor="w")
            self.tile_values[key] = value
            self.tile_notes[key] = note

        box = card(self)
        box.grid(row=3, column=1, columnspan=12, sticky="nsew", padx=7,
                 pady=7)
        inner = body(box, 22, 18)
        tabs = tk.Frame(inner, bg=SURFACE)
        tabs.pack(fill="x")
        self.chips = {}
        for name in self.TABS:
            chip = Chip(tabs, name, lambda n=name: self.set_tab(n),
                        selected=(name == self.tab))
            chip.pack(side="left", padx=(0, 8))
            self.chips[name] = chip
        hairline(inner).pack(fill="x", pady=(14, 0))
        self.rows = tk.Frame(inner, bg=SURFACE)
        self.rows.pack(fill="both", expand=True)

        self._tick()

    def _legend_row(self, parent, status):
        row = tk.Frame(parent, bg=SURFACE)
        row.pack(fill="x", pady=4)
        label(row, "●", 10, "normal", STATUS_COLORS[status], SURFACE).pack(
            side="left")
        label(row, "  " + status, 10, "normal", TEXT, SURFACE).pack(
            side="left")
        percent = label(row, "0%", 9, "normal", MUTED, SURFACE, width=5,
                        anchor="e")
        percent.pack(side="right")
        count = label(row, "0", 11, "bold", TEXT, SURFACE, width=4,
                      anchor="e")
        count.pack(side="right")
        make_clickable(row, lambda s=status: self.app.pages["Claims"]
                       .open_filter(s))
        self.legend[status] = (count, percent)

    def _go_register(self):
        self.app.show("Purchases")
        self.app.pages["Purchases"].open_form()

    def _draw_pipe_bar(self):
        w, h = self.pipe_bar.winfo_width(), 16
        if w < 20:
            return
        bar = Image.new("RGB", (w, h), rgb(RAISED))
        total = sum(self.pipe_counts.values())
        if total:
            draw = ImageDraw.Draw(bar)
            left = 0.0
            for status in self.ORDER:
                count = self.pipe_counts.get(status, 0)
                if not count:
                    continue
                right = left + w * count / total
                draw.rectangle((round(left), 0, round(right), h),
                               fill=rgb(STATUS_COLORS[status]))
                if right < w - 1:
                    draw.rectangle((round(right) - 1, 0, round(right) + 1, h),
                                   fill=rgb(SURFACE))
                left = right
        base = Image.new("RGB", (w, h), rgb(SURFACE))
        base.paste(bar, mask=shape_mask(w, h, h / 2))
        self.pipe_photo = ImageTk.PhotoImage(base)
        self.pipe_bar.itemconfigure(self.pipe_item, image=self.pipe_photo)

    def _tick(self):
        try:
            self.hero.update_time()
            self.after(1000, self._tick)
        except tk.TclError:
            pass

    def set_tab(self, name):
        self.tab = name
        for key, chip in self.chips.items():
            chip.select(key == name)
        self._render()

    def _row(self, main, sub, right, right_color, command):
        row = tk.Frame(self.rows, bg=SURFACE)
        row.pack(fill="x")
        inner = tk.Frame(row, bg=SURFACE, padx=6, pady=12)
        inner.pack(fill="x")
        label(inner, main, 10, "bold", TEXT, SURFACE).pack(side="left")
        label(inner, "   " + sub, 10, "normal", MUTED, SURFACE).pack(
            side="left")
        label(inner, right, 10, "bold", right_color, SURFACE).pack(
            side="right")
        hairline(self.rows).pack(fill="x")
        hover_row(row, SURFACE, RAISED)
        make_clickable(row, command)

    def _empty(self, text):
        label(self.rows, text, 10, "normal", MUTED, SURFACE).pack(
            anchor="w", padx=6, pady=20)

    def _render(self):
        for child in self.rows.winfo_children():
            child.destroy()
        items = self.data[self.tab]
        if not items:
            self._empty({"Needs review": "Nothing waiting. All caught up.",
                         "Ending soon": "No warranties ending soon.",
                         "Recent activity": "No activity yet."}[self.tab])
        for main, sub, right, color, command in items:
            self._row(main, sub, right, color, command)

    def _open_event(self, kind, key):
        if kind == "claim":
            self.app.pages["Claims"].open_claim(key)
            return
        try:
            purchase = purchases.find_purchase(key)
        except WarrantyError as error:
            self.app.toast(str(error), "error")
            return
        if purchase:
            PurchaseDialog(self.app, purchase)

    def refresh(self):
        self.hero.update_time()
        report = reports.get_report()
        counts = report["claim_statuses"]
        everything = purchases.list_purchases()
        active = sum(1 for p in everything if p["status"] == "ACTIVE")

        self.tile_values["customers"].configure(text=report["total_customers"])
        self.tile_values["purchases"].configure(text=report["total_purchases"])
        self.tile_values["claims"].configure(text=report["total_claims"])
        self.tile_values["awaiting"].configure(text=counts["Pending"])
        self.tile_notes["customers"].configure(text="on record")
        self.tile_notes["purchases"].configure(text=f"{active} active")
        self.tile_notes["claims"].configure(text="all time")
        self.tile_notes["awaiting"].configure(
            text="needs you" if counts["Pending"] else "all clear")

        total = sum(counts.values())
        for status, (count, percent) in self.legend.items():
            count.configure(text=counts[status])
            percent.configure(
                text=f"{round(counts[status] * 100 / total)}%" if total
                else "0%")
        self.pipe_counts = dict(counts)
        self._draw_pipe_bar()

        review = []
        for claim in claims.list_claims("Pending")[:5]:
            review.append((f"#{claim['claim_id']}  "
                           f"{short(claim['product_name'], 16)}",
                           short(claim["customer_name"], 14), "›", ACCENT,
                           lambda cid=claim["claim_id"]: self.app.pages[
                               "Claims"].open_claim(cid)))
        ending = []
        for item in purchases.get_expiring_purchases(30)[:5]:
            urgent = item["days_left"] <= 7
            ending.append((short(item["receipt_no"], 12),
                           short(item["product_name"], 16),
                           days_text(item["days_left"]),
                           BRICK if urgent else STATUS_COLORS["Pending"],
                           lambda p=item: PurchaseDialog(self.app, p)))
        events = []
        for claim in claims.list_claims(None):
            events.append((str(claim["claim_date"]),
                           f"Claim #{claim['claim_id']}",
                           short(claim["product_name"], 16), "claim",
                           claim["claim_id"], claim["claim_date"]))
        for item in everything:
            events.append((str(item["purchase_date"]), "Purchase",
                           short(item["product_name"], 16), "purchase",
                           item["receipt_no"], item["purchase_date"]))
        events.sort(key=lambda event: event[0], reverse=True)
        activity = [(title, sub, pretty_date(date), MUTED,
                     lambda k=kind, v=key: self._open_event(k, v))
                    for _, title, sub, kind, key, date in events[:5]]
        self.data = {"Needs review": review, "Ending soon": ending,
                     "Recent activity": activity}
        self._render()


def page_header(parent, title):
    header = Air(parent)
    left = tk.Frame(header, bg=BG)
    left.pack(side="left")
    label(left, title, 26, "normal", TEXT, BG, serif=True).pack(anchor="w")
    tk.Frame(left, bg=ACCENT, width=44, height=3).pack(anchor="w",
                                                       pady=(10, 0))
    right = Air(header)
    right.pack(side="right", anchor="s")
    return header, right


class PurchasesPage(Air):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.autofilled = False
        self.form_open = False

        self.columnconfigure(0, minsize=30)
        self.columnconfigure(1, weight=1)
        self.columnconfigure(2, minsize=30)
        self.rowconfigure(0, minsize=24)
        self.rowconfigure(3, weight=1)
        self.rowconfigure(4, minsize=24)

        header, right = page_header(self, "Purchases")
        header.grid(row=1, column=1, sticky="ew")
        self.toggle = Button(right, "+  Register purchase", self._toggle_form)
        self.toggle.pack()

        self.form_area = Air(self)
        self.form_area.grid(row=2, column=1, sticky="ew", pady=(18, 0))
        self.form_area.grid_remove()

        forms = Air(self.form_area)
        forms.pack(fill="x")
        for i in range(3):
            forms.columnconfigure(i, weight=1, uniform="form")

        c1 = self._form_card(forms, 0, "Customer")
        self.f_name = Field(c1, "Name")
        self.f_name.pack(fill="x", pady=(0, 10))
        self.f_phone = Field(c1, "Contact number")
        self.f_phone.pack(fill="x", pady=(0, 10))
        self.f_email = Field(c1, "Email (optional)")
        self.f_email.pack(fill="x")
        self.hint = label(c1, " ", 9, "normal", MUTED, SURFACE)
        self.hint.pack(anchor="w", pady=(8, 0))
        self.f_phone.entry.bind("<KeyRelease>", self._check_phone)

        c2 = self._form_card(forms, 1, "Product")
        self.f_product = Field(c2, "Product name")
        self.f_product.pack(fill="x", pady=(0, 10))
        pair = tk.Frame(c2, bg=SURFACE)
        pair.pack(fill="x", pady=(0, 10))
        pair.columnconfigure(0, weight=1, uniform="pair")
        pair.columnconfigure(1, weight=1, uniform="pair")
        self.f_brand = Field(pair, "Brand")
        self.f_brand.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.f_model = Field(pair, "Model")
        self.f_model.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.f_receipt = Field(c2, "Receipt number")
        self.f_receipt.pack(fill="x")

        c3 = self._form_card(forms, 2, "Warranty")
        self.f_date = Field(c3, "Purchase date (YYYY-MM-DD)")
        self.f_date.pack(fill="x", pady=(0, 10))
        self.f_days = Field(c3, "Warranty duration (days)")
        self.f_days.pack(fill="x", pady=(0, 14))
        section_title(c3, "Warranty expires", SURFACE).pack(anchor="w")
        self.expiry = label(c3, "—", 18, "normal", ACCENT_BRIGHT, SURFACE,
                            serif=True)
        self.expiry.pack(anchor="w", pady=(2, 0))
        self.f_date.var.trace_add("write", lambda *args: self._update_expiry())
        self.f_days.var.trace_add("write", lambda *args: self._update_expiry())

        actions = Air(self.form_area)
        actions.pack(fill="x", pady=(14, 0))
        self.error = label(actions, "", 10, "normal", ERROR_FG, BG)
        self.error.pack(side="left")
        Button(actions, "Register Purchase", self._register_purchase).pack(side="right")
        Button(actions, "Clear", self._clear, "ghost").pack(
            side="right", padx=(0, 10))

        wrap, self.tree = make_tree(self, [
            ("receipt", "Receipt", 110, "w"),
            ("customer", "Customer", 170, "w"),
            ("product", "Product", 200, "w"),
            ("purchased", "Purchased", 110, "w"),
            ("expires", "Expires", 110, "w"),
            ("status", "Warranty", 170, "w"),
        ])
        wrap.grid(row=3, column=1, sticky="nsew", pady=(18, 0))
        self.tree.bind("<Double-1>", self._open_row)

        self._reset_date()

    def _toggle_form(self):
        if self.form_open:
            self.form_area.grid_remove()
            self.toggle.configure(text="+  Register purchase")
        else:
            self.form_area.grid()
            self.toggle.configure(text="−  Hide form")
        self.form_open = not self.form_open

    def open_form(self):
        if not self.form_open:
            self._toggle_form()
        self.f_name.focus_field()

    def _form_card(self, parent, column, title):
        box = card(parent)
        box.grid(row=0, column=column, sticky="nsew",
                 padx=(0 if column == 0 else 7, 0 if column == 2 else 7))
        inner = body(box, 22, 18)
        label(inner, title, 14, "normal", ACCENT_BRIGHT, SURFACE,
              serif=True).pack(anchor="w", pady=(0, 12))
        return inner

    def _reset_date(self):
        self.f_date.set(datetime.now().date().isoformat())

    def _update_expiry(self):
        try:
            start = parse_purchase_date(self.f_date.get())
            days = parse_positive_integer(self.f_days.get(), "Duration")
            end = start + timedelta(days=days)
            self.expiry.configure(text=pretty_date(end.isoformat()))
        except (WarrantyError, OverflowError):
            self.expiry.configure(text="—")

    def _check_phone(self, event=None):
        phone = self.f_phone.get().strip()
        try:
            customer = purchases.find_customer_by_phone(phone)
        except WarrantyError:
            customer = None

        if customer:
            self.f_name.set(customer["name"])
            self.f_email.set(customer["email"] or "")
            self.autofilled = True
            self.hint.configure(
                text="✓ Existing customer. Saved details will be used.",
                fg=SAGE)
            return

        if self.autofilled:
            self.f_name.clear()
            self.f_email.clear()
            self.autofilled = False
        self.hint.configure(text="New customer" if phone else " ", fg=MUTED)

    def _clear(self):
        for field in (self.f_name, self.f_phone, self.f_email, self.f_product,
                      self.f_brand, self.f_model, self.f_receipt, self.f_days):
            field.clear()
        self._reset_date()
        self.autofilled = False
        self.hint.configure(text=" ")
        self.error.configure(text="")

    def _register_purchase(self):
        self.error.configure(text="")
        try:
            result = purchases.register_purchase(
                self.f_name.get(), self.f_phone.get(), self.f_email.get(),
                self.f_product.get(), self.f_brand.get(), self.f_model.get(),
                self.f_receipt.get(), self.f_date.get(), self.f_days.get())
        except WarrantyError as error:
            self.error.configure(text=str(error))
            return

        self.app.toast("Purchase registered. Warranty ends "
                       + pretty_date(result["expiration_date"]))
        self._clear()
        self.refresh()

    def _open_row(self, event):
        receipt = self.tree.identify_row(event.y)
        if not receipt:
            return
        try:
            purchase = purchases.find_purchase(receipt)
        except WarrantyError as error:
            self.app.toast(str(error), "error")
            return
        if purchase:
            PurchaseDialog(self.app, purchase)

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for i, p in enumerate(purchases.list_purchases()):
            if p["status"] == "ACTIVE":
                status = f"● Active · {days_text(p['days_left'])}"
            else:
                status = "● Expired"
            self.tree.insert("", "end", iid=p["receipt_no"],
                             tags=(p["status"], "odd" if i % 2 else "even"),
                             values=(p["receipt_no"], p["customer_name"],
                                     p["product_name"],
                                     pretty_date(p["purchase_date"]),
                                     pretty_date(p["expiration_date"]), status))


class ClaimsPage(Air):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.filter = "All"
        self.selected = None

        self.columnconfigure(0, minsize=30)
        self.columnconfigure(1, weight=1)
        self.columnconfigure(2, minsize=30)
        self.rowconfigure(0, minsize=24)
        self.rowconfigure(3, weight=1)
        self.rowconfigure(4, minsize=24)

        header, right = page_header(self, "Claims")
        header.grid(row=1, column=1, sticky="ew")
        Button(right, "+  Submit Claim",
               lambda: SubmitClaimDialog(app)).pack()

        chips = Air(self)
        chips.grid(row=2, column=1, sticky="ew", pady=(18, 14))
        self.chips = {}
        for name in ["All"] + CLAIM_STATUSES:
            chip = Chip(chips, name, lambda n=name: self.set_filter(n),
                        selected=(name == "All"))
            chip.pack(side="left", padx=(0, 8))
            self.chips[name] = chip

        main = Air(self)
        main.grid(row=3, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.columnconfigure(1, minsize=340)
        main.rowconfigure(0, weight=1)
        wrap, self.tree = make_tree(main, [
            ("id", "ID", 60, "w"),
            ("customer", "Customer", 150, "w"),
            ("product", "Product", 170, "w"),
            ("date", "Filed", 100, "w"),
            ("status", "Status", 120, "w"),
        ])
        wrap.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        self.detail = card(main, width=340)
        self.detail.grid(row=0, column=1, sticky="nsew", padx=(16, 0))
        self.detail.pack_propagate(False)

    def set_filter(self, name):
        self.filter = name
        for key, chip in self.chips.items():
            chip.select(key == name)
        self.selected = None
        self.refresh()

    def open_filter(self, status):
        self.set_filter(status)
        self.app.show("Claims")

    def open_claim(self, claim_id):
        self.set_filter("All")
        self.selected = claim_id
        self.app.show("Claims")

    def refresh(self):
        keep = self.selected
        status = None if self.filter == "All" else self.filter
        rows = claims.list_claims(status)

        self.tree.delete(*self.tree.get_children())
        for i, c in enumerate(rows):
            self.tree.insert("", "end", iid=str(c["claim_id"]),
                             tags=(c["status"], "odd" if i % 2 else "even"),
                             values=(f"#{c['claim_id']}", c["customer_name"],
                                     c["product_name"],
                                     pretty_date(c["claim_date"]),
                                     "● " + c["status"]))

        if keep is not None and self.tree.exists(str(keep)):
            self.tree.selection_set(str(keep))
            self.tree.see(str(keep))
            self._show_detail(keep)
        else:
            self._show_detail(None)

    def _on_select(self, event=None):
        selection = self.tree.selection()
        self._show_detail(int(selection[0]) if selection else None)

    def _kv(self, parent, key, value, wrap=None):
        section_title(parent, key, SURFACE).pack(anchor="w", pady=(12, 0))
        options = {"wraplength": wrap, "justify": "left"} if wrap else {}
        label(parent, value, 10, "normal", TEXT, SURFACE, **options).pack(
            anchor="w", pady=(2, 0))

    def _show_detail(self, claim_id):
        for child in self.detail.winfo_children():
            child.destroy()
        self.selected = claim_id

        if claim_id is None:
            label(self.detail, "Select a claim to see its details.", 10,
                  "normal", MUTED, SURFACE).pack(expand=True)
            return

        try:
            claim = claims.get_claim(claim_id)
        except WarrantyError as error:
            self.app.toast(str(error), "error")
            return
        if claim is None:
            self._show_detail(None)
            return

        pad = tk.Frame(self.detail, bg=SURFACE, padx=24, pady=22)
        pad.pack(fill="both", expand=True)
        label(pad, f"Claim #{claim['claim_id']}", 22, "normal",
              ACCENT_BRIGHT, SURFACE, serif=True).pack(anchor="w")
        label(pad, "● " + claim["status"], 10, "bold",
              STATUS_COLORS[claim["status"]], SURFACE).pack(
            anchor="w", pady=(4, 10))
        hairline(pad).pack(fill="x")

        self._kv(pad, "Customer", claim["customer_name"])
        self._kv(pad, "Product", claim["product_name"])
        self._kv(pad, "Receipt", claim["receipt_no"])
        self._kv(pad, "Filed", pretty_date(claim["claim_date"]))
        self._kv(pad, "Reported issue", claim["issue"], wrap=280)
        if claim["resolution_type"]:
            self._kv(pad, "Resolution", claim["resolution_type"])
            self._kv(pad, "Details", claim["resolution_notes"], wrap=280)

        buttons = tk.Frame(pad, bg=SURFACE)
        buttons.pack(side="bottom", fill="x")
        if claim["status"] == "Pending":
            Button(buttons, "Approve claim",
                   lambda: self._review("Approved")).pack(fill="x")
            Button(buttons, "Reject claim", lambda: self._review("Rejected"),
                   "danger").pack(fill="x", pady=(8, 0))
        elif claim["status"] == "Approved":
            Button(buttons, "Record repair / replacement",
                   lambda: ResolutionDialog(self.app, claim)).pack(fill="x")

    def _review(self, decision):
        claim_id = self.selected
        if decision == "Rejected" and not confirm(
                self.app, "Reject this claim?",
                f"Claim #{claim_id} will be marked as rejected.\n"
                "This cannot be undone.", "Reject claim", danger=True):
            return
        try:
            claims.review_claim(claim_id, decision)
        except WarrantyError as error:
            self.app.toast(str(error), "error")
            return
        self.app.toast(f"Claim #{claim_id} {decision.lower()}.")
        self.app.refresh_current()


class ReportsPage(Air):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.donut_photo = None

        self.columnconfigure(0, minsize=30)
        self.columnconfigure(1, weight=1)
        self.columnconfigure(2, minsize=30)
        self.rowconfigure(0, minsize=24)
        self.rowconfigure(3, weight=1)

        header, _ = page_header(self, "Reports")
        header.grid(row=1, column=1, sticky="ew")

        totals = Air(self)
        totals.grid(row=2, column=1, sticky="ew", pady=(22, 0))
        self.total_values = {}
        for i, (key, title) in enumerate([("total_customers", "Customers"),
                                          ("total_purchases", "Purchases"),
                                          ("total_claims", "Warranty claims")]):
            totals.columnconfigure(i, weight=1, uniform="total")
            box = card(totals)
            box.grid(row=0, column=i, sticky="nsew",
                     padx=(0 if i == 0 else 8, 0 if i == 2 else 8))
            inner = body(box, 24, 20)
            section_title(inner, title, SURFACE).pack(anchor="w")
            value = label(inner, "0", 34, "normal", ACCENT_BRIGHT, SURFACE,
                          serif=True)
            value.pack(anchor="w", pady=(4, 0))
            self.total_values[key] = value

        box = card(self)
        box.grid(row=3, column=1, sticky="nsew", pady=(16, 24))
        self.status_area = body(box, 30, 24)

    def _donut(self, counts, total):
        size = 200
        big = size * SS
        image = Image.new("RGB", (big, big), rgb(SURFACE))
        draw = ImageDraw.Draw(image)
        frame = (6 * SS, 6 * SS, big - 6 * SS, big - 6 * SS)
        active = [s for s in CLAIM_STATUSES if counts[s]]
        if total:
            angle = -90.0
            for status in active:
                sweep = 360.0 * counts[status] / total
                draw.pieslice(frame, angle, angle + sweep,
                              fill=rgb(STATUS_COLORS[status]))
                angle += sweep
            if len(active) > 1:
                center = big / 2
                angle = -90.0
                for status in active:
                    rad = math.radians(angle)
                    draw.line((center, center,
                               center + math.cos(rad) * big,
                               center + math.sin(rad) * big),
                              fill=rgb(SURFACE), width=3 * SS)
                    angle += 360.0 * counts[status] / total
        else:
            draw.ellipse(frame, fill=rgb(RAISED))
        hole = int(big * 0.30)
        draw.ellipse((hole, hole, big - hole, big - hole), fill=rgb(SURFACE))
        return image.resize((size, size), Image.Resampling.LANCZOS)

    def _draw_bar(self, canvas, fraction, color):
        canvas.delete("all")
        width = canvas.winfo_width()
        if width < 20:
            return
        canvas.create_line(6, 8, width - 6, 8, width=10, capstyle="round",
                           fill=RAISED)
        if fraction > 0:
            canvas.create_line(6, 8, max(7, 6 + (width - 12) * fraction), 8,
                               width=10, capstyle="round", fill=color)

    def refresh(self):
        report = reports.get_report()
        for key, widget in self.total_values.items():
            widget.configure(text=report[key])

        for child in self.status_area.winfo_children():
            child.destroy()
        section_title(self.status_area, "Claims by status", SURFACE).pack(
            anchor="w", pady=(0, 14))

        counts = report["claim_statuses"]
        total = report["total_claims"]
        split = tk.Frame(self.status_area, bg=SURFACE)
        split.pack(fill="x")
        ring = tk.Canvas(split, width=200, height=200, bg=SURFACE,
                         highlightthickness=0)
        ring.pack(side="left", padx=(0, 36))
        self.donut_photo = ImageTk.PhotoImage(self._donut(counts, total))
        ring.create_image(0, 0, anchor="nw", image=self.donut_photo)
        ring.create_text(100, 90, text=str(total), fill=TEXT,
                         font=font(30, "normal", True))
        ring.create_text(100, 124, text="CLAIMS", fill=MUTED,
                         font=font(8, "bold"))

        legend = tk.Frame(split, bg=SURFACE)
        legend.pack(side="left", fill="x", expand=True)
        for status in CLAIM_STATUSES:
            count = counts[status]
            fraction = count / total if total else 0
            color = STATUS_COLORS[status]

            row = tk.Frame(legend, bg=SURFACE)
            row.pack(fill="x", pady=8)
            name = tk.Frame(row, bg=SURFACE, width=130, height=26)
            name.pack(side="left", fill="y")
            name.pack_propagate(False)
            label(name, "● ", 10, "normal", color, SURFACE).pack(side="left")
            label(name, status, 10, "normal", TEXT, SURFACE).pack(side="left")
            label(row, f"{count}   ({round(fraction * 100)}%)", 10, "bold",
                  TEXT, SURFACE, width=12, anchor="e").pack(side="right")
            canvas = tk.Canvas(row, height=16, bg=SURFACE,
                               highlightthickness=0)
            canvas.pack(side="left", fill="x", expand=True, padx=(0, 14))
            canvas.bind("<Configure>",
                        lambda e, c=canvas, f=fraction, col=color:
                        self._draw_bar(c, f, col))


class Dialog(tk.Toplevel):
    def __init__(self, app, heading, width=480):
        super().__init__(app)
        self.app = app
        self.solid = BG
        self.withdraw()
        self.configure(bg=BG)
        self.title("WarranTie")
        self.transient(app)
        self.resizable(False, False)
        self.bind("<Escape>", lambda event: self.destroy())

        tk.Frame(self, bg=BG, width=width, height=1).pack()
        label(self, heading, 20, "normal", TEXT, BG, serif=True).pack(
            anchor="w", padx=30, pady=(24, 10))
        hairline(self, ACCENT_DIM).pack(fill="x", padx=30)
        self.body = tk.Frame(self, bg=BG, padx=30, pady=20)
        self.body.pack(fill="both", expand=True)

    def present(self):
        self.update_idletasks()
        width, height = self.winfo_reqwidth(), self.winfo_reqheight()
        x = self.app.winfo_rootx() + (self.app.winfo_width() - width) // 2
        y = self.app.winfo_rooty() + (self.app.winfo_height() - height) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.deiconify()
        self.lift()
        self.focus_force()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def info_rows(self, rows):
        grid = tk.Frame(self.body, bg=BG)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)
        for i, (key, value) in enumerate(rows):
            section_title(grid, key, BG).grid(row=i, column=0, sticky="nw",
                                              pady=5, padx=(0, 20))
            label(grid, value, 10, "normal", TEXT, BG, wraplength=300,
                  justify="left").grid(row=i, column=1, sticky="w", pady=5)


class PurchaseDialog(Dialog):
    def __init__(self, app, purchase):
        super().__init__(app, "Purchase details", 480)
        p = purchase
        active = p["status"] == "ACTIVE"
        color = STATUS_COLORS[p["status"]]

        self.info_rows([
            ("Receipt", p["receipt_no"]),
            ("Customer", p["customer_name"]),
            ("Contact", p["phone"]),
            ("Email", p["email"] or "Not provided"),
            ("Product", p["product_name"]),
            ("Brand / model", f"{p['brand']}  /  {p['model']}"),
            ("Purchased", pretty_date(p["purchase_date"])),
            ("Warranty", f"{p['warranty_days']} days, until "
                         f"{pretty_date(p['expiration_date'])}"),
        ])

        badge = card(self.body, 16)
        badge.pack(fill="x", pady=(14, 0))
        label(badge, f"● {p['status']}   {days_text(p['days_left'])}",
              11, "bold", color, SURFACE).pack(padx=18, pady=12, anchor="w")

        buttons = tk.Frame(self.body, bg=BG)
        buttons.pack(fill="x", pady=(18, 0))
        Button(buttons, "Close", self.destroy, "ghost").pack(side="right")
        claim_button = Button(buttons, "Submit claim", lambda: self._claim(p))
        claim_button.pack(side="right", padx=(0, 10))
        claim_button.enable(active)
        self.present()

    def _claim(self, purchase):
        self.destroy()
        SubmitClaimDialog(self.app, purchase["receipt_no"])


class SubmitClaimDialog(Dialog):
    def __init__(self, app, receipt_no=""):
        super().__init__(app, "Submit warranty claim", 520)
        self.purchase = None
        body_frame = self.body

        self.step_labels = []
        steps = tk.Frame(body_frame, bg=BG)
        steps.pack(fill="x", pady=(0, 14))
        for text in ("① Find purchase", "② Verify", "③ Describe issue"):
            step = label(steps, text, 9, "bold", FAINT, BG)
            step.pack(side="left", padx=(0, 18))
            self.step_labels.append(step)

        row = tk.Frame(body_frame, bg=BG)
        row.pack(fill="x")
        self.receipt = Field(row, "Receipt number", bg=BG)
        self.receipt.pack(side="left", fill="x", expand=True)
        Button(row, "Look up", self._lookup, "ghost", height=40).pack(
            side="right", anchor="s", padx=(10, 0))
        self.receipt.entry.bind("<Return>", lambda event: self._lookup())
        self.receipt.var.trace_add("write", lambda *args: self._receipt_edited())

        self.slot = tk.Frame(body_frame, bg=BG)
        self.slot.pack(fill="x", pady=(12, 0))

        label(body_frame, "PRODUCT ISSUE", 8, "bold", MUTED, BG).pack(
            anchor="w", pady=(12, 5))
        self.issue = make_text(body_frame, 5)
        self.issue.pack(fill="x")
        self.issue.configure(state="disabled")

        self.error = label(body_frame, "", 10, "normal", ERROR_FG, BG,
                           wraplength=460, justify="left")
        self.error.pack(anchor="w", pady=(10, 0))

        buttons = tk.Frame(body_frame, bg=BG)
        buttons.pack(fill="x", pady=(14, 0))
        Button(buttons, "Cancel", self.destroy, "ghost").pack(side="right")
        self.submit_button = Button(buttons, "Submit claim", self._submit)
        self.submit_button.pack(side="right", padx=(0, 10))
        self.submit_button.enable(False)

        self._set_step(1)
        self.present()
        if receipt_no:
            self.receipt.set(receipt_no)
            self._lookup()
        else:
            self.receipt.focus_field()

    def _set_step(self, current):
        for i, step in enumerate(self.step_labels, start=1):
            step.configure(fg=ACCENT_BRIGHT if i == current
                           else ACCENT_DIM if i < current else FAINT)

    def _reset_verification(self):
        self.purchase = None
        for child in self.slot.winfo_children():
            child.destroy()
        self.issue.configure(state="disabled")
        self.submit_button.enable(False)
        self._set_step(1)

    def _receipt_edited(self):
        if self.purchase and \
                self.receipt.get().strip() != self.purchase["receipt_no"]:
            self._reset_verification()

    def _lookup(self):
        self.error.configure(text="")
        self._reset_verification()
        receipt = self.receipt.get().strip()
        if not receipt:
            self.error.configure(text="Enter a receipt number.")
            return

        try:
            purchase = purchases.find_purchase(receipt)
        except WarrantyError as error:
            self.error.configure(text=str(error))
            return
        if purchase is None:
            self.error.configure(text="No purchase found for that receipt.")
            return

        self.purchase = purchase
        active = purchase["status"] == "ACTIVE"
        box = card(self.slot, 16)
        box.pack(fill="x")
        inner = tk.Frame(box, bg=SURFACE, padx=18, pady=14)
        inner.pack(fill="x")
        label(inner, purchase["product_name"], 12, "normal", TEXT, SURFACE,
              serif=True).pack(anchor="w")
        label(inner, f"{purchase['customer_name']}  ·  "
              f"{purchase['brand']} {purchase['model']}", 10, "normal",
              MUTED, SURFACE).pack(anchor="w", pady=(2, 6))
        label(inner, f"● {purchase['status']}   "
              f"{days_text(purchase['days_left'])}", 10, "bold",
              STATUS_COLORS[purchase["status"]], SURFACE).pack(anchor="w")

        if active:
            self.issue.configure(state="normal")
            self.issue.focus_set()
            self.submit_button.enable(True)
            self._set_step(3)
        else:
            self.error.configure(
                text="This warranty has expired, so a claim cannot be submitted.")
            self._set_step(2)

    def _submit(self):
        if not self.purchase:
            return
        try:
            claim_id = claims.submit_claim(self.purchase["receipt_no"],
                                           self.issue.get("1.0", "end"))
        except WarrantyError as error:
            self.error.configure(text=str(error))
            return
        self.destroy()
        self.app.toast(f"Claim #{claim_id} submitted. Status: Pending.")
        self.app.refresh_current()


class ResolutionDialog(Dialog):
    def __init__(self, app, claim):
        super().__init__(app, f"Complete claim #{claim['claim_id']}", 480)
        self.claim_id = claim["claim_id"]
        self.choice = None
        body_frame = self.body

        label(body_frame, f"{claim['product_name']}  ·  "
              f"{claim['customer_name']}", 10, "normal", MUTED, BG).pack(
            anchor="w")
        label(body_frame, "RESOLUTION", 8, "bold", MUTED, BG).pack(
            anchor="w", pady=(16, 6))

        chips = tk.Frame(body_frame, bg=BG)
        chips.pack(fill="x")
        self.chips = {}
        for name in RESOLUTION_TYPES:
            chip = Chip(chips, name, lambda n=name: self._pick(n))
            chip.pack(side="left", padx=(0, 8))
            self.chips[name] = chip

        label(body_frame, "DETAILS", 8, "bold", MUTED, BG).pack(
            anchor="w", pady=(16, 5))
        self.notes = make_text(body_frame, 5)
        self.notes.pack(fill="x")

        self.error = label(body_frame, "", 10, "normal", ERROR_FG, BG)
        self.error.pack(anchor="w", pady=(10, 0))

        buttons = tk.Frame(body_frame, bg=BG)
        buttons.pack(fill="x", pady=(14, 0))
        Button(buttons, "Cancel", self.destroy, "ghost").pack(side="right")
        Button(buttons, "Complete claim", self._save).pack(
            side="right", padx=(0, 10))
        self.present()

    def _pick(self, name):
        self.choice = name
        for key, chip in self.chips.items():
            chip.select(key == name)

    def _save(self):
        try:
            claims.record_resolution(self.claim_id, self.choice,
                                     self.notes.get("1.0", "end"))
        except WarrantyError as error:
            self.error.configure(text=str(error))
            return
        self.destroy()
        self.app.toast(f"Claim #{self.claim_id} completed.")
        self.app.refresh_current()


class ConfirmDialog(Dialog):
    def __init__(self, app, heading, message, confirm_text, danger):
        super().__init__(app, heading, 420)
        self.result = False
        label(self.body, message, 10, "normal", TEXT, BG, wraplength=360,
              justify="left").pack(anchor="w")

        buttons = tk.Frame(self.body, bg=BG)
        buttons.pack(fill="x", pady=(20, 0))
        Button(buttons, "Cancel", self.destroy, "ghost").pack(side="right")
        Button(buttons, confirm_text, self._yes,
               "danger" if danger else "primary").pack(
            side="right", padx=(0, 10))
        self.present()

    def _yes(self):
        self.result = True
        self.destroy()


def confirm(app, heading, message, confirm_text="Confirm", danger=False):
    dialog = ConfirmDialog(app, heading, message, confirm_text, danger)
    app.wait_window(dialog)
    return dialog.result


class WelcomeScreen(Air):
    def __init__(self, app, on_enter):
        super().__init__(app)
        box = card(self)
        box.place(relx=0.5, rely=0.5, anchor="center")
        inner = body(box, 60, 40)
        Logo(inner, 1.5, True).pack()
        Button(inner, "Enter", on_enter, padx=52, height=44).pack(pady=(24, 0))
        label(inner, "or press Enter", 9, "normal", FAINT, SURFACE).pack(
            pady=(12, 0))

    def repaint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 2 or h < 2:
            return
        image = crop_behind(self.master, self.winfo_x(), self.winfo_y(), w, h)
        tint = Image.new("RGB", (w, h),
                         rgb(ACCENT_BRIGHT if THEME == "dark" else ACCENT))
        image.paste(tint, mask=decor_mask(w, h))
        self.photo = ImageTk.PhotoImage(image)
        self.layer.configure(image=self.photo)


class App(tk.Tk):
    PAGES = ("Dashboard", "Purchases", "Claims", "Reports")

    def __init__(self):
        super().__init__()
        pick_fonts(self)
        apply_theme(load_theme())
        style_ttk(self)
        self.title("WarranTie - Product Warranty Management")
        self.configure(bg=BG)
        self.minsize(1060, 720)

        width, height = 1200, 780
        x = (self.winfo_screenwidth() - width) // 2
        y = max((self.winfo_screenheight() - height) // 3, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

        self.scene = Scene((width, height))
        self.resize_job = None
        self.bind("<Configure>", self._on_configure)

        self.pages = {}
        self.current = None
        self.welcome = None
        self.toast_job = None
        self.build("Dashboard")

        if SHOW_WELCOME:
            self.welcome = WelcomeScreen(self, self.close_welcome)
            self.welcome.place(x=0, y=0, relwidth=1, relheight=1)
            self.welcome.lift()
            self.focus_set()
            self.bind("<Return>", lambda event: self.close_welcome(), add="+")

    def scene_crop(self, x, y, w, h):
        return self.scene.crop(x, y, w, h)

    def _on_configure(self, event):
        if event.widget is not self:
            return
        size = (event.width, event.height)
        if size == self.scene.size or event.width < 50:
            return
        if self.resize_job:
            self.after_cancel(self.resize_job)
        self.resize_job = self.after(120, lambda: self.scene.resize(size))

    def build(self, page):
        self.configure(bg=BG)
        self.topbar = TopBar(self)
        self.topbar.place(x=0, y=0, relwidth=1, height=TOPBAR_H)
        self.pages = {
            "Dashboard": DashboardPage(self, self),
            "Purchases": PurchasesPage(self, self),
            "Claims": ClaimsPage(self, self),
            "Reports": ReportsPage(self, self),
        }
        self.toast_label = tk.Label(self, font=font(10, "bold"), bg=SURFACE,
                                    padx=24, pady=12, highlightthickness=1,
                                    highlightbackground=BORDER)
        self.toast_label.solid = SURFACE
        self.toast_round = Corners(self.toast_label, 20)
        self.toast_job = None
        self.current = None
        self.show(page)

    def toggle_theme(self):
        name = "light" if THEME == "dark" else "dark"
        current = self.current or "Dashboard"
        apply_theme(name)
        save_theme(name)
        style_ttk(self)
        for child in list(self.winfo_children()):
            try:
                child.destroy()
            except tk.TclError:
                pass
        self.welcome = None
        self.scene.rebuild()
        self.build(current)

    def close_welcome(self):
        if self.welcome is not None:
            self.welcome.destroy()
            self.welcome = None

    def show(self, name):
        if self.current and self.current in self.pages:
            self.pages[self.current].place_forget()
        self.current = name
        self.pages[name].place(x=0, y=TOPBAR_H, relwidth=1, relheight=1,
                               height=-TOPBAR_H)
        self.topbar.set_active(name)
        self.refresh_current()
        if self.welcome is not None:
            self.welcome.lift()

    def refresh_current(self):
        try:
            self.pages[self.current].refresh()
        except WarrantyError as error:
            self.toast(str(error), "error")

    def open_search(self, receipt):
        try:
            purchase = purchases.find_purchase(receipt)
        except WarrantyError as error:
            self.toast(str(error), "error")
            return
        if purchase is None:
            self.toast(f"No purchase found for receipt {receipt}.", "error")
            return
        PurchaseDialog(self, purchase)

    def toast(self, message, kind="ok"):
        ok = kind == "ok"
        color = ACCENT if ok else BRICK
        self.toast_label.configure(
            text=("✓  " if ok else "!  ") + message,
            fg=ACCENT_BRIGHT if ok else ERROR_FG, highlightbackground=color)
        self.toast_round.set_border(color)
        self.toast_label.place(relx=0.5, rely=1.0, y=-28, anchor="s")
        self.toast_label.lift()
        for piece in self.toast_round.labels:
            piece.lift()
        if self.toast_job:
            self.after_cancel(self.toast_job)
        self.toast_job = self.after(3500, self.toast_label.place_forget)
