import sys
import pygame
from pygame.locals import DOUBLEBUF, OPENGL, RESIZABLE, QUIT, KEYDOWN, K_ESCAPE, K_SPACE, K_RETURN
from pygame.locals import MOUSEBUTTONDOWN, MOUSEBUTTONUP, MOUSEMOTION, VIDEORESIZE
from OpenGL.GL import *
from OpenGL.GLU import gluPerspective

from camera import Camera
from events import control, labels
from kinematics import THETA_DEFAULT, forward_kinematics
from primitives import make_cylinder_list, make_sphere_list, make_box_list
from renderer import draw_floor_grid, draw_robot, GRIPPER_SPEED, GRIPPER_CLOSED, GRIPPER_OPEN

WINDOW_W = 1100
WINDOW_H = 700
WINDOW_TITLE = "Robot PUMA"
TARGET_FPS = 60

MODE_IDLE   = "IDLE"
MODE_REC    = "REC"
MODE_RETURN = "RETURN"
MODE_PLAY   = "PLAY"

RETURN_DURATION = 1.5

COLOR_IDLE = (80,  80,  80)
COLOR_REC  = (220, 40,  40)
COLOR_RET  = (220, 160, 40)
COLOR_PLAY = (40,  200, 80)

#funkcjie lerp do interpolacji stanów
def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_state(s0: tuple, s1: tuple, t: float) -> tuple:
    return tuple(lerp(a, b, t) for a, b in zip(s0, s1))


def setup_lighting() -> None:
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    glEnable(GL_NORMALIZE)
    glShadeModel(GL_SMOOTH)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glLightfv(GL_LIGHT0, GL_DIFFUSE,  (0.85, 0.85, 0.80, 1.0))
    glLightfv(GL_LIGHT0, GL_SPECULAR, (0.60, 0.60, 0.60, 1.0))
    glLightfv(GL_LIGHT0, GL_AMBIENT,  (0.18, 0.18, 0.20, 1.0))


def reshape(width: int, height: int) -> None:
    if height == 0:
        height = 1
    glViewport(0, 0, width, height)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(45.0, width / height, 0.05, 100.0)
    glMatrixMode(GL_MODELVIEW)

#informacja o aktualnym trybie pracy i parametrach trybu
def draw_mode_indicator(surface: pygame.Surface, mode: str,
                        recorded_count: int, play_idx: int) -> None:
    W, H = surface.get_size()

    panel_w, panel_h = 260, 70
    panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
    panel.fill((15, 15, 20, 190))

    font_big   = pygame.font.SysFont("monospace", 20, bold=True)
    font_small = pygame.font.SysFont("monospace", 12, bold=True)

    if mode == MODE_IDLE:
        sq_color = COLOR_IDLE
        label    = "PRACA ZWYKLA"
        sublabel = "SPACJA = NAGRYWAJ  ENTER = PLAY"
    elif mode == MODE_REC:
        sq_color = COLOR_REC
        label    = "NAGRYWANIE"
        sublabel = f"klatki: {recorded_count}   SPACJA = STOP"
    elif mode == MODE_RETURN:
        sq_color = COLOR_RET
        label    = "POWROT"
        sublabel = "robot wraca do startu"
    else:
        sq_color = COLOR_PLAY
        label    = "ODTWARZANIE"
        total    = recorded_count if recorded_count else 1
        pct      = int(play_idx / total * 100)
        sublabel = f"{play_idx}/{total}  ({pct}%)  ENTER = STOP"

    pygame.draw.rect(panel, sq_color, (8, 10, 20, 20), border_radius=3)
    txt = font_big.render(label, True, (230, 230, 230))
    panel.blit(txt, (34, 9))

    txt2 = font_small.render(sublabel, True, (160, 160, 160))
    panel.blit(txt2, (8, 36))

    if mode == MODE_PLAY and recorded_count:
        bar_w = panel_w - 16
        pygame.draw.rect(panel, (40, 40, 40), (8, 58, bar_w, 8), border_radius=4)
        fill = int(bar_w * play_idx / recorded_count)
        pygame.draw.rect(panel, COLOR_PLAY, (8, 58, fill, 8), border_radius=4)

    pygame.draw.rect(panel, sq_color, (0, 0, panel_w, panel_h), 1, border_radius=4)
    surface.blit(panel, (W - panel_w - 10, 10))

#główna funckcja programu
def run() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H), DOUBLEBUF | OPENGL | RESIZABLE)
    pygame.display.set_caption(WINDOW_TITLE)

    setup_lighting()
    reshape(WINDOW_W, WINDOW_H)

    dl_cyl = make_cylinder_list()
    dl_sph = make_sphere_list()
    dl_box = make_box_list()

    cam   = Camera()
    clock = pygame.time.Clock()

    dragging   = False
    last_mouse = (0, 0)

    t1, t2, t3, t4, t5 = THETA_DEFAULT

    SPEED = 90
    gripper_opening = GRIPPER_CLOSED
    base_x, base_y  = 0.0, 0.0
    BASE_SPEED = 1.0
    lama = 0

    mode: str           = MODE_IDLE
    recording: list     = []
    play_idx: int       = 0
    return_timer: float = 0.0
    return_start: tuple = ()
    return_target: tuple = ()

    def current_state():
        return (t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama)

    running = True
    while running:
        dt = clock.tick(TARGET_FPS) / 1000.0 #prędkośc ruchu
        W, H = pygame.display.get_surface().get_size()

        for event in pygame.event.get(): #obsługa zdarzeń
            if event.type == QUIT:
                running = False

            elif event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    running = False

                elif event.key == pygame.K_1:
                    cam.set_view_top()
                elif event.key == pygame.K_2:
                    cam.set_view_front()
                elif event.key == pygame.K_3:
                    cam.set_view_side()

                elif event.key == K_SPACE:
                    if mode == MODE_IDLE:
                        mode = MODE_REC
                        recording = []
                    elif mode == MODE_REC:
                        mode = MODE_IDLE

                elif event.key == K_RETURN:
                    if mode in (MODE_IDLE, MODE_REC) and len(recording) > 1:
                        if mode == MODE_REC:
                            mode = MODE_IDLE
                        return_start  = current_state()
                        return_target = recording[0]
                        return_timer  = 0.0
                        play_idx      = 0
                        mode          = MODE_RETURN
                    elif mode in (MODE_PLAY, MODE_RETURN):
                        mode = MODE_IDLE

            elif event.type == VIDEORESIZE:
                reshape(event.w, event.h)

            elif event.type == MOUSEBUTTONDOWN:
                if event.button == 3:
                    dragging = True
                    last_mouse = event.pos
                elif event.button == 4:
                    cam.zoom(0.18)
                elif event.button == 5:
                    cam.zoom(-0.18)

            elif event.type == MOUSEBUTTONUP:
                if event.button == 3:
                    dragging = False

            elif event.type == MOUSEMOTION and dragging:
                dx = event.pos[0] - last_mouse[0]
                dy = event.pos[1] - last_mouse[1]
                cam.rotate(-dx * 0.4, -dy * 0.4)
                last_mouse = event.pos

        if mode == MODE_IDLE: #ruch ręczny
            t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama = control(
                t1, t2, t3, t4, t5, gripper_opening, base_x, base_y,
                SPEED, GRIPPER_SPEED, GRIPPER_CLOSED, GRIPPER_OPEN,
                BASE_SPEED, lama, dt)

        elif mode == MODE_REC: #ruch ręczny + nagrywanie
            t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama = control(
                t1, t2, t3, t4, t5, gripper_opening, base_x, base_y,
                SPEED, GRIPPER_SPEED, GRIPPER_CLOSED, GRIPPER_OPEN,
                BASE_SPEED, lama, dt)
            recording.append(current_state())

        elif mode == MODE_RETURN: #interpolacja do pierwszej klatki nagrania
            return_timer += dt
            alpha = min(return_timer / RETURN_DURATION, 1.0)
            alpha = alpha * alpha * (3.0 - 2.0 * alpha)
            state = lerp_state(return_start, return_target, alpha)
            t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama = state

            if return_timer >= RETURN_DURATION: #po zakończeniu powrotu zaczyna odtwarzać nagranie
                t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama = return_target
                play_idx = 0
                mode     = MODE_PLAY

        elif mode == MODE_PLAY: #odtwarzanie nagrania
            if play_idx < len(recording):
                t1, t2, t3, t4, t5, gripper_opening, base_x, base_y, lama = recording[play_idx]
                play_idx += 1
            else:
                return_start  = current_state()
                return_target = recording[0]
                return_timer  = 0.0
                play_idx      = 0
                mode          = MODE_RETURN

        glClearColor(0.10, 0.12, 0.15, 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()
        cam.apply()
        glLightfv(GL_LIGHT0, GL_POSITION, (5.0, 5.0, 25.0, 1.0))

        frames = forward_kinematics(t1, t2, t3, t4, t5)

        #renderowanie sceny
        glDisable(GL_BLEND)
        glPushMatrix()
        glTranslatef(base_x, base_y, 0.0)
        draw_robot(dl_cyl, dl_sph, dl_box, frames, gripper_opening, lama)
        glPopMatrix()
        glEnable(GL_BLEND)
        draw_floor_grid()

        labels(t1, t2, t3, t4, t5, gripper_opening, base_x, base_y,
               SPEED, GRIPPER_SPEED, GRIPPER_CLOSED, GRIPPER_OPEN, BASE_SPEED, lama, dt)

        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 0))
        draw_mode_indicator(overlay, mode, len(recording), play_idx)

        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, W, H, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()

        glDisable(GL_LIGHTING)
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        #renderowanie nakładki z informacjami o trybie pracy
        overlay_data = pygame.image.tostring(overlay, "RGBA", False)
        tex_id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, tex_id)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, W, H, 0,
                     GL_RGBA, GL_UNSIGNED_BYTE, overlay_data)
        glEnable(GL_TEXTURE_2D)
        glColor4f(1, 1, 1, 1)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 0); glVertex2f(0, 0)
        glTexCoord2f(1, 0); glVertex2f(W, 0)
        glTexCoord2f(1, 1); glVertex2f(W, H)
        glTexCoord2f(0, 1); glVertex2f(0, H)
        glEnd()
        glDisable(GL_TEXTURE_2D)
        glDeleteTextures([tex_id])

        glEnable(GL_DEPTH_TEST)
        glEnable(GL_LIGHTING)

        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()

        pygame.display.flip()

    pygame.quit()
    sys.exit()