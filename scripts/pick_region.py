#! /usr/bin/env python3

# ruff: noqa: E221, E241, E272

import argparse
from pathlib import Path
from PIL import Image, ImageTk
import tkinter as tk

ZOOM_STEP = 1.25
MIN_SCALE = 0.2
MAX_SCALE = 15.0
DOT_R = 3  # radius of vertex dot in canvas pixels


class ImageSelector:
    def __init__(self, root: tk.Tk, image_path: Path):
        self.root = root

        self.siblings = sorted(image_path.parent.glob(f'*{image_path.suffix}'))
        self.current_index = self.siblings.index(image_path)

        self.image_cache: dict[Path, Image.Image] = {}

        self.scale = 1.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.photo = None
        self.img_id = None
        self.last_render_state = None

        # rectangle selection state
        self.sel_start = None
        self.sel_rect_id = None

        # polygon selection state
        self.poly_points: list[tuple[int, int]] = []  # image coords
        self.poly_dot_ids: list[int] = []             # canvas dot items
        self.poly_line_ids: list[int] = []            # canvas line items
        self.poly_close_ids: tuple[int, int] | None = None  # closing-segment line

        # pan state
        self.pan_last = None

        # mode: 'rect' | 'poly'
        self.mode = 'rect'

        self._build_ui()
        self._load_image(self.siblings[self.current_index], first=True)

    # -- image cache -----------------------------------------------------------

    def _get_image(self, path: Path) -> Image.Image:
        if path not in self.image_cache:
            self.image_cache[path] = Image.open(path)
        return self.image_cache[path]

    def _prefetch_neighbors(self):
        for delta in (-1, +1):
            idx = self.current_index + delta
            if 0 <= idx < len(self.siblings):
                neighbor = self.siblings[idx]
                if neighbor not in self.image_cache:
                    self.root.after_idle(self._get_image, neighbor)

    # -- UI setup --------------------------------------------------------------

    def _build_ui(self):
        self.canvas = tk.Canvas(self.root, bg='#1a1a1a', cursor='crosshair')
        self.canvas.pack(fill=tk.BOTH, expand=True)

        c = self.canvas
        # left-click: selection (rect press / poly click)
        c.bind('<ButtonPress-1>',   self.on_left_press)
        c.bind('<B1-Motion>',       self.on_left_drag)
        c.bind('<ButtonRelease-1>', self.on_left_release)
        # right-click closes polygon (or pans in rect mode)
        c.bind('<ButtonPress-3>',   self.on_right_press)
        c.bind('<B3-Motion>',       self.on_pan_move)
        c.bind('<ButtonRelease-3>', self.on_pan_end)
        # middle-click: pan
        c.bind('<ButtonPress-2>',   self.on_pan_start)
        c.bind('<B2-Motion>',       self.on_pan_move)
        c.bind('<ButtonRelease-2>', self.on_pan_end)

        c.bind('<MouseWheel>',      self.on_mousewheel)
        c.bind('<Button-4>',        self.on_zoom_in)
        c.bind('<Button-5>',        self.on_zoom_out)

        # track mouse motion for live polygon rubber-band
        c.bind('<Motion>',          self.on_mouse_move)

        self.root.bind('<plus>',    lambda e: self.zoom_centre(ZOOM_STEP))
        self.root.bind('<equal>',   lambda e: self.zoom_centre(ZOOM_STEP))
        self.root.bind('<minus>',   lambda e: self.zoom_centre(1 / ZOOM_STEP))
        self.root.bind('f',         lambda e: self.fit_to_window())
        self.root.bind('<Key-0>',   lambda e: self.reset_zoom())
        self.root.bind('<Left>',    lambda e: self.navigate(-1))
        self.root.bind('<Right>',   lambda e: self.navigate(+1))
        self.root.bind('<Escape>',  lambda e: self.cancel_selection())
        self.root.bind('r',         lambda e: self.set_mode('rect'))
        self.root.bind('p',         lambda e: self.set_mode('poly'))
        # backspace removes last polygon vertex
        self.root.bind('<BackSpace>', lambda e: self.poly_undo())

    # -- mode ------------------------------------------------------------------

    def set_mode(self, mode: str):
        self.cancel_selection()
        self.mode = mode
        suffix = "  [RECT  r/p]" if mode == 'rect' else "  [POLY  r/p]"
        self.root.title(self.root.title().split("  [")[0] + suffix)

    # -- image loading / navigation --------------------------------------------

    def _load_image(self, image_path: Path, first: bool = False):
        self.image_path = image_path
        self.stem = image_path.stem
        self.orig_image = self._get_image(image_path)

        self.cancel_selection()

        if first:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            win_w = min(self.orig_image.width,  int(sw * 0.9))
            win_h = min(self.orig_image.height, int(sh * 0.9))
            self.root.geometry(f'{win_w}x{win_h}')
            self.root.after(50, self.fit_to_window)
        else:
            self.render()
            self._update_title_scale()

        self._prefetch_neighbors()

    def navigate(self, direction: int):
        new_index = self.current_index + direction
        if not (0 <= new_index < len(self.siblings)):
            return
        self.current_index = new_index
        self._load_image(self.siblings[self.current_index])

    # -- coord helpers ---------------------------------------------------------

    def canvas_to_image(self, cx: float, cy: float) -> tuple[int, int]:
        return round((cx - self.offset_x) / self.scale), round((cy - self.offset_y) / self.scale)

    def image_to_canvas(self, ix: int, iy: int) -> tuple[float, float]:
        return ix * self.scale + self.offset_x, iy * self.scale + self.offset_y

    def image_clamp(self, x: int, y: int) -> tuple[int, int]:
        return max(0, min(x, self.orig_image.width)), max(0, min(y, self.orig_image.height))

    # -- render ----------------------------------------------------------------

    def render(self):
        if not self.last_render_state or self.last_render_state != (self.image_path, self.scale):
            new_w = max(1, int(self.orig_image.width  * self.scale))
            new_h = max(1, int(self.orig_image.height * self.scale))
            resample = Image.Resampling.NEAREST if self.scale > 1 else Image.Resampling.LANCZOS
            resized = self.orig_image.resize((new_w, new_h), resample)
            self.photo = ImageTk.PhotoImage(resized)
            self.last_render_state = (self.image_path, self.scale)

        if self.img_id is None:
            self.img_id = self.canvas.create_image(self.offset_x, self.offset_y, anchor=tk.NW, image=self.photo)
        else:
            self.canvas.itemconfigure(self.img_id, image=self.photo)
            self.canvas.coords(self.img_id, self.offset_x, self.offset_y)

        self.canvas.tag_lower(self.img_id)
        # redraw overlays so they follow pan/zoom
        self._redraw_poly_overlay()

    def fit_to_window(self):
        self.root.update_idletasks()
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        self.scale = min(cw / self.orig_image.width, ch / self.orig_image.height, 1.0)
        self.offset_x = (cw - self.orig_image.width  * self.scale) / 2
        self.offset_y = (ch - self.orig_image.height * self.scale) / 2
        self.render()
        self._update_title_scale()

    def reset_zoom(self):
        self.root.update_idletasks()
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        self.scale = 1.0
        self.offset_x = (cw - self.orig_image.width)  / 2
        self.offset_y = (ch - self.orig_image.height) / 2
        self.render()
        self._update_title_scale()

    def _update_title_scale(self):
        pct = int(self.scale * 100)
        n   = len(self.siblings)
        idx = self.current_index + 1
        mode_tag = "  [RECT  r/p]" if self.mode == 'rect' else "  [POLY  r/p]"
        self.root.title(f"{self.image_path.name}  [{pct}%]  ({idx}/{n}){mode_tag}")

    # -- zoom ------------------------------------------------------------------

    def _zoom_at(self, cx: float, cy: float, factor: float):
        new_scale = max(MIN_SCALE, min(MAX_SCALE, self.scale * factor))
        if new_scale == self.scale:
            return
        self.offset_x = cx - (cx - self.offset_x) * (new_scale / self.scale)
        self.offset_y = cy - (cy - self.offset_y) * (new_scale / self.scale)
        self.scale = new_scale
        self.render()
        self._update_title_scale()

    def on_zoom_in(self, event: tk.Event):
        self._zoom_at(event.x, event.y, ZOOM_STEP)

    def on_zoom_out(self, event: tk.Event):
        self._zoom_at(event.x, event.y, 1 / ZOOM_STEP)

    def on_mousewheel(self, event: tk.Event):
        factor = ZOOM_STEP if event.delta > 0 else 1 / ZOOM_STEP

        # Accumulate the zoom factor instead of applying immediately
        self._pending_zoom_factor = getattr(self, '_pending_zoom_factor', 1.0) * factor
        self._pending_zoom_x = event.x
        self._pending_zoom_y = event.y

        # Cancel the previous scheduled call if it exists
        if hasattr(self, '_zoom_after_id'):
            self.root.after_cancel(self._zoom_after_id)

        # Schedule a new call
        self._zoom_after_id = self.root.after(50, self._apply_pending_zoom)  # 50ms delay

    def _apply_pending_zoom(self):
        self._zoom_at(self._pending_zoom_x, self._pending_zoom_y, self._pending_zoom_factor)
        self._pending_zoom_factor = 1.0
        del self._zoom_after_id

    def zoom_centre(self, factor: float):
        cx = self.canvas.winfo_width()  / 2
        cy = self.canvas.winfo_height() / 2
        self._zoom_at(cx, cy, factor)

    # -- pan -------------------------------------------------------------------

    def on_pan_start(self, event: tk.Event):
        self.pan_last = (event.x, event.y)
        self.canvas.config(cursor='fleur')

    def on_pan_move(self, event: tk.Event):
        if self.pan_last is None:
            return
        dx = event.x - self.pan_last[0]
        dy = event.y - self.pan_last[1]
        self.offset_x += dx
        self.offset_y += dy
        self.pan_last = (event.x, event.y)
        self.render()

    def on_pan_end(self, event: tk.Event):
        self.pan_last = None
        self.canvas.config(cursor='crosshair')

    # -- dispatcher ------------------------------------------------------------

    def on_left_press(self, event: tk.Event):
        if self.mode == 'rect':
            self._rect_press(event)
        else:
            self._poly_click(event)

    def on_left_drag(self, event: tk.Event):
        if self.mode == 'rect':
            self._rect_drag(event)

    def on_left_release(self, event: tk.Event):
        if self.mode == 'rect':
            self._rect_release(event)

    def on_right_press(self, event: tk.Event):
        if self.mode == 'poly' and self.poly_points:
            self._poly_close(event)
        else:
            self.on_pan_start(event)

    def on_mouse_move(self, event: tk.Event):
        if self.mode == 'poly' and self.poly_points:
            self._poly_rubber_band(event.x, event.y)

    # -- rectangle selection ---------------------------------------------------

    def _clear_sel_rect(self):
        if self.sel_rect_id is not None:
            self.canvas.delete(self.sel_rect_id)
            self.sel_rect_id = None

    def _rect_press(self, event: tk.Event):
        self.sel_start = self.canvas_to_image(event.x, event.y)
        self._clear_sel_rect()

    def _rect_drag(self, event: tk.Event):
        if self.sel_start is None:
            return
        ix0, iy0 = self.sel_start
        ix1, iy1 = self.canvas_to_image(event.x, event.y)

        cx0, cy0 = self.image_to_canvas(ix0, iy0)
        cx1, cy1 = self.image_to_canvas(ix1, iy1)

        self._clear_sel_rect()
        self.sel_rect_id = self.canvas.create_rectangle(cx0, cy0, cx1, cy1, outline='red', width=1.0)

        rx0, rx1 = int(min(ix0, ix1)), int(max(ix0, ix1))
        ry0, ry1 = int(min(iy0, iy1)), int(max(iy0, iy1))
        pct = int(self.scale * 100)
        self.root.title(f"{self.stem}:{rx0},{ry0},{rx1},{ry1}  [{pct}%]")

    def _rect_release(self, event: tk.Event):
        if self.sel_start is None:
            return
        ix0, iy0 = self.sel_start
        ix1, iy1 = self.canvas_to_image(event.x, event.y)

        self._clear_sel_rect()

        rx0, ry0 = self.image_clamp(min(ix0, ix1), min(iy0, iy1))
        rx1, ry1 = self.image_clamp(max(ix0, ix1), max(iy0, iy1))

        result = f"{self.stem}:{rx0},{ry0},{rx1},{ry1}"
        self._copy_and_title(result)
        self.sel_start = None

    # -- polygon selection -----------------------------------------------------

    def _poly_click(self, event: tk.Event):
        ix, iy = self.canvas_to_image(event.x, event.y)
        ix, iy = self.image_clamp(ix, iy)
        if len(self.poly_points) > 2 and self.poly_points[0] == (ix, iy):
            self._poly_close(event)
            return
        if (ix, iy) in self.poly_points:
            return  # cannot self cross
        self.poly_points.append((ix, iy))

        # draw dot
        cx, cy = self.image_to_canvas(ix, iy)
        dot = self.canvas.create_oval(cx - DOT_R, cy - DOT_R, cx + DOT_R, cy + DOT_R,
                                      fill='red', outline='white', width=1)
        self.poly_dot_ids.append(dot)

        # draw segment from previous vertex
        if len(self.poly_points) >= 2:
            px, py = self.poly_points[-2]
            pcx, pcy = self.image_to_canvas(px, py)
            line = self.canvas.create_line(pcx, pcy, cx, cy, fill='red', width=1.0)
            self.poly_line_ids.append(line)

        self._poly_remove_closing_line()

        pct = int(self.scale * 100)
        n_pts = len(self.poly_points)
        self.root.title(f"{self.stem}  [{pct}%]  {n_pts} vertices — right-click to close, Backspace to undo")

    def _poly_remove_closing_line(self):
        if self.poly_close_ids is not None:
            self.canvas.delete(self.poly_close_ids[0])
            self.canvas.delete(self.poly_close_ids[1])
            self.poly_close_ids = None

    def _poly_rubber_band(self, cx: float, cy: float):
        if not self.poly_points:
            return
        x, y = self.canvas_to_image(cx, cy)
        x, y = self.image_clamp(x, y)
        cx, cy = self.image_to_canvas(x, y)
        lx, ly = self.poly_points[-1]
        lcx, lcy = self.image_to_canvas(lx, ly)

        self._poly_remove_closing_line()

        self.poly_close_ids = (
            self.canvas.create_line(lcx, lcy, cx, cy, fill='black', width=1),
            self.canvas.create_line(lcx, lcy, cx, cy, fill='white', width=1, dash=(4, 4))
        )

    def _poly_close(self, _event: tk.Event):
        if len(self.poly_points) < 3:
            return

        self._poly_remove_closing_line()

        pts = self.poly_points
        coords_str = ",".join(f"{x},{y}" for x, y in pts)
        result = f"{self.stem}:{coords_str}"
        self._copy_and_title(result)

        self._clear_poly_overlay()

    def poly_undo(self):
        if not self.poly_points:
            return
        self.poly_points.pop()

        # remove dot
        if self.poly_dot_ids:
            self.canvas.delete(self.poly_dot_ids.pop())

        # remove the segment that led to that vertex
        if self.poly_line_ids:
            self.canvas.delete(self.poly_line_ids.pop())

        # reset rubber-band so it starts from new last vertex
        self._poly_remove_closing_line()

        pct = int(self.scale * 100)
        n_pts = len(self.poly_points)
        if n_pts:
            self.root.title(f"{self.stem}  [{pct}%]  {n_pts} vertices — right-click to close, Backspace to undo")
        else:
            self._update_title_scale()

    def _clear_poly_overlay(self):
        for item_id in self.poly_dot_ids + self.poly_line_ids:
            self.canvas.delete(item_id)
        self._poly_remove_closing_line()
        self.poly_points   = []
        self.poly_dot_ids  = []
        self.poly_line_ids = []

    def _redraw_poly_overlay(self):
        pts = self.poly_points
        # reposition dots
        for i, (ix, iy) in enumerate(pts):
            cx, cy = self.image_to_canvas(ix, iy)
            self.canvas.coords(self.poly_dot_ids[i], cx - DOT_R, cy - DOT_R, cx + DOT_R, cy + DOT_R)
        # reposition edges
        for i, line_id in enumerate(self.poly_line_ids):
            ax, ay = self.image_to_canvas(*pts[i])
            bx, by = self.image_to_canvas(*pts[i + 1])
            self.canvas.coords(line_id, ax, ay, bx, by)
        # rubber-band stays valid until next mouse-move; just delete it
        self._poly_remove_closing_line()

    # -- shared helpers --------------------------------------------------------

    def cancel_selection(self):
        self.sel_start = None
        self._clear_sel_rect()
        self._clear_poly_overlay()

    def _copy_and_title(self, result: str):
        self.root.clipboard_clear()
        self.root.clipboard_append(result)
        self.root.update()
        pct = int(self.scale * 100)
        n   = len(self.siblings)
        idx = self.current_index + 1
        self.root.title(f"Copied: {result}  [{pct}%]  ({idx}/{n})")


class Args(argparse.Namespace):
    image_path: Path


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="helper UI to make BOM regions")
    parser.add_argument('image_path', type=Path, help="BOM image to process")
    args = parser.parse_args(namespace=Args())
    if not args.image_path.is_file():
        raise ValueError(f"file not found: {args.image_path}")

    root = tk.Tk()
    ImageSelector(root, args.image_path)
    root.mainloop()
