import math
import numpy as np

D1 = 0.60
D2 = 0.2
D3 = 0.10
L1 = 0.30
#bazowe położenie
THETA_DEFAULT = (0.0, -90.0, 0.0, 0.0, 0.0)

def dh(theta_deg: float, alpha_deg: float, r: float, d: float) -> np.ndarray: # skret z, skret x, przesuniecie x, przesuniecie z
    t = math.radians(theta_deg)
    a = math.radians(alpha_deg)
    ct, st = math.cos(t), math.sin(t)
    ca, sa = math.cos(a), math.sin(a)
    #macierz D-H
    return np.array([
        [ct,  -st * ca,   st * sa,  r * ct],
        [st,   ct * ca,  -ct * sa,  r * st],
        [ 0,       sa,        ca,       d  ],
        [ 0,        0,         0,       1  ],
    ], dtype=float)

#macierze przejść dla kolejnych przegubów, opisane tak by uzyskać porządany model robota
def forward_kinematics(t1, t2, t3, t4, t5) -> tuple[np.ndarray, ...]:
    A1 = dh(t1,   90,   0,  D1)
    A2 = dh(t2,  -90,   0,   D2)
    A3 = dh(0,   -90,  0,   L1)
    A4 = dh(t3,  90,  0 ,  D3)
    A5 = dh(t4, 180,   0,   L1)

    T1 = A1
    T2 = T1 @ A2
    T3 = T2 @ A3
    T4 = T3 @ A4
    T5 = T4 @ A5 #mnozenie macierzowe, czyli kolejne przeksztalcenia

    return T1, T2, T3, T4, T5


def get_origin(T: np.ndarray) -> np.ndarray:
    return T[:3, 3]


def get_rotation(T: np.ndarray) -> np.ndarray:
    return T[:3, :3]


if __name__ == "__main__":
    transforms = forward_kinematics(*THETA_DEFAULT)
    names = ["J1", "J2", "J3", "J4", "J5", "TCP"]

    for name, T in zip(names, transforms):
        p = get_origin(T)
        print(f"{name:6s}  xyz = [{p[0]:+.4f}, {p[1]:+.4f}, {p[2]:+.4f}]")