"""Dua penggambar untuk display list dari layout.build():
- TkRenderer: kanvas Tk di aplikasi. Hanya memperbarui elemen yang berubah (hemat CPU).
- render_pil(): menggambar ke gambar Pillow, untuk pratinjau dan tes otomatis.
"""
from PIL import Image, ImageDraw

from . import fonts
from .theme import hex_rgb

_PIL_ANCHOR = {"w": "lm", "e": "rm", "center": "mm", "nw": "la", "n": "ma"}


def _nw(x, y, im, anchor):
    if anchor == "center":
        return int(x - im.width / 2), int(y - im.height / 2)
    return int(x), int(y)


def render_pil(ops, W, H, bg):
    canvas = Image.new("RGB", (W, H), hex_rgb(bg))
    d = ImageDraw.Draw(canvas)
    for op in ops:
        kind = op[0]
        if kind == "img":
            _, _, x, y, im, anchor = op
            pos = _nw(x, y, im, anchor)
            if im.mode == "RGBA":
                canvas.paste(im, pos, im)
            else:
                canvas.paste(im, pos)
        elif kind == "rect":
            _, _, x0, y0, x1, y1, color = op
            d.rectangle((x0, y0, x1, y1), fill=hex_rgb(color))
        elif kind == "text":
            _, _, x, y, t, role, px, color, anchor = op
            d.text((x, y), t, font=fonts.pil(role, px), fill=hex_rgb(color), anchor=_PIL_ANCHOR.get(anchor, "lm"))
    return canvas


class TkRenderer:
    def __init__(self, canvas):
        self.c = canvas
        self.items = {}     # key -> (kind, item_id, signature)
        self.photos = {}    # key -> (PIL image object, PhotoImage)

    def clear(self):
        self.c.delete("all")
        self.items.clear()
        self.photos.clear()

    def draw(self, ops, bg):
        from PIL import ImageTk
        if self.c.cget("background") != bg:
            self.c.configure(background=bg)
        seen = set()
        for op in ops:
            kind, key = op[0], op[1]
            seen.add(key)
            old = self.items.get(key)
            if old and old[0] != kind:
                self.c.delete(old[1])
                old = None
            if kind == "img":
                _, _, x, y, im, anchor = op
                cached = self.photos.get(key)
                if not cached or cached[0] is not im:
                    photo = ImageTk.PhotoImage(im)
                    self.photos[key] = (im, photo)
                else:
                    photo = cached[1]
                x, y = _nw(x, y, im, anchor)
                if old:
                    self.c.coords(old[1], x, y)
                    self.c.itemconfigure(old[1], image=photo)
                    self.items[key] = (kind, old[1], None)
                else:
                    iid = self.c.create_image(x, y, image=photo, anchor="nw")
                    self.items[key] = (kind, iid, None)
            elif kind == "rect":
                _, _, x0, y0, x1, y1, color = op
                if old:
                    self.c.coords(old[1], x0, y0, x1, y1)
                    self.c.itemconfigure(old[1], fill=color)
                else:
                    self.items[key] = (kind, self.c.create_rectangle(x0, y0, x1, y1, fill=color, width=0), None)
            elif kind == "text":
                _, _, x, y, t, role, px, color, anchor = op
                sig = (t, role, px, color, anchor)
                if old:
                    self.c.coords(old[1], x, y)
                    if old[2] != sig:
                        self.c.itemconfigure(old[1], text=t, font=fonts.tk(role, px), fill=color, anchor=anchor)
                        self.items[key] = (kind, old[1], sig)
                else:
                    iid = self.c.create_text(x, y, text=t, font=fonts.tk(role, px), fill=color, anchor=anchor)
                    self.items[key] = (kind, iid, sig)
        # urutan tumpukan mengikuti urutan display list
        for op in ops:
            self.c.tag_raise(self.items[op[1]][1])
        for key in [k for k in self.items if k not in seen]:
            self.c.delete(self.items.pop(key)[1])
            self.photos.pop(key, None)
