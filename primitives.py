from OpenGL.GL import *
from OpenGL.GLU import *

#funkcja tworzy główny cylinder z którego składa sie robot
def make_cylinder_list(segments: int = 48) -> int: # zwezajacy sie cylinder, imitujacy poloczone ramiona
    dl = glGenLists(1)
    glNewList(dl, GL_COMPILE)
    quad = gluNewQuadric()
    gluQuadricNormals(quad, GLU_SMOOTH)
    gluQuadricTexture(quad, GL_TRUE)
    gluCylinder(quad, 1.0, 0.92, 1.0, segments, 4)
    glPushMatrix()
    glRotatef(180, 1, 0, 0)
    gluDisk(quad, 0.0, 1.0, segments, 4)
    glPopMatrix()
    glTranslatef(0, 0, 1)
    gluDisk(quad, 0.0, 0.92, segments, 4)
    glEndList()
    return dl

#tworzy sfere imitującą stawy robota
def make_sphere_list(segments: int = 40) -> int: #stawy
    dl = glGenLists(1)
    glNewList(dl, GL_COMPILE)
    quad = gluNewQuadric()
    gluQuadricNormals(quad, GLU_SMOOTH)
    gluQuadricTexture(quad, GL_TRUE)
    gluSphere(quad, 1.0, segments, segments)
    glEndList()
    return dl


def make_box_list() -> int: 
    dl = glGenLists(1)
    glNewList(dl, GL_COMPILE)

    verts = [
        (-0.5, -0.5, -0.5), ( 0.5, -0.5, -0.5),
        ( 0.5,  0.5, -0.5), (-0.5,  0.5, -0.5),
        (-0.5, -0.5,  0.5), ( 0.5, -0.5,  0.5),
        ( 0.5,  0.5,  0.5), (-0.5,  0.5,  0.5),
    ]
    faces = [
        (0, 1, 2, 3), (4, 5, 6, 7),
        (0, 1, 5, 4), (2, 3, 7, 6),
        (1, 2, 6, 5), (0, 3, 7, 4),
    ]
    normals = [
        ( 0,  0, -1), ( 0,  0,  1),
        ( 0, -1,  0), ( 0,  1,  0),
        ( 1,  0,  0), (-1,  0,  0),
    ]

    
    glBegin(GL_QUADS)
    for face, normal in zip(faces, normals):
        glNormal3f(*normal)
        for vi in face:
            v = list(verts[vi])
            for i in range(3):
                if normal[i] == 0:
                    v[i] = max(-0.5, min(0.5, v[i]))
            glVertex3f(*v)
    glEnd()

    glEndList()
    return dl