#!/usr/bin/env python3
import time
import queue
import threading
from pynput import mouse

from Xlib import X, display
from Xlib.ext import shape

# Visual tuning
COLOR_NAME = "yellow"
LINE_THICKNESS = 6       # ring thickness in px
R_START = 8              # starting radius
R_END = 80               # ending radius
R_STEP = 6               # radius step per frame
FRAME_DELAY = 0.012      # seconds per frame

clicks = queue.Queue()

def x11_worker():
    d = display.Display()
    root = d.screen().root
    cmap = d.screen().default_colormap
    yellow = cmap.alloc_named_color(COLOR_NAME).pixel

    while True:
        x, y = clicks.get()  # blocking
        try:
            animate_ripple(d, root, yellow, x, y)
        except Exception:
            # Don't die if something goes wrong once
            pass

def animate_ripple(d, root, fg_pixel, x, y):
    # We will create ONE window per click and resize/reshape it per frame.
    # The window is SHAPED like a ring, so there is no "box" to see.
    # We also set INPUT shape to empty (click-through).

    # Create a tiny initial window; we'll resize/reshape each frame.
    win = root.create_window(
        0, 0, 1, 1, 0,
        X.CopyFromParent,
        X.InputOutput,
        X.CopyFromParent,
        background_pixel=0,
        border_pixel=0,
        override_redirect=True,     # bypass WM decorations
        event_mask=0
    )

    # Keep it above
    try:
        win.configure(stack_mode=X.Above)
    except Exception:
        pass

    # GC for painting window contents
    gc = win.create_gc(foreground=fg_pixel)

    for r in range(R_START, R_END + 1, R_STEP):
        size = (r * 2) + 2
        left = int(x - size / 2)
        top  = int(y - size / 2)

        # Resize/move window
        win.configure(x=left, y=top, width=size, height=size)
        win.map()
        d.sync()

        # Build 1-bit mask pixmap that defines the *ring* shape
        mask = root.create_pixmap(size, size, 1)

        gc_on = mask.create_gc(foreground=1, background=0)
        gc_off = mask.create_gc(foreground=0, background=0)

        # Clear mask to 0
        mask.fill_rectangle(gc_off, 0, 0, size, size)

        # Outer circle (set bits to 1)
        mask.fill_arc(gc_on, 0, 0, size, size, 0, 360 * 64)

        # Inner circle (cut hole -> set bits back to 0)
        inner = max(0, size - (LINE_THICKNESS * 2))
        inner_off = LINE_THICKNESS
        if inner > 0:
            mask.fill_arc(gc_off, inner_off, inner_off, inner, inner, 0, 360 * 64)

        # Apply ring shape to window bounding region
        win.shape_mask(shape.SO.Set, shape.SK.Bounding, 0, 0, mask)

        # Make the window CLICK-THROUGH by setting INPUT shape to empty
        empty = root.create_pixmap(size, size, 1)
        empty_gc = empty.create_gc(foreground=0, background=0)
        empty.fill_rectangle(empty_gc, 0, 0, size, size)
        win.shape_mask(shape.SO.Set, shape.SK.Input, 0, 0, empty)

        # Paint (fill full window; only ring pixels are visible due to shape)
        win.clear_area()
        win.fill_rectangle(gc, 0, 0, size, size)

        d.sync()

        # Cleanup per-frame pixmaps
        try:
            mask.free()
            empty.free()
        except Exception:
            pass

        time.sleep(FRAME_DELAY)

    # Done
    try:
        win.unmap()
        win.destroy()
        d.sync()
    except Exception:
        pass

def on_click(x, y, button, pressed):
    if pressed:
        clicks.put((int(x), int(y)))

def main():
    # Start X11 painter thread (only this thread touches Xlib)
    t = threading.Thread(target=x11_worker, daemon=True)
    t.start()

    # Mouse listener in main thread
    with mouse.Listener(on_click=on_click) as listener:
        listener.join()

if __name__ == "__main__":
    main()