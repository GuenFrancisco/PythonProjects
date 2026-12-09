import os
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont
from datetime import datetime, timedelta

try:
    from PIL import Image, ImageTk, ImageEnhance, ImageDraw
except ImportError:
    Image = None

import claims
import purchases
import reports
from claims import CLAIM_STATUSES, RESOLUTION_TYPES
from helpers import (
    WarrantyError, pretty_date, parse_purchase_date, parse_positive_integer
)


BG = "#0B0B0C"
SURFACE = "#141416"
RAISED = "#1C1C20"
FIELD = "#0F0F11"
BORDER = "#2B2A28"

GOLD = "#C9A24B"
GOLD_BRIGHT = "#E6C676"
GOLD_DIM = "#6F5A2B"
GOLD_TINT = "#241E10"

TEXT = "#EFE8D8"
MUTED = "#8E877A"
FAINT = "#5A554C"

SAGE = "#7FAE92"
BRICK = "#C0675E"
ERROR_FG = "#E08A80"

STATUS_COLORS = {
    "Pending": "#E0A85C",
    "Approved": SAGE,
    "Completed": "#8FA5C8",
    "Rejected": BRICK,
    "ACTIVE": SAGE,
    "EXPIRED": BRICK,
}


PHOTO_FILE = "WAR_BG.jpg"
PHOTO_BRIGHTNESS = 0.6
CARD_TINT = 0.10
SHOW_WELCOME = True
ROUNDED = True
CORNER_RADIUS = 14


def _mix(color_a, color_b, amount):
    a = [int(color_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(color_b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * amount)
                                   for x, y in zip(a, b))


def _photo_average():
    if Image is None:
        return None
    try:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            PHOTO_FILE)
        pixel = Image.open(path).convert("RGB").resize(
            (1, 1), Image.Resampling.BOX).getpixel((0, 0))
        return "#%02X%02X%02X" % pixel
    except OSError:
        return None


_average = _photo_average()
if _average and CARD_TINT > 0:
    SURFACE = _mix(SURFACE, _average, CARD_TINT)
STRIPE = _mix(SURFACE, "#FFFFFF", 0.035)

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
    sans_choices = ("Montserrat", "Lato", "Segoe UI", "SF Pro Text", "Helvetica Neue",
                    "Helvetica", "Arial", "DejaVu Sans")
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


_corner_cache = {}


def corner_masks(radius):
    if radius not in _corner_cache:
        scale = 4
        big = radius * scale
        inside = Image.new("L", (big, big), 0)
        ImageDraw.Draw(inside).ellipse((0, 0, 2 * big - 1, 2 * big - 1),
                                       fill=255)
        edge = Image.new("L", (big, big), 0)
        ImageDraw.Draw(edge).ellipse((0, 0, 2 * big - 1, 2 * big - 1),
                                     outline=255, width=scale)
        size = (radius, radius)
        inside = inside.resize(size, Image.Resampling.LANCZOS)
        edge = edge.resize(size, Image.Resampling.LANCZOS)
        flips = (None, Image.Transpose.FLIP_LEFT_RIGHT,
                 Image.Transpose.FLIP_TOP_BOTTOM, Image.Transpose.ROTATE_180)
        _corner_cache[radius] = [
            (inside, edge) if f is None
            else (inside.transpose(f), edge.transpose(f)) for f in flips]
    return _corner_cache[radius]


class Corners:

    SPOTS = ({"relx": 0, "rely": 0, "anchor": "nw"},
             {"relx": 1, "rely": 0, "anchor": "ne"},
             {"relx": 0, "rely": 1, "anchor": "sw"},
             {"relx": 1, "rely": 1, "anchor": "se"})

    def __init__(self, box, radius=None, backdrop=None):
        self.box = box
        self.radius = radius or CORNER_RADIUS
        self.backdrop = backdrop
        self.fill = box.cget("bg")
        self.border = BORDER
        self.photos = [None] * 4
        self.pending = None
        self.labels = []
        for spot in self.SPOTS:
            piece = tk.Label(box.master, bd=0, highlightthickness=0,
                             padx=0, pady=0)
            piece.place(in_=box, bordermode="outside", **spot)
            self.labels.append(piece)
        box.bind("<Configure>", self.schedule, add="+")
        box.bind("<Destroy>", self._destroyed, add="+")
        if backdrop is not None:
            backdrop.listeners.append(self.schedule)

    def schedule(self, event=None):
        if self.pending is None:
            self.pending = self.box.after_idle(self._draw)

    def set_border(self, color):
        self.border = color
        self.schedule()

    def _destroyed(self, event):
        if event.widget is not self.box:
            return
        if self.backdrop is not None and self.schedule in self.backdrop.listeners:
            self.backdrop.listeners.remove(self.schedule)
        for piece in self.labels:
            try:
                piece.destroy()
            except tk.TclError:
                pass

    def _draw(self):
        self.pending = None
        try:
            self._paint()
        except tk.TclError:
            pass

    def _paint(self):
        box, r = self.box, self.radius
        w, h = box.winfo_width(), box.winfo_height()
        if w < 3 * r or h < 3 * r:
            return
        x, y = box.winfo_x(), box.winfo_y()
        spots = ((x, y), (x + w - r, y), (x, y + h - r), (x + w - r, y + h - r))
        current = self.backdrop.current if self.backdrop is not None else None
        try:
            plain = rgb(box.master.cget("bg"))
        except (ValueError, tk.TclError):
            plain = rgb(BG)
        fill, border = rgb(self.fill), rgb(self.border)
        for i, ((sx, sy), (inside, edge)) in enumerate(
                zip(spots, corner_masks(r))):
            if (current is not None and sx >= 0 and sy >= 0
                    and sx + r <= current.width and sy + r <= current.height):
                tile = current.crop((sx, sy, sx + r, sy + r))
            else:
                tile = Image.new("RGB", (r, r), plain)
            tile.paste(fill, mask=inside)
            tile.paste(border, mask=edge)
            self.photos[i] = ImageTk.PhotoImage(tile)
            self.labels[i].configure(image=self.photos[i])


def card(parent, accent=True, backdrop=None, **kwargs):
    box = tk.Frame(parent, bg=SURFACE, highlightthickness=1,
                   highlightbackground=BORDER, **kwargs)
    box.accent_line = None
    if accent:
        box.accent_line = tk.Frame(box, bg=GOLD_DIM, height=2)
        box.accent_line.pack(fill="x")
    box.round = None
    if ROUNDED and Image is not None:
        box.round = Corners(box, backdrop=backdrop)
    return box


def fixed_label(parent, widest_texts, size, weight, fg, bg, serif=False,
                anchor="w"):
    measure = tkfont.Font(font=font(size, weight, serif))
    box = tk.Frame(parent, bg=bg,
                   width=max(measure.measure(t) for t in widest_texts) + 6,
                   height=measure.metrics("linespace"))
    box.pack_propagate(False)
    text = label(box, "", size, weight, fg, bg, serif=serif, anchor=anchor)
    text.pack(fill="both", expand=True)
    return box, text


def short(text, limit):
    text = str(text)
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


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


def glow_on_hover(box):
    def paint(on):
        box.configure(highlightbackground=GOLD_DIM if on else BORDER)
        if box.round is not None:
            box.round.set_border(GOLD_DIM if on else BORDER)
        if box.accent_line is not None:
            box.accent_line.configure(bg=GOLD if on else GOLD_DIM)

    bind_tree(box, "<Enter>", lambda event: paint(True))
    bind_tree(box, "<Leave>",
              lambda event: None if pointer_inside(box) else paint(False))


def label(parent, text, size=10, weight="normal", fg=TEXT, bg=None,
          serif=False, **kwargs):
    bg = bg or parent.cget("bg")
    return tk.Label(parent, text=text, font=font(size, weight, serif),
                    fg=fg, bg=bg, **kwargs)


def hairline(parent, color=BORDER):
    return tk.Frame(parent, bg=color, height=1)


def section_title(parent, text, bg=None):
    return label(parent, text.upper(), 8, "bold", MUTED, bg)


def set_bg(widget, color):
    try:
        widget.configure(bg=color)
    except tk.TclError:
        pass
    for child in widget.winfo_children():
        set_bg(child, color)


def bind_tree(widget, sequence, func):
    widget.bind(sequence, func, add="+")
    for child in widget.winfo_children():
        bind_tree(child, sequence, func)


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
    def pointer_inside():
        try:
            x, y = row.winfo_pointerxy()
            widget = row.winfo_containing(x, y)
        except (tk.TclError, KeyError):
            return False
        while widget is not None:
            if widget is row:
                return True
            widget = widget.master
        return False

    bind_tree(row, "<Enter>", lambda event: set_bg(row, hover))
    bind_tree(row, "<Leave>",
              lambda event: None if pointer_inside() else set_bg(row, normal))


def days_text(days_left):
    if days_left > 1:
        return f"{days_left} days left"
    if days_left == 1:
        return "1 day left"
    if days_left == 0:
        return "ends today"
    return f"expired {abs(days_left)} days ago"


def page_header(parent, title, subtitle):
    row = tk.Frame(parent, bg=BG)
    left = tk.Frame(row, bg=BG)
    left.pack(side="left")
    label(left, title, 24, "normal", TEXT, BG, serif=True).pack(anchor="w")
    label(left, subtitle, 10, "normal", MUTED, BG).pack(anchor="w", pady=(2, 0))
    tk.Frame(left, bg=GOLD, width=44, height=2).pack(anchor="w", pady=(8, 0))
    right = tk.Frame(row, bg=BG)
    right.pack(side="right", anchor="s")
    return row, right


def style_ttk(root):
    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure("Treeview", background=SURFACE, fieldbackground=SURFACE,
                    foreground=TEXT, rowheight=40, borderwidth=0,
                    relief="flat", font=font(10))
    style.configure("Treeview.Heading", background=RAISED, foreground=GOLD,
                    relief="flat", borderwidth=0, font=font(8, "bold"),
                    padding=(10, 12))
    style.map("Treeview",
              background=[("selected", GOLD_TINT)],
              foreground=[("selected", GOLD_BRIGHT)])
    style.map("Treeview.Heading", background=[("active", RAISED)])
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    style.configure("Vertical.TScrollbar", background=BORDER,
                    troughcolor=SURFACE, bordercolor=SURFACE,
                    arrowcolor=MUTED, lightcolor=BORDER, darkcolor=BORDER,
                    relief="flat", gripcount=0)
    style.map("Vertical.TScrollbar", background=[("active", GOLD_DIM)])


def make_tree(parent, columns):
    wrap = tk.Frame(parent, bg=SURFACE, highlightthickness=1,
                    highlightbackground=BORDER)
    tree = ttk.Treeview(wrap, columns=[c[0] for c in columns],
                        show="headings", selectmode="browse")
    for column_id, title, width, anchor in columns:
        tree.heading(column_id, text=title.upper(), anchor=anchor)
        tree.column(column_id, width=width, minwidth=50, anchor=anchor,
                    stretch=True)

    scrollbar = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    tree.pack(side="left", fill="both", expand=True)

    for tag, color in STATUS_COLORS.items():
        tree.tag_configure(tag, foreground=color)
    tree.tag_configure("even", background=SURFACE)
    tree.tag_configure("odd", background=STRIPE)
    if ROUNDED and Image is not None:
        wrap.round = Corners(wrap, radius=12)
    return wrap, tree


def make_text(parent, height=5):
    return tk.Text(parent, height=height, font=font(11), bg=FIELD, fg=TEXT,
                   insertbackground=GOLD, relief="flat", wrap="word",
                   padx=10, pady=8, highlightthickness=1,
                   highlightbackground=BORDER, highlightcolor=GOLD,
                   selectbackground=GOLD_DIM, selectforeground=TEXT)


class Button(tk.Label):

    def __init__(self, parent, text, command=None, kind="primary",
                 padx=20, pady=9):
        self.action = command
        self.kind = kind
        self.enabled = True
        self.parent_bg = parent.cget("bg")
        super().__init__(parent, text=text, font=font(10, "bold"),
                         padx=padx, pady=pady, cursor="hand2",
                         highlightthickness=1)
        self._paint(False)
        self.bind("<Enter>", lambda event: self._paint(True))
        self.bind("<Leave>", lambda event: self._paint(False))
        self.bind("<ButtonRelease-1>", self._clicked)

    def _paint(self, hover):
        if not self.enabled:
            self.configure(bg=self.parent_bg, fg=FAINT,
                           highlightbackground=BORDER, cursor="arrow")
            return

        if self.kind == "primary":
            bg = GOLD_BRIGHT if hover else GOLD
            self.configure(bg=bg, fg=BG, highlightbackground=bg,
                           cursor="hand2")
        elif self.kind == "danger":
            self.configure(bg="#2A1614" if hover else self.parent_bg,
                           fg=ERROR_FG, cursor="hand2",
                           highlightbackground=BRICK if hover else "#6B3A35")
        else:
            self.configure(bg=GOLD_TINT if hover else self.parent_bg,
                           fg=GOLD_BRIGHT if hover else GOLD, cursor="hand2",
                           highlightbackground=GOLD if hover else GOLD_DIM)

    def _clicked(self, event):
        inside = 0 <= event.x < self.winfo_width() and \
                 0 <= event.y < self.winfo_height()
        if self.enabled and inside and self.action:
            self.action()

    def enable(self, on=True):
        self.enabled = on
        self._paint(False)


class Chip(tk.Label):

    def __init__(self, parent, text, command, selected=False):
        self.action = command
        self.selected = selected
        self.parent_bg = parent.cget("bg")
        super().__init__(parent, text=text, font=font(9, "bold"), padx=14,
                         pady=6, cursor="hand2", highlightthickness=1)
        self._paint(False)
        self.bind("<Enter>", lambda event: self._paint(True))
        self.bind("<Leave>", lambda event: self._paint(False))
        self.bind("<Button-1>", lambda event: self.action())

    def _paint(self, hover):
        if self.selected:
            self.configure(bg=GOLD_TINT, fg=GOLD_BRIGHT,
                           highlightbackground=GOLD)
        else:
            self.configure(bg=self.parent_bg, fg=TEXT if hover else MUTED,
                           highlightbackground=GOLD_DIM if hover else BORDER)

    def select(self, on):
        self.selected = on
        self._paint(False)


class Field(tk.Frame):

    def __init__(self, parent, caption, bg=SURFACE):
        super().__init__(parent, bg=bg)
        label(self, caption.upper(), 8, "bold", MUTED, bg).pack(anchor="w")
        self.var = tk.StringVar()
        self.entry = tk.Entry(
            self, textvariable=self.var, font=font(11), bg=FIELD, fg=TEXT,
            insertbackground=GOLD, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=GOLD,
            selectbackground=GOLD_DIM, selectforeground=TEXT)
        self.entry.pack(fill="x", pady=(4, 0), ipady=6)

    def get(self):
        return self.var.get()

    def set(self, value):
        self.var.set(value)

    def clear(self):
        self.var.set("")

    def focus_field(self):
        self.entry.focus_set()


def load_photo():
    if Image is None:
        import sys
        print("Pillow is NOT installed for this Python:", sys.executable)
        print("Install it by running this exact command:")
        print(f'"{sys.executable}" -m pip install pillow')
        return None
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), PHOTO_FILE)
    try:
        photo = Image.open(path).convert("RGB")
    except OSError as error:
        print("Background image not loaded:", error)
        return None
    return ImageEnhance.Brightness(photo).enhance(PHOTO_BRIGHTNESS)


class Backdrop(tk.Label):

    def __init__(self, parent, source):
        super().__init__(parent, bg=BG, borderwidth=0)
        self.source = source
        self.photo = None
        self.current = None
        self.listeners = []
        self.place(x=0, y=0, relwidth=1, relheight=1)
        parent.bind("<Configure>", self._resize, add="+")

    def _resize(self, event):
        w, h = event.width, event.height
        if w < 2 or h < 2:
            return
        sw, sh = self.source.size
        scale = max(w / sw, h / sh)
        img = self.source.resize((int(sw * scale) + 1, int(sh * scale) + 1),
                                 Image.Resampling.BILINEAR)
        left, top = (img.width - w) // 2, (img.height - h) // 2
        self.current = img.crop((left, top, left + w, top + h))
        self.photo = ImageTk.PhotoImage(self.current)
        self.configure(image=self.photo)
        for notify in list(self.listeners):
            notify()


class TopBar(tk.Frame):
    PLACEHOLDER = "Search receipt #"

    def __init__(self, app):
        super().__init__(app, bg=BG)
        self.app = app
        self.items = {}
        self.active = None
        self.placeholder_on = True

        brand = tk.Frame(self, bg=BG)
        brand.pack(side="left", padx=(32, 36))
        label(brand, "◆", 16, "normal", GOLD, BG).pack(side="left")
        label(brand, "  WARRANTIE", 15, "normal", TEXT, BG,
              serif=True).pack(side="left")

        nav = tk.Frame(self, bg=BG)
        nav.pack(side="left", fill="y")
        for name in App.PAGES:
            item = tk.Frame(nav, bg=BG, cursor="hand2")
            item.pack(side="left", padx=(0, 6))
            text = tk.Label(item, text=name, font=font(10, "bold"),
                            fg=MUTED, bg=BG, padx=14, pady=20,
                            cursor="hand2")
            text.pack()
            bar = tk.Frame(item, bg=BG, height=2)
            bar.pack(fill="x")
            for widget in (item, text):
                widget.bind("<Button-1>", lambda e, n=name: app.show(n))
                widget.bind("<Enter>", lambda e, n=name: self._hover(n, True))
                widget.bind("<Leave>", lambda e, n=name: self._hover(n, False))
            self.items[name] = (text, bar)

        self.box = tk.Frame(self, bg=FIELD, highlightthickness=1,
                            highlightbackground=BORDER)
        self.box.pack(side="right", padx=32)
        label(self.box, "⌕", 12, "normal", GOLD, FIELD).pack(
            side="left", padx=(10, 0))
        self.entry = tk.Entry(self.box, font=font(10), bg=FIELD, fg=MUTED,
                              insertbackground=GOLD, relief="flat",
                              highlightthickness=0, width=22,
                              selectbackground=GOLD_DIM)
        self.entry.pack(side="left", padx=(6, 10), ipady=6)
        self.entry.insert(0, self.PLACEHOLDER)
        self.entry.bind("<FocusIn>", self._focus_in)
        self.entry.bind("<FocusOut>", self._focus_out)
        self.entry.bind("<Return>", self._search)

    def _hover(self, name, inside):
        if name == self.active:
            return
        self.items[name][0].configure(fg=TEXT if inside else MUTED)

    def set_active(self, name):
        self.active = name
        for key, (text, bar) in self.items.items():
            on = key == name
            text.configure(fg=GOLD_BRIGHT if on else MUTED)
            bar.configure(bg=GOLD if on else BG)

    def _focus_in(self, event):
        if self.placeholder_on:
            self.entry.delete(0, "end")
            self.entry.configure(fg=TEXT)
            self.placeholder_on = False
        self.box.configure(highlightbackground=GOLD)

    def _focus_out(self, event):
        if not self.entry.get().strip():
            self.entry.delete(0, "end")
            self.entry.insert(0, self.PLACEHOLDER)
            self.entry.configure(fg=MUTED)
            self.placeholder_on = True
        self.box.configure(highlightbackground=BORDER)

    def _search(self, event):
        if self.placeholder_on:
            return
        receipt = self.entry.get().strip()
        self.entry.delete(0, "end")
        self.app.focus_set()
        self.app.open_search(receipt)


class DashboardPage(tk.Frame):
    full_bleed = True

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.cells = []
        self.pipe_counts = {}
        self.backdrop = (Backdrop(self, app.photo)
                         if app.photo is not None else None)


        for col in (0, 13):
            self.columnconfigure(col, minsize=30)
        for col in range(1, 13):
            self.columnconfigure(col, weight=1, uniform="dash")
        self.rowconfigure(0, minsize=16)
        self.rowconfigure(3, weight=1)
        self.rowconfigure(4, minsize=22)


        inner = self._card_body(self._cell(1, 1, 6), 22, 16)
        top = tk.Frame(inner, bg=SURFACE)
        top.pack(fill="x")

        box, self.greeting = fixed_label(
            top, ("Good morning", "Good afternoon", "Good evening"),
            26, "normal", TEXT, SURFACE, serif=True)
        box.pack(side="left")
        box, self.clock = fixed_label(
            top, ("00:00:00 AM", "88:88:88 AM", "00:00:00 PM", "88:88:88 PM"),
            18, "normal", GOLD, SURFACE, serif=True, anchor="e")
        box.pack(side="right", anchor="n", pady=(6, 0))
        box, self.date_label = fixed_label(
            inner, ("Wednesday, 30 September 2026",
                    "Wednesday, 28 September 2026",
                    "Wednesday, 08 September 2026"),
            10, "normal", MUTED, SURFACE)
        box.pack(anchor="w", pady=(2, 0))
        tk.Frame(inner, bg=GOLD, width=44, height=2).pack(
            anchor="w", pady=(10, 12))
        actions = tk.Frame(inner, bg=SURFACE)
        actions.pack(anchor="w")
        Button(actions, "+  Register Purchase", self._go_register,
               "ghost").pack(side="left", padx=(0, 10))
        Button(actions, "+  Submit Claim",
               lambda: SubmitClaimDialog(app)).pack(side="left")


        self.stat_values = {}
        for key, title, row, col in (("customers", "Customers", 1, 7),
                                     ("purchases", "Purchases", 1, 10),
                                     ("claims", "Claims", 2, 1),
                                     ("awaiting", "Awaiting review", 2, 4)):
            inner = self._card_body(self._cell(row, col, 3), 20, 16)
            section_title(inner, title, SURFACE).pack(anchor="w")
            value = label(inner, "0", 30, "normal", GOLD, SURFACE, serif=True)
            value.pack(anchor="w", pady=(4, 0))
            self.stat_values[key] = value


        inner = self._card_body(self._cell(2, 7, 6), 20, 16)
        section_title(inner, "Claim pipeline", SURFACE).pack(
            anchor="w", pady=(0, 8))
        pipe = tk.Frame(inner, bg=SURFACE)
        pipe.pack(anchor="w")
        self.stage_counts = {}
        for col, status in ((0, "Pending"), (2, "Approved"), (4, "Completed")):
            self._stage(pipe, col, status)
            if col < 4:
                label(pipe, "──▶", 12, "normal", GOLD_DIM,
                      SURFACE).grid(row=0, column=col + 1, padx=12)
        self._rejected_stage(pipe)
        self.pipe_bar = tk.Canvas(inner, height=8, bg=SURFACE,
                                  highlightthickness=0)
        self.pipe_bar.pack(fill="x", pady=(14, 0))
        self.pipe_bar.bind("<Configure>", lambda event: self._draw_pipe_bar())


        self.review_rows = self._panel(1, "Needs review")
        self.expiring_rows = self._panel(5, "Ending within 30 days")
        self.activity_rows = self._panel(9, "Recent activity")

        for box in self.cells:
            glow_on_hover(box)
        self._tick()


    def _cell(self, row, column, span):
        box = card(self, backdrop=self.backdrop)
        box.grid(row=row, column=column, columnspan=span, sticky="nsew",
                 padx=6, pady=6)
        self.cells.append(box)
        return box

    def _go_register(self):
        self.app.show("Purchases")
        self.app.pages["Purchases"].open_form()

    def _card_body(self, box, padx, pady):
        inner = tk.Frame(box, bg=SURFACE, padx=padx, pady=pady)
        inner.pack(fill="both", expand=True)
        return inner

    def _stage(self, parent, column, status):
        box = tk.Frame(parent, bg=SURFACE)
        box.grid(row=0, column=column, sticky="w")
        count = label(box, "0", 24, "normal", STATUS_COLORS[status],
                      SURFACE, serif=True)
        count.pack()
        label(box, status.upper(), 8, "bold", MUTED, SURFACE).pack()
        make_clickable(box, lambda s=status: self.app.pages["Claims"]
                       .open_filter(s))
        self.stage_counts[status] = count

    def _rejected_stage(self, parent):
        box = tk.Frame(parent, bg=SURFACE)
        box.grid(row=1, column=0, columnspan=5, sticky="w", pady=(10, 0))
        label(box, "↳ ", 10, "normal", GOLD_DIM, SURFACE).pack(side="left")
        label(box, "REJECTED  ", 8, "bold", MUTED, SURFACE).pack(side="left")
        count = label(box, "0", 11, "bold", STATUS_COLORS["Rejected"], SURFACE)
        count.pack(side="left")
        make_clickable(box, lambda: self.app.pages["Claims"]
                       .open_filter("Rejected"))
        self.stage_counts["Rejected"] = count

    def _panel(self, column, title):
        box = self._cell(3, column, 4)
        label(box, title.upper(), 8, "bold", GOLD, SURFACE).pack(
            anchor="w", padx=20, pady=(16, 10))
        hairline(box).pack(fill="x")
        rows = tk.Frame(box, bg=SURFACE)
        rows.pack(fill="both", expand=True)
        return rows

    def _draw_pipe_bar(self):
        bar = self.pipe_bar
        bar.delete("all")
        width, height = bar.winfo_width(), bar.winfo_height()
        bar.create_rectangle(0, 0, width, height, fill=RAISED, outline="")
        total = sum(self.pipe_counts.values())
        if not total:
            return
        left = 0.0
        for status in ("Pending", "Approved", "Completed", "Rejected"):
            count = self.pipe_counts.get(status, 0)
            if not count:
                continue
            right = left + width * count / total
            bar.create_rectangle(round(left), 0, round(right), height,
                                 fill=STATUS_COLORS[status], outline=SURFACE,
                                 width=2)
            left = right

    def _update_time(self):
        now = datetime.now()
        part = "morning" if now.hour < 12 else \
            "afternoon" if now.hour < 18 else "evening"
        self.greeting.configure(text=f"Good {part}")
        self.date_label.configure(text=now.strftime("%A, %d %B %Y"))
        self.clock.configure(text=now.strftime("%I:%M:%S %p").lstrip("0"))

    def _tick(self):
        self._update_time()
        self.after(1000, self._tick)

    def _row(self, parent, main, sub, right, right_color, command):
        row = tk.Frame(parent, bg=SURFACE)
        row.pack(fill="x")
        inner = tk.Frame(row, bg=SURFACE, padx=20, pady=11)
        inner.pack(fill="x")
        label(inner, main, 10, "bold", TEXT, SURFACE).pack(side="left")
        label(inner, "   " + sub, 10, "normal", MUTED, SURFACE).pack(
            side="left")
        label(inner, right, 10, "bold", right_color, SURFACE).pack(
            side="right")
        hairline(parent).pack(fill="x")
        hover_row(row, SURFACE, RAISED)
        make_clickable(row, command)

    def _empty(self, parent, text):
        label(parent, text, 10, "normal", MUTED, SURFACE).pack(
            anchor="w", padx=20, pady=18)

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
        self._update_time()

        report = reports.get_report()
        counts = report["claim_statuses"]
        self.stat_values["customers"].configure(text=report["total_customers"])
        self.stat_values["purchases"].configure(text=report["total_purchases"])
        self.stat_values["claims"].configure(text=report["total_claims"])
        self.stat_values["awaiting"].configure(text=counts["Pending"])
        for status, widget in self.stage_counts.items():
            widget.configure(text=counts[status])
        self.pipe_counts = dict(counts)
        self._draw_pipe_bar()

        for frame in (self.review_rows, self.expiring_rows,
                      self.activity_rows):
            for child in frame.winfo_children():
                child.destroy()

        pending = claims.list_claims("Pending")
        if not pending:
            self._empty(self.review_rows, "Nothing waiting. All caught up.")
        for claim in pending[:5]:
            self._row(self.review_rows, f"#{claim['claim_id']}  "
                      f"{short(claim['product_name'], 14)}",
                      short(claim["customer_name"], 12), "›", GOLD,
                      lambda cid=claim["claim_id"]: self.app.pages["Claims"]
                      .open_claim(cid))

        expiring = purchases.get_expiring_purchases(30)
        if not expiring:
            self._empty(self.expiring_rows, "No warranties ending soon.")
        for item in expiring[:5]:
            urgent = item["days_left"] <= 7
            self._row(self.expiring_rows, short(item["receipt_no"], 10),
                      short(item["product_name"], 14),
                      days_text(item["days_left"]),
                      STATUS_COLORS["Pending"] if not urgent else BRICK,
                      lambda p=item: PurchaseDialog(self.app, p))

        events = []
        for claim in claims.list_claims(None):
            events.append((str(claim["claim_date"]),
                           f"Claim #{claim['claim_id']}",
                           short(claim["product_name"], 14), "claim",
                           claim["claim_id"], claim["claim_date"]))
        for item in purchases.list_purchases():
            events.append((str(item["purchase_date"]), "Purchase",
                           short(item["product_name"], 14), "purchase",
                           item["receipt_no"], item["purchase_date"]))
        events.sort(key=lambda event: event[0], reverse=True)
        if not events:
            self._empty(self.activity_rows, "No activity yet.")
        for _, title, sub, kind, key, date in events[:5]:
            self._row(self.activity_rows, title, sub, pretty_date(date), MUTED,
                      lambda k=kind, v=key: self._open_event(k, v))


class PurchasesPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.autofilled = False

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=36, pady=(26, 22))
        header, right = page_header(
            body, "Purchases",
            "Register a purchase, then browse every warranty on record.")
        header.pack(fill="x")


        self.form_open = False
        self.toggle = Button(right, "+  Register purchase", self._toggle_form)
        self.toggle.pack()
        self.form_area = tk.Frame(body, bg=BG)

        forms = tk.Frame(self.form_area, bg=BG)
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
        self.expiry = label(c3, "—", 18, "normal", GOLD, SURFACE,
                            serif=True)
        self.expiry.pack(anchor="w", pady=(2, 0))
        self.f_date.var.trace_add("write", lambda *args: self._update_expiry())
        self.f_days.var.trace_add("write", lambda *args: self._update_expiry())


        actions = tk.Frame(self.form_area, bg=BG)
        actions.pack(fill="x", pady=(14, 0))
        self.error = label(actions, "", 10, "normal", ERROR_FG, BG)
        self.error.pack(side="left")
        Button(actions, "Register Purchase", self._register).pack(side="right")
        Button(actions, "Clear", self._clear, "ghost").pack(
            side="right", padx=(0, 10))


        self.table_title = section_title(body, "All purchases")
        self.table_title.pack(anchor="w", pady=(20, 8))
        wrap, self.tree = make_tree(body, [
            ("receipt", "Receipt", 110, "w"),
            ("customer", "Customer", 170, "w"),
            ("product", "Product", 200, "w"),
            ("purchased", "Purchased", 110, "w"),
            ("expires", "Expires", 110, "w"),
            ("status", "Warranty", 170, "w"),
        ])
        wrap.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", self._open_row)

        self._reset_date()

    def _toggle_form(self):
        if self.form_open:
            self.form_area.pack_forget()
            self.toggle.configure(text="+  Register purchase")
        else:
            self.form_area.pack(fill="x", pady=(18, 0),
                                before=self.table_title)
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
        inner = tk.Frame(box, bg=SURFACE, padx=20, pady=16)
        inner.pack(fill="both", expand=True)
        label(inner, title, 13, "normal", GOLD, SURFACE, serif=True).pack(
            anchor="w", pady=(0, 12))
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

    def _register(self):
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


class ClaimsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.filter = "All"
        self.selected = None

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=36, pady=(26, 22))
        header, right = page_header(
            body, "Claims", "Review incoming claims and record how they ended.")
        header.pack(fill="x")
        Button(right, "+  Submit Claim",
               lambda: SubmitClaimDialog(app)).pack()

        chips = tk.Frame(body, bg=BG)
        chips.pack(fill="x", pady=(18, 14))
        self.chips = {}
        for name in ["All"] + CLAIM_STATUSES:
            chip = Chip(chips, name, lambda n=name: self.set_filter(n),
                        selected=(name == "All"))
            chip.pack(side="left", padx=(0, 8))
            self.chips[name] = chip

        main = tk.Frame(body, bg=BG)
        main.pack(fill="both", expand=True)
        wrap, self.tree = make_tree(main, [
            ("id", "ID", 60, "w"),
            ("customer", "Customer", 150, "w"),
            ("product", "Product", 170, "w"),
            ("date", "Filed", 100, "w"),
            ("status", "Status", 120, "w"),
        ])
        wrap.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        self.detail = card(main, accent=False, width=340)
        self.detail.pack(side="right", fill="y", padx=(16, 0))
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

        pad = tk.Frame(self.detail, bg=SURFACE, padx=22, pady=20)
        pad.pack(fill="both", expand=True)
        label(pad, f"Claim #{claim['claim_id']}", 20, "normal", GOLD, SURFACE,
              serif=True).pack(anchor="w")
        label(pad, "● " + claim["status"], 10, "bold",
              STATUS_COLORS[claim["status"]], SURFACE).pack(
            anchor="w", pady=(4, 10))
        hairline(pad).pack(fill="x")

        self._kv(pad, "Customer", claim["customer_name"])
        self._kv(pad, "Product", claim["product_name"])
        self._kv(pad, "Receipt", claim["receipt_no"])
        self._kv(pad, "Filed", pretty_date(claim["claim_date"]))
        self._kv(pad, "Reported issue", claim["issue"], wrap=290)
        if claim["resolution_type"]:
            self._kv(pad, "Resolution", claim["resolution_type"])
            self._kv(pad, "Details", claim["resolution_notes"], wrap=290)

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


class ReportsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=36, pady=(26, 22))
        header, _ = page_header(body, "Reports",
                                "A snapshot of customers, purchases and claims.")
        header.pack(fill="x")

        totals = tk.Frame(body, bg=BG)
        totals.pack(fill="x", pady=(22, 0))
        self.total_values = {}
        for i, (key, title) in enumerate([("total_customers", "Customers"),
                                          ("total_purchases", "Purchases"),
                                          ("total_claims", "Warranty claims")]):
            totals.columnconfigure(i, weight=1, uniform="total")
            box = card(totals)
            box.grid(row=0, column=i, sticky="nsew",
                     padx=(0 if i == 0 else 8, 0 if i == 2 else 8))
            inner = tk.Frame(box, bg=SURFACE, padx=22, pady=18)
            inner.pack(fill="both", expand=True)
            section_title(inner, title, SURFACE).pack(anchor="w")
            value = label(inner, "0", 34, "normal", GOLD, SURFACE, serif=True)
            value.pack(anchor="w", pady=(4, 0))
            self.total_values[key] = value

        box = card(body)
        box.pack(fill="x", pady=(16, 0))
        self.bars = tk.Frame(box, bg=SURFACE, padx=24, pady=20)
        self.bars.pack(fill="x")

    def _draw_bar(self, canvas, fraction, color):
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        canvas.create_rectangle(0, 0, width, height, fill=RAISED, outline="")
        if fraction > 0:
            canvas.create_rectangle(0, 0, max(6, int(width * fraction)),
                                    height, fill=color, outline="")

    def refresh(self):
        report = reports.get_report()
        for key, widget in self.total_values.items():
            widget.configure(text=report[key])

        for child in self.bars.winfo_children():
            child.destroy()
        section_title(self.bars, "Claims by status", SURFACE).pack(
            anchor="w", pady=(0, 12))

        total = report["total_claims"]
        for status in CLAIM_STATUSES:
            count = report["claim_statuses"][status]
            fraction = count / total if total else 0
            color = STATUS_COLORS[status]

            row = tk.Frame(self.bars, bg=SURFACE)
            row.pack(fill="x", pady=6)
            name = tk.Frame(row, bg=SURFACE, width=130, height=26)
            name.pack(side="left", fill="y")
            name.pack_propagate(False)
            label(name, "● ", 10, "normal", color, SURFACE).pack(
                side="left")
            label(name, status, 10, "normal", TEXT, SURFACE).pack(side="left")
            label(row, f"{count}   ({round(fraction * 100)}%)", 10, "bold",
                  TEXT, SURFACE, width=12, anchor="e").pack(side="right")
            canvas = tk.Canvas(row, height=10, bg=SURFACE,
                               highlightthickness=0)
            canvas.pack(side="left", fill="x", expand=True, padx=(0, 14))
            canvas.bind("<Configure>",
                        lambda e, c=canvas, f=fraction, col=color:
                        self._draw_bar(c, f, col))


class Dialog(tk.Toplevel):
    def __init__(self, app, heading, width=480):
        super().__init__(app)
        self.app = app
        self.withdraw()
        self.configure(bg=BG)
        self.title("WarranTie")
        self.transient(app)
        self.resizable(False, False)
        self.bind("<Escape>", lambda event: self.destroy())

        tk.Frame(self, bg=BG, width=width, height=1).pack()
        label(self, heading, 18, "normal", TEXT, BG, serif=True).pack(
            anchor="w", padx=28, pady=(22, 10))
        hairline(self, GOLD_DIM).pack(fill="x", padx=28)
        self.body = tk.Frame(self, bg=BG, padx=28, pady=18)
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

        badge = card(self.body)
        badge.pack(fill="x", pady=(14, 0))
        label(badge, f"● {p['status']}   {days_text(p['days_left'])}",
              11, "bold", color, SURFACE).pack(padx=16, pady=10, anchor="w")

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
        body = self.body

        self.step_labels = []
        steps = tk.Frame(body, bg=BG)
        steps.pack(fill="x", pady=(0, 14))
        for text in ("① Find purchase", "② Verify",
                     "③ Describe issue"):
            step = label(steps, text, 9, "bold", FAINT, BG)
            step.pack(side="left", padx=(0, 18))
            self.step_labels.append(step)

        row = tk.Frame(body, bg=BG)
        row.pack(fill="x")
        self.receipt = Field(row, "Receipt number", bg=BG)
        self.receipt.pack(side="left", fill="x", expand=True)
        Button(row, "Look up", self._lookup, "ghost", pady=7).pack(
            side="right", anchor="s", padx=(10, 0))
        self.receipt.entry.bind("<Return>", lambda event: self._lookup())
        self.receipt.var.trace_add("write", lambda *args: self._receipt_edited())

        self.slot = tk.Frame(body, bg=BG)
        self.slot.pack(fill="x", pady=(12, 0))

        label(body, "PRODUCT ISSUE", 8, "bold", MUTED, BG).pack(
            anchor="w", pady=(12, 4))
        self.issue = make_text(body, 5)
        self.issue.pack(fill="x")
        self.issue.configure(state="disabled")

        self.error = label(body, "", 10, "normal", ERROR_FG, BG,
                           wraplength=460, justify="left")
        self.error.pack(anchor="w", pady=(10, 0))

        buttons = tk.Frame(body, bg=BG)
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
            step.configure(fg=GOLD_BRIGHT if i == current
                           else GOLD_DIM if i < current else FAINT)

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
        box = card(self.slot)
        box.pack(fill="x")
        inner = tk.Frame(box, bg=SURFACE, padx=16, pady=12)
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
        body = self.body

        label(body, f"{claim['product_name']}  ·  {claim['customer_name']}",
              10, "normal", MUTED, BG).pack(anchor="w")
        label(body, "RESOLUTION", 8, "bold", MUTED, BG).pack(
            anchor="w", pady=(16, 6))

        chips = tk.Frame(body, bg=BG)
        chips.pack(fill="x")
        self.chips = {}
        for name in RESOLUTION_TYPES:
            chip = Chip(chips, name, lambda n=name: self._pick(n))
            chip.pack(side="left", padx=(0, 8))
            self.chips[name] = chip

        label(body, "DETAILS", 8, "bold", MUTED, BG).pack(
            anchor="w", pady=(16, 4))
        self.notes = make_text(body, 5)
        self.notes.pack(fill="x")

        self.error = label(body, "", 10, "normal", ERROR_FG, BG)
        self.error.pack(anchor="w", pady=(10, 0))

        buttons = tk.Frame(body, bg=BG)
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


class WelcomeScreen(tk.Frame):

    def __init__(self, app, on_enter):
        super().__init__(app, bg=BG)
        backdrop = (Backdrop(self, app.photo)
                    if app.photo is not None else None)
        box = card(self, backdrop=backdrop)
        box.place(relx=0.5, rely=0.5, anchor="center")
        inner = tk.Frame(box, bg=SURFACE, padx=60, pady=40)
        inner.pack()
        label(inner, "◆", 26, "normal", GOLD, SURFACE).pack()
        label(inner, "WARRANTIE", 36, "normal", TEXT, SURFACE,
              serif=True).pack(pady=(6, 0))
        label(inner, "Product warranty management", 11, "normal", MUTED,
              SURFACE).pack(pady=(4, 0))
        tk.Frame(inner, bg=GOLD, width=44, height=2).pack(pady=18)
        Button(inner, "Enter", on_enter, padx=44, pady=10).pack()
        label(inner, "or press Enter", 9, "normal", FAINT, SURFACE).pack(
            pady=(10, 0))


class App(tk.Tk):
    PAGES = ("Dashboard", "Purchases", "Claims", "Reports")

    def __init__(self):
        super().__init__()
        pick_fonts(self)
        style_ttk(self)
        self.title("WarranTie - Product Warranty Management")
        self.configure(bg=BG)
        self.minsize(1060, 720)

        width, height = 1200, 780
        x = (self.winfo_screenwidth() - width) // 2
        y = max((self.winfo_screenheight() - height) // 3, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

        self.topbar = TopBar(self)
        self.topbar.pack(fill="x")
        tk.Frame(self, bg=GOLD_DIM, height=1).pack(fill="x")

        self.container = tk.Frame(self, bg=BG)
        self.container.pack(fill="both", expand=True)


        self.photo = load_photo()
        self.backdrop = (Backdrop(self.container, self.photo)
                         if self.photo is not None else None)

        self.pages = {
            "Dashboard": DashboardPage(self.container, self),
            "Purchases": PurchasesPage(self.container, self),
            "Claims": ClaimsPage(self.container, self),
            "Reports": ReportsPage(self.container, self),
        }
        self.current = None

        self.toast_label = tk.Label(self, font=font(10, "bold"), bg=SURFACE,
                                    padx=18, pady=10, highlightthickness=1)
        self.toast_job = None

        self.show("Dashboard")

        self.welcome = None
        if SHOW_WELCOME:
            self.welcome = WelcomeScreen(self, self.close_welcome)
            self.welcome.place(x=0, y=0, relwidth=1, relheight=1)
            self.welcome.lift()
            self.focus_set()
            self.bind("<Return>", lambda event: self.close_welcome(), add="+")

    def close_welcome(self):
        if self.welcome is not None:
            self.welcome.destroy()
            self.welcome = None

    def show(self, name):
        if self.current:
            self.pages[self.current].place_forget()
        self.current = name
        page = self.pages[name]
        if getattr(page, "full_bleed", False):
            page.place(x=0, y=0, relwidth=1, relheight=1)
        else:
            page.place(x=24, y=18, relwidth=1, relheight=1,
                       width=-48, height=-36)
        self.topbar.set_active(name)
        self.refresh_current()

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
        self.toast_label.configure(
            text=("✓  " if ok else "!  ") + message,
            fg=GOLD_BRIGHT if ok else ERROR_FG,
            highlightbackground=GOLD if ok else BRICK)
        self.toast_label.place(relx=0.5, rely=1.0, y=-26, anchor="s")
        self.toast_label.lift()
        if self.toast_job:
            self.after_cancel(self.toast_job)
        self.toast_job = self.after(3500, self.toast_label.place_forget)
