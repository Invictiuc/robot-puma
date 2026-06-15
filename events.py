import threading
import tkinter as tk
from tkinter import ttk
import pygame
from pygame.locals import *
from OpenGL.GL import *

#limity poruszeń
_LIMITS = {
    "t1":      (-150.0, 150.0),
    "t2":      (  10.0, 135.0),
    "t3":      ( -90.0,  90.0),
    "t4":      (-180.0, 180.0),
    "t5":      (-180.0, 180.0),
    "gripper": (  0.01,  0.04),
    "base_x":  (  -2.0,   2.0),
    "base_y":  (  -2.0,   2.0),
    "lama":    (   0.0,   0.2),
}

_FIELDS = ["t1", "t2", "t3", "t4", "t5", "gripper", "base_x", "base_y", "lama"]

#czytelne nazwy dla panelu sterowania
_LABELS = {
    "t1":      "Przegub 1  (Q/A)    [deg]",
    "t2":      "Przegub 2  (W/S)    [deg]",
    "t3":      "Przegub 3  (E/D)    [deg]",
    "t4":      "Przegub 4  (R/F)    [deg]",
    "t5":      "Przegub 5           [deg]",
    "gripper": "Chwytak    (O/P)",
    "base_x":  "Baza X     (←/→)   [m]",
    "base_y":  "Baza Y     (↑/↓)   [m]",
    "lama":    "Lambda     (shift/ctrl)",
}
#kolejnośc ruchów
_PHASES = [
    ["base_x", "base_y"],
    ["t1", "t2", "t3", "t4", "t5"],
    ["lama"],
    ["gripper"],
]

PHASE_DURATION = 1.5

#ograniczenie wartości do limitów
def _clamp(v, lo, hi):
    return max(lo, min(hi, v))

#wykładzenie ruchu
def _smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)

#klasa ruchów robota, przechowuje wartości aktualne i docelowe
class _State:
    def __init__(self):
        self._lock   = threading.Lock()
        self._cur    = dict(t1=0.0, t2=90.0, t3=0.0, t4=0.0,
                            t5=0.0, gripper=0.02, base_x=0.0, base_y=0.0, lama=0.0)
        self._target = None
        self._go     = threading.Event()

    def get(self):
        with self._lock:
            d = self._cur
            return (d["t1"], d["t2"], d["t3"], d["t4"], d["t5"],
                    d["gripper"], d["base_x"], d["base_y"], d["lama"])

    def set(self, t1, t2, t3, t4, t5, gr, bx, by, la):
        with self._lock:
            self._cur = dict(t1=t1, t2=t2, t3=t3, t4=t4, t5=t5,
                             gripper=gr, base_x=bx, base_y=by, lama=la)

    def set_target(self, **kw):
        with self._lock:
            self._target = dict(kw)
        self._go.set()

    def get_target(self):
        with self._lock:
            return dict(self._target) if self._target else None

    def clear_target(self):
        with self._lock:
            self._target = None
        self._go.clear()

    def is_moving(self):
        return self._go.is_set()


_state = _State()

#klasa panelu sterowania, uruchamia się w osobnym wątku i pozwala na ustawianie pozycji docelowej dla robota
class _Panel:
    def __init__(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        root = self.root = tk.Tk()
        root.title("PUMA — Panel sterowania")
        root.configure(bg="#1e1e1e")
        root.resizable(False, False)

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TScale", background="#1e1e1e", troughcolor="#333", sliderlength=14)

        self._tgt_vars    = {}
        self._tgt_entries = {}
        self._cur_labels  = {}

        tk.Label(root, text="Panel sterowania PUMA", bg="#1e1e1e", fg="#ffffff",
                 font=("Courier New", 12, "bold")).grid(row=0, column=0, columnspan=6,
                                                        pady=(10, 4), padx=12)

        for col, txt in enumerate(["Parametr", "Min", "Cel (suwak)", "Max", "Cel", "Bieżący"]):
            tk.Label(root, text=txt, bg="#1e1e1e", fg="#888",
                     font=("Courier New", 9, "bold")).grid(row=1, column=col, padx=6, pady=2)

        for ri, (key, val) in enumerate(zip(_FIELDS, _state.get()), start=2):
            lo, hi = _LIMITS[key]

            tk.Label(root, text=_LABELS[key], bg="#1e1e1e", fg="#ccc",
                     font=("Courier New", 9), anchor="w", width=24).grid(
                row=ri, column=0, padx=(10, 4), pady=2, sticky="w")

            tk.Label(root, text=f"{lo:.2f}", bg="#1e1e1e", fg="#555",
                     font=("Courier New", 8)).grid(row=ri, column=1, padx=2)

            var = tk.DoubleVar(value=val)
            self._tgt_vars[key] = var
            ttk.Scale(root, from_=lo, to=hi, orient="horizontal", variable=var,
                      length=200, command=lambda v, k=key: self._sync_slider(k)).grid(
                row=ri, column=2, padx=4)

            tk.Label(root, text=f"{hi:.2f}", bg="#1e1e1e", fg="#555",
                     font=("Courier New", 8)).grid(row=ri, column=3, padx=2)

            ent = tk.Entry(root, width=8, bg="#111", fg="#5fc",
                           insertbackground="white", font=("Courier New", 9),
                           relief="flat", highlightthickness=1,
                           highlightbackground="#444", highlightcolor="#aaa")
            ent.insert(0, f"{val:.3f}")
            ent.bind("<Return>",   lambda e, k=key: self._sync_entry(k))
            ent.bind("<FocusOut>", lambda e, k=key: self._sync_entry(k))
            ent.grid(row=ri, column=4, padx=4)
            self._tgt_entries[key] = ent

            lbl = tk.Label(root, text=f"{val:.3f}", bg="#1e1e1e", fg="#aaa",
                           font=("Courier New", 9), width=8, anchor="e")
            lbl.grid(row=ri, column=5, padx=(4, 10))
            self._cur_labels[key] = lbl

        bf = tk.Frame(root, bg="#1e1e1e")
        bf.grid(row=len(_FIELDS)+2, column=0, columnspan=6, pady=10)
        bkw = dict(font=("Courier New", 10, "bold"), relief="flat", cursor="hand2",
                   padx=14, pady=5)
        tk.Button(bf, text="START", bg="#c0392b", fg="white",
                  command=self._start, **bkw).pack(side="left", padx=6)
        tk.Button(bf, text="STOP",  bg="#2c3e50", fg="#aaa",
                  command=self._stop,  **bkw).pack(side="left", padx=6)
        tk.Button(bf, text="RESETUJ", bg="#1e1e1e", fg="#555",
                  command=self._reset, **bkw).pack(side="left", padx=6)

        self._status = tk.StringVar(value="Gotowy")
        tk.Label(root, textvariable=self._status, bg="#111", fg="#5fc",
                 font=("Courier New", 9), anchor="w", width=52).grid(
            row=len(_FIELDS)+3, column=0, columnspan=6,
            sticky="ew", padx=10, pady=(0, 8))

        self._was_moving = False
        self._poll()
        root.mainloop()

    def _sync_slider(self, key):
        lo, hi = _LIMITS[key]
        val = _clamp(self._tgt_vars[key].get(), lo, hi)
        ent = self._tgt_entries[key]
        if self.root.focus_get() != ent:
            ent.delete(0, tk.END)
            ent.insert(0, f"{val:.3f}")

    def _sync_entry(self, key):
        lo, hi = _LIMITS[key]
        try:
            val = _clamp(float(self._tgt_entries[key].get()), lo, hi)
        except ValueError:
            val = self._tgt_vars[key].get()
        self._tgt_vars[key].set(val)
        self._tgt_entries[key].delete(0, tk.END)
        self._tgt_entries[key].insert(0, f"{val:.3f}")

    def _start(self):
        cur = _state.get()
        tgt = {}
        for key in _FIELDS:
            lo, hi = _LIMITS[key]
            try:
                tgt[key] = _clamp(float(self._tgt_entries[key].get()), lo, hi)
            except ValueError:
                tgt[key] = cur[_FIELDS.index(key)]
        _state.set_target(**tgt)

    def _stop(self):
        _state.clear_target()
        self._status.set("Zatrzymano")

    def _reset(self):
        defaults = (0.0, 90.0, 0.0, 0.0, 0.0, 0.02, 0.0, 0.0, 0.0)
        _state.set(*defaults)
        _state.clear_target()
        for key, val in zip(_FIELDS, defaults):
            self._tgt_vars[key].set(val)
            self._tgt_entries[key].delete(0, tk.END)
            self._tgt_entries[key].insert(0, f"{val:.3f}")
        self._status.set("Zresetowano")

    def _poll(self):
        for key, val in zip(_FIELDS, _state.get()):
            self._cur_labels[key].config(text=f"{val:.3f}")
        moving = _state.is_moving()
        if moving:
            self._was_moving = True
            self._status.set("Ruch do celu…")
        elif self._was_moving:
            self._was_moving = False
            self._status.set("Gotowy")
        self.root.after(80, self._poll)


_Panel()

_phase  = 0
_timer  = 0.0
_start  = {}
_target = {}
_active = False
_prev   = False

#funkcja sterująca, obsługuje zarówno ruchy ręczne jak i ruchy do celu ustawionego w panelu
def control(t1, t2, t3, t4, t5, gripper_opening, base_x, base_y,
            SPEED, GRIPPER_SPEED, GRIPPER_CLOSED, GRIPPER_OPEN, BASE_SPEED, lama, dt):

    global _phase, _timer, _start, _target, _active, _prev

    moving = _state.is_moving()

    if moving and not _prev:
        tgt = _state.get_target()
        if tgt:
            _start  = dict(t1=t1, t2=t2, t3=t3, t4=t4, t5=t5,
                           gripper=gripper_opening, base_x=base_x, base_y=base_y, lama=lama)
            _target = tgt
            _phase  = 0
            _timer  = 0.0
            _active = True

    if _active and not moving:
        _active = False

    _prev = moving

    if _active:
        _timer += dt
        cur = dict(t1=t1, t2=t2, t3=t3, t4=t4, t5=t5,
                   gripper=gripper_opening, base_x=base_x, base_y=base_y, lama=lama)

        a = _smoothstep(min(_timer / PHASE_DURATION, 1.0))
        for key in _PHASES[_phase]:
            cur[key] = _start[key] + (_target[key] - _start[key]) * a

        if _timer >= PHASE_DURATION:
            for key in _PHASES[_phase]:
                cur[key] = _target[key]
                _start[key] = _target[key]
            _phase += 1
            _timer  = 0.0
            if _phase >= len(_PHASES):
                _active = False
                _prev   = False
                _state.clear_target()

        t1, t2, t3, t4, t5 = cur["t1"], cur["t2"], cur["t3"], cur["t4"], cur["t5"]
        gripper_opening     = cur["gripper"]
        base_x, base_y      = cur["base_x"], cur["base_y"]
        lama                = cur["lama"]
        _state.set(t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama)
        return t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama
    #ruch ręczny
    keys = pygame.key.get_pressed()
    if keys[pygame.K_q]:      t1              += SPEED        * dt
    if keys[pygame.K_a]:      t1              -= SPEED        * dt
    if keys[pygame.K_w]:      t2              += SPEED        * dt
    if keys[pygame.K_s]:      t2              -= SPEED        * dt
    if keys[pygame.K_e]:      t3              += SPEED        * dt
    if keys[pygame.K_d]:      t3              -= SPEED        * dt
    if keys[pygame.K_r]:      t4              += SPEED        * dt
    if keys[pygame.K_f]:      t4              -= SPEED        * dt
    if keys[pygame.K_o]:      gripper_opening += GRIPPER_SPEED * dt
    if keys[pygame.K_p]:      gripper_opening -= GRIPPER_SPEED * dt
    if keys[pygame.K_UP]:     base_y          += BASE_SPEED   * dt
    if keys[pygame.K_DOWN]:   base_y          -= BASE_SPEED   * dt
    if keys[pygame.K_LEFT]:   base_x          -= BASE_SPEED   * dt
    if keys[pygame.K_RIGHT]:  base_x          += BASE_SPEED   * dt
    if keys[pygame.K_LSHIFT]: lama            += 0.1          * dt
    if keys[pygame.K_LCTRL]:  lama            -= 0.1          * dt
    #ograniczenie wartości do limitów
    t1              = _clamp(t1,              -150,         150)
    t2              = _clamp(t2,                10,         135)
    t3              = _clamp(t3,               -90,          90)
    t4              = _clamp(t4,              -180,         180)
    gripper_opening = _clamp(gripper_opening, GRIPPER_CLOSED, GRIPPER_OPEN)
    base_x          = _clamp(base_x,           -2.0,         2.0)
    base_y          = _clamp(base_y,           -2.0,         2.0)
    lama            = _clamp(lama,              0.0,          0.2)

    _state.set(t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama)
    return t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama

#funkcja rysująca tekst na ekranie, używana do wyświetlania aktualnych wartości parametrów
def draw_text(x, y, text, font, color=(255, 255, 255)):
    surface   = font.render(text, True, color)
    text_data = pygame.image.tostring(surface, "RGBA", True)
    glWindowPos2d(x, y)
    glDrawPixels(surface.get_width(), surface.get_height(),
                 GL_RGBA, GL_UNSIGNED_BYTE, text_data)


def labels(t1, t2, t3, t4, t5, gripper_opening, base_x, base_y,
           SPEED, GRIPPER_SPEED, GRIPPER_CLOSED, GRIPPER_OPEN, BASE_SPEED, lama, dt):

    font  = pygame.font.SysFont("Courier New", 16)
    lines = [
        f"Przegub 1  (Q/A):        {t1:8.2f} deg",
        f"Przegub 2  (W/S):        {t2:8.2f} deg",
        f"Przegub 3  (E/D):        {t3:8.2f} deg",
        f"Przegub 4  (R/F):        {t4:8.2f} deg",
        f"Chwytak    (O/P):        {gripper_opening:8.3f}",
        f"Baza X     (←/→):        {base_x:8.3f}",
        f"Baza Y     (↑/↓):        {base_y:8.3f}",
        f"Lambda     (shift/ctrl): {lama:8.3f}",
        f"Kamera     (1/2/3):      góra/przód/bok",
    ]

    glPushAttrib(GL_ENABLE_BIT)
    glDisable(GL_LIGHTING)
    glDisable(GL_DEPTH_TEST)
    for i, line in enumerate(lines):
        draw_text(10, 25 + i * 22, line, font)
    glPopAttrib()