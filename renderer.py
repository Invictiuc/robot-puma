import numpy as np
from OpenGL.GL import *
from OpenGL.GLU import *
from kinematics import get_origin

GRIPPER_OPEN   = 0.04
GRIPPER_CLOSED = 0.01
GRIPPER_SPEED  = 0.04

#funkcjie nazywaja sie od tego co robia
def set_material(rgb, shininess=60):
    r, g, b = rgb
    glDisable(GL_COLOR_MATERIAL)
    glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  (r*0.3, g*0.3, b*0.3, 1.0))
    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  (r,     g,     b,     1.0))
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.6,   0.6,   0.6,   1.0))
    glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, shininess)


def mult_matrix(T):
    glMultMatrixf(T.T.astype(np.float32))


def draw_cylinder(p0, p1, radius, dl):
    vec = p1 - p0
    length = np.linalg.norm(vec)
    if length < 1e-6:
        return
    unit = vec / length
    z    = np.array([0.0, 0.0, 1.0])
    axis = np.cross(z, unit)
    alen = np.linalg.norm(axis)
    if alen < 1e-6:
        angle, axis = 0.0, np.array([1.0, 0.0, 0.0])
    else:
        angle = np.degrees(np.arcsin(min(alen, 1.0)))
        if np.dot(z, unit) < 0:
            angle = 180.0 - angle
        axis = axis / alen
    glPushMatrix()
    glTranslatef(*p0)
    glRotatef(angle, *axis)
    glScalef(radius, radius, length)
    glCallList(dl)
    glPopMatrix()


def draw_sphere(pos, radius, dl):
    glPushMatrix()
    glTranslatef(*pos)
    glScalef(radius, radius, radius)
    glCallList(dl)
    glPopMatrix()


def draw_box(pos, scale, dl):
    glPushMatrix()
    glTranslatef(*pos)
    glScalef(*scale)
    glCallList(dl)
    glPopMatrix()

#rysuje osie lokalnego układu współrzędnych
def draw_axes(length=0.18):
    glDisable(GL_LIGHTING)
    glLineWidth(2.0)
    glBegin(GL_LINES)
    glColor3f(1.00, 0.15, 0.15); glVertex3f(0,0,0); glVertex3f(length,0,0)
    glColor3f(0.15, 0.85, 0.15); glVertex3f(0,0,0); glVertex3f(0,length,0)
    glColor3f(0.25, 0.55, 1.00); glVertex3f(0,0,0); glVertex3f(0,0,length)
    glEnd()
    glEnable(GL_LIGHTING)


def draw_floor_grid(size=2.2):
    glDisable(GL_COLOR_MATERIAL)
    glMaterialfv(GL_FRONT, GL_AMBIENT,   [0.2, 0.2, 0.2, 1.0])
    glMaterialfv(GL_FRONT, GL_DIFFUSE,   [0.4, 0.4, 0.45,1.0])
    glMaterialfv(GL_FRONT, GL_SPECULAR,  [0.9, 0.9, 0.9, 1.0])
    glMaterialfv(GL_FRONT, GL_SHININESS, [64.0])
    glBegin(GL_QUADS)
    glNormal3f(0,0,1)
    glVertex3f(-size,-size,0); glVertex3f(size,-size,0)
    glVertex3f( size, size,0); glVertex3f(-size, size,0)
    glEnd()
    glEnable(GL_COLOR_MATERIAL)
    glDisable(GL_LIGHTING)
    glColor4f(0.2, 0.2, 0.2, 0.5)
    glLineWidth(1.0)
    n = int(size / 0.5)
    glBegin(GL_LINES)
    for i in range(-n, n+1):
        glVertex3f(i*0.5,-size,0.001); glVertex3f(i*0.5, size,0.001)
        glVertex3f(-size,i*0.5,0.001); glVertex3f( size,i*0.5,0.001)
    glEnd()
    glEnable(GL_LIGHTING)


def draw_gripper(T_tcp, gripper_opening, dl_box, lama):
    offset = gripper_opening
    T_shifted = T_tcp.copy()
    T_shifted[:3, 3] = T_tcp[:3, 3] - T_tcp[:3, 2] * lama

    glPushMatrix()
    mult_matrix(T_shifted)

    set_material((0.25, 0.25, 0.28), shininess=80)
    draw_box((0, 0, 0),          (0.04, 0.10, 0.03), dl_box)

    set_material((0.75, 0.18, 0.12), shininess=90)
    draw_box((0,  offset, -0.045), (0.025, 0.018, 0.06), dl_box)
    draw_box((0, -offset, -0.045), (0.025, 0.018, 0.06), dl_box)

    set_material((0.08, 0.08, 0.08), shininess=20)
    draw_box((0,  offset - 0.010, -0.045), (0.026, 0.004, 0.058), dl_box)
    draw_box((0, -offset + 0.010, -0.045), (0.026, 0.004, 0.058), dl_box)

    glPopMatrix()


def draw_robot(dl_cyl, dl_sph, dl_box, frames, gripper_opening, lama):
    T1, T2, T3, T4, T5 = frames
    p0 = np.array([0.0, 0.0, 0.0])
    p1, p2, p3, p4, p5 = (get_origin(T) for T in frames)
    
    p5_extended = p5 - T5[:3, 2] * lama  

    links = [
        (p0, p1, 0.065, (0.20, 0.38, 0.72)),
        (p1, p2, 0.050, (0.18, 0.52, 0.62)),
        (p2, p3, 0.040, (0.20, 0.38, 0.72)),
        (p3, p4, 0.030, (0.18, 0.52, 0.62)),
        (p4, p5_extended, 0.025, (0.24, 0.65, 0.72)),  # ← wydłużony
    ]
    joints = [
        (p1, 0.065), (p2, 0.050), (p3, 0.040), (p4, 0.030),
    ]

    # stopa
    set_material((0.15, 0.15, 0.17), shininess=40)
    draw_box((p0[0], p0[1], p0[2] + 0.04), (0.28, 0.28, 0.08), dl_box)


    for p_s, p_e, r, col in links:
        set_material(col)
        draw_cylinder(p_s, p_e, r, dl_cyl)

    for pos, r in joints:
        set_material((0.85, 0.42, 0.08), shininess=90)
        draw_sphere(pos, r, dl_sph)

    for T in (T1, T2, T3, T4, T5):
        glPushMatrix()
        mult_matrix(T)
        draw_axes()
        glPopMatrix()

    draw_gripper(T5, gripper_opening, dl_box, lama)