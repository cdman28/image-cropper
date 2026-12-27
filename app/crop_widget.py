from PyQt5.QtWidgets import QWidget, QSizePolicy
from PyQt5.QtCore import Qt, QRect, QPoint, pyqtSignal
from PyQt5.QtGui import QPainter, QPen, QColor


class CropWidget(QWidget):
    """이미지를 표시하고 마우스 드래그로 크롭 영역을 선택하는 위젯"""

    cropChanged = pyqtSignal(QRect)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = None          # 원본 QPixmap
        self._scaled = None          # 스케일된 QPixmap
        self._scale = 1.0
        self._ox = 0                 # 이미지 왼쪽 여백
        self._oy = 0                 # 이미지 위쪽 여백
        self._crop = QRect()         # 위젯 좌표 크롭 영역
        self._start = QPoint()
        self._dragging = False
        self._ratio = None           # None=자유, (w,h)=비율 고정
        self.setMinimumSize(400, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.CrossCursor)

    # ── 외부 API ──────────────────────────────────────────────

    def set_image(self, pixmap):
        self._pixmap = pixmap
        self._crop = QRect()
        self._update_scaled()
        self.update()

    def set_aspect_ratio(self, ratio):
        """ratio: None 또는 (width, height) 정수 튜플"""
        self._ratio = ratio
        self._crop = QRect()
        self.update()

    def clear_crop(self):
        self._crop = QRect()
        self.update()

    def get_image_crop_rect(self):
        """현재 크롭 영역을 원본 이미지 좌표 QRect으로 반환"""
        if self._crop.isNull() or self._scale == 0:
            return QRect()
        x = max(0, int((self._crop.x() - self._ox) / self._scale))
        y = max(0, int((self._crop.y() - self._oy) / self._scale))
        w = int(self._crop.width() / self._scale)
        h = int(self._crop.height() / self._scale)
        if self._pixmap:
            w = min(w, self._pixmap.width() - x)
            h = min(h, self._pixmap.height() - y)
        return QRect(x, y, max(1, w), max(1, h))

    # ── Qt 이벤트 ─────────────────────────────────────────────

    def resizeEvent(self, event):
        self._update_scaled()
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(45, 45, 45))

        if not self._scaled:
            p.end()
            return

        p.drawPixmap(self._ox, self._oy, self._scaled)

        if not self._crop.isNull() and self._crop.width() > 2:
            # 선택 외부 어두운 오버레이
            p.fillRect(self._ox, self._oy,
                       self._scaled.width(), self._scaled.height(),
                       QColor(0, 0, 0, 130))

            # 선택 영역 원본 이미지로 복원
            src = QRect(
                int((self._crop.x() - self._ox) / self._scale * self._scale),
                int((self._crop.y() - self._oy) / self._scale * self._scale),
                self._crop.width(),
                self._crop.height(),
            )
            p.drawPixmap(self._crop, self._scaled, self._crop.translated(-self._ox, -self._oy))

            # 테두리
            pen = QPen(QColor(255, 255, 255), 1)
            p.setPen(pen)
            p.drawRect(self._crop)

            # 1/3 그리드
            pen.setColor(QColor(255, 255, 255, 100))
            pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            x1, y1 = self._crop.left(), self._crop.top()
            w, h = self._crop.width(), self._crop.height()
            p.drawLine(x1 + w // 3, y1, x1 + w // 3, y1 + h)
            p.drawLine(x1 + 2 * w // 3, y1, x1 + 2 * w // 3, y1 + h)
            p.drawLine(x1, y1 + h // 3, x1 + w, y1 + h // 3)
            p.drawLine(x1, y1 + 2 * h // 3, x1 + w, y1 + 2 * h // 3)

        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self._pixmap:
            self._start = self._clamp(event.pos())
            self._dragging = True
            self._crop = QRect()
            self.update()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._update_crop(self._clamp(event.pos()))
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self._update_crop(self._clamp(event.pos()))
            if self._crop.width() > 4 and self._crop.height() > 4:
                self.cropChanged.emit(self.get_image_crop_rect())
            self.update()

    # ── 내부 헬퍼 ─────────────────────────────────────────────

    def _update_scaled(self):
        if not self._pixmap:
            return
        sw, sh = self.width(), self.height()
        iw, ih = self._pixmap.width(), self._pixmap.height()
        self._scale = min(sw / iw, sh / ih)
        scaled_w = int(iw * self._scale)
        scaled_h = int(ih * self._scale)
        self._ox = (sw - scaled_w) // 2
        self._oy = (sh - scaled_h) // 2
        self._scaled = self._pixmap.scaled(
            scaled_w, scaled_h, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )

    def _clamp(self, pos):
        """포인트를 이미지 표시 영역 내로 제한"""
        if not self._scaled:
            return pos
        x = max(self._ox, min(pos.x(), self._ox + self._scaled.width()))
        y = max(self._oy, min(pos.y(), self._oy + self._scaled.height()))
        return QPoint(x, y)

    def _update_crop(self, end):
        x1, y1 = self._start.x(), self._start.y()
        x2, y2 = end.x(), end.y()
        w, h = abs(x2 - x1), abs(y2 - y1)

        if self._ratio and w > 0 and h > 0:
            rw, rh = self._ratio
            if w / h > rw / rh:
                w = int(h * rw / rh)
            else:
                h = int(w * rh / rw)

        left = x1 if x2 >= x1 else x1 - w
        top = y1 if y2 >= y1 else y1 - h

        if self._scaled:
            ir = self._ox + self._scaled.width()
            ib = self._oy + self._scaled.height()
            left = max(self._ox, min(left, ir - 1))
            top = max(self._oy, min(top, ib - 1))
            w = min(w, ir - left)
            h = min(h, ib - top)

        self._crop = QRect(left, top, w, h)
