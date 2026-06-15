import math
import numpy as np
from OpenGL.GLU import gluLookAt

#funkcjie nazywaja sie od tego co robia
class Camera:
    def __init__(
        self,
        azimuth: float = 40.0,
        elevation: float = 25.0,
        distance: float = 3.8,
        target: np.ndarray | None = None,
    ) -> None:
        self.azimuth   = azimuth
        self.elevation = elevation
        self.distance  = distance
        self.target    = target if target is not None else np.array([0.0, 0.0, 0.55])

    def apply(self) -> None:
        eye = self._eye_position()
        gluLookAt(*eye, *self.target, 0, 0, 1)

    def rotate(self, delta_azimuth: float, delta_elevation: float) -> None:
        self.azimuth   += delta_azimuth
        self.elevation  = max(-89.0, min(89.0, self.elevation + delta_elevation))

    def zoom(self, delta: float) -> None:
        self.distance = max(0.5, min(15.0, self.distance - delta))

    def set_view_top(self) -> None:
        self.azimuth   = 90.0
        self.elevation = 89.0

    def set_view_front(self) -> None:
        self.azimuth   = 0.0
        self.elevation = 0.0

    def set_view_side(self) -> None:
        self.azimuth   = 90.0
        self.elevation = 0.0

    def _eye_position(self) -> tuple[float, float, float]:
        az = math.radians(self.azimuth)
        el = math.radians(self.elevation)
        x = self.target[0] + self.distance * math.cos(el) * math.cos(az)
        y = self.target[1] + self.distance * math.cos(el) * math.sin(az)
        z = self.target[2] + self.distance * math.sin(el)
        return x, y, z