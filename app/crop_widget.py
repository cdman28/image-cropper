from PyQt5.QtWidgets import QWidget, QSizePolicy
from PyQt5.QtCore import Qt, QRect, QPoint, pyqtSignal
from PyQt5.QtGui import QPainter, QPen, QColor, QBrush

_HANDLE_R = 5        # 핸들 반지름(px)
_MAX_HIST = 20       # 최대 히스토리 단계

# (핸들 이름, x비율, y비율, 커서)
_HANDLES = [
    ('TL', 0.0, 0.0, Qt.SizeFDiagCursor),
    ('TC', 0.5, 0.0, Qt.SizeVerCursor),
    ('TR', 1.0, 0.0, Qt.SizeBDiagCursor),
    ('ML', 0.0, 0.5, Qt.SizeHorCursor),
    ('MR', 1.0, 0.5, Qt.SizeHorCursor),
    ('BL', 0.0, 1.0, Qt.SizeBDiagCursor),
    ('BC', 0.5, 1.0, Qt.SizeVerCursor),
    ('BR', 1.0, 1.0, Qt.SizeFDiagCursor),
]
_CORNER_HANDLES = {'TL', 'TR', 'BL', 'BR'}


class CropWidget(QWidget):
    """이미지를 표시하고 마우스 드래그로 크롭 영역을 선택·조정하는 위젯"""

    cropChanged = pyqtSignal(QRect)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = None      # 원본 QPixmap
        self._scaled = None      # 스케일된 QPixmap
        self._scale = 1.0
        self._ox = 0             # 이미지 왼쪽 여백
        self._oy = 0             # 이미지 위쪽 여백

        self._crop = QRect()     # 현재 크롭 영역 (위젯 좌표)
        self._ratio = None       # None=자유, (w,h)=비율 고정

        # 드래그 상태
        self._drag_mode = None   # 'new' | 'move' | 'handle'
        self._drag_start = QPoint()
        self._snap = QRect()     # 드래그 시작 시 크롭 스냅샷
        self._active_handle = None

        # 미리보기 모드
        self._preview = False
        self._preview_px = None

        # 되돌리기 히스토리
        self._history: list[QRect] = []

        # 기본 크롭 모드: 이미지 전체를 감싸는 영역 자동 유지 (resize 시도 재설정)
        self._full_crop_mode = False

        self.setMinimumSize(400, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)

    # ── 외부 API ──────────────────────────────────────────────

    def set_image(self, pixmap):
        self._pixmap = pixmap
        self._crop = QRect()
        self._history.clear()
        self._preview = False
        self._preview_px = None
        self._full_crop_mode = True   # 이미지 로드 시 전체 크롭 모드 활성화
        self._update_scaled()
        self._set_full_crop()
        self.update()

    def set_aspect_ratio(self, ratio):
        """ratio: None 또는 (w, h). 비율 선택 시 중앙에 자동 크롭 가이드 표시."""
        self._ratio = ratio
        self._preview = False
        self._preview_px = None
        if ratio is not None and self._scaled:
            self._auto_place()
        else:
            self._crop = QRect()
        self.update()

    def clear_crop(self):
        self._push_history()
        self._crop = QRect()
        self._full_crop_mode = False  # 명시적 초기화이므로 기본 크롭 모드 해제
        self._preview = False
        self._preview_px = None
        self.update()

    def undo(self):
        """Ctrl+Z: 이전 크롭 상태로 복구"""
        if not self._history:
            return
        self._crop = self._history.pop()
        self._preview = False
        self._preview_px = None
        self.update()
        if not self._crop.isNull():
            self.cropChanged.emit(self.get_image_crop_rect())

    def get_image_crop_rect(self) -> QRect:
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
        if self._scaled:
            if self._full_crop_mode:
                # 기본 크롭 모드: resize 시 전체 이미지로 크롭 영역 재설정
                self._set_full_crop()
            elif self._ratio is not None and not self._crop.isNull():
                # 비율 고정 모드: 비율 유지하며 중앙 재배치
                self._auto_place()
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(45, 45, 45))

        if not self._scaled:
            p.end()
            return

        # ── 미리보기 모드 ─────────────────────────
        if self._preview and self._preview_px:
            pw, ph = self._preview_px.width(), self._preview_px.height()
            sc = min(self.width() / pw, self.height() / ph)
            sw, sh = int(pw * sc), int(ph * sc)
            ox, oy = (self.width() - sw) // 2, (self.height() - sh) // 2
            p.drawPixmap(ox, oy,
                         self._preview_px.scaled(sw, sh, Qt.KeepAspectRatio,
                                                 Qt.SmoothTransformation))
            p.setPen(QColor(255, 255, 255, 180))
            p.drawText(self.rect().adjusted(0, 8, 0, 0),
                       Qt.AlignTop | Qt.AlignHCenter,
                       "더블클릭하면 편집 모드로 돌아갑니다")
            p.end()
            return

        # ── 편집 모드 ─────────────────────────────
        p.drawPixmap(self._ox, self._oy, self._scaled)

        if not self._crop.isNull() and self._crop.width() > 2:
            # 선택 외부 오버레이
            p.fillRect(self._ox, self._oy,
                       self._scaled.width(), self._scaled.height(),
                       QColor(0, 0, 0, 130))
            # 선택 영역 원본 복원
            p.drawPixmap(self._crop, self._scaled,
                         self._crop.translated(-self._ox, -self._oy))
            # 테두리
            p.setPen(QPen(QColor(255, 255, 255), 1))
            p.drawRect(self._crop)
            # 1/3 그리드
            p.setPen(QPen(QColor(255, 255, 255, 100), 1, Qt.DashLine))
            x1, y1 = self._crop.left(), self._crop.top()
            w, h = self._crop.width(), self._crop.height()
            p.drawLine(x1 + w // 3, y1, x1 + w // 3, y1 + h)
            p.drawLine(x1 + 2 * w // 3, y1, x1 + 2 * w // 3, y1 + h)
            p.drawLine(x1, y1 + h // 3, x1 + w, y1 + h // 3)
            p.drawLine(x1, y1 + 2 * h // 3, x1 + w, y1 + 2 * h // 3)
            # 핸들
            self._draw_handles(p)

        p.end()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or not self._pixmap or self._preview:
            return
        pos = event.pos()
        handle = self._hit_handle(pos)

        if handle:
            self._push_history()
            self._full_crop_mode = False  # 사용자가 직접 핸들 조작 시 해제
            self._drag_mode = 'handle'
            self._active_handle = handle
            self._snap = QRect(self._crop)
            self._drag_start = pos
        elif not self._crop.isNull() and self._crop.contains(pos):
            self._push_history()
            self._full_crop_mode = False  # 사용자가 직접 이동 시 해제
            self._drag_mode = 'move'
            self._snap = QRect(self._crop)
            self._drag_start = pos
            self.setCursor(Qt.ClosedHandCursor)
        else:
            self._push_history()
            self._full_crop_mode = False  # 사용자가 새로 드래그 시 해제
            self._drag_mode = 'new'
            self._drag_start = self._clamp(pos)
            self._crop = QRect()

        self.update()

    def mouseMoveEvent(self, event):
        if self._preview:
            return
        pos = event.pos()

        if self._drag_mode == 'new':
            self._calc_new_crop(self._clamp(pos))
            self.update()
        elif self._drag_mode == 'move':
            self._do_move(pos)
            self.update()
        elif self._drag_mode == 'handle':
            self._do_handle_resize(pos)
            self.update()
        else:
            # 커서 갱신
            handle = self._hit_handle(pos)
            if handle:
                cur = next(c for n, _, _, c in _HANDLES if n == handle)
                self.setCursor(cur)
            elif not self._crop.isNull() and self._crop.contains(pos):
                self.setCursor(Qt.SizeAllCursor)
            else:
                self.setCursor(Qt.CrossCursor)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self._preview:
            return
        if self._drag_mode == 'new':
            self._calc_new_crop(self._clamp(event.pos()))
            if self._crop.width() > 4 and self._crop.height() > 4:
                self.cropChanged.emit(self.get_image_crop_rect())
        elif self._drag_mode in ('move', 'handle'):
            self.cropChanged.emit(self.get_image_crop_rect())

        self._drag_mode = None
        self._active_handle = None
        self.setCursor(Qt.CrossCursor)
        self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.LeftButton:
            return

        if self._preview:
            # 미리보기 → 편집 복귀
            self._preview = False
            self._preview_px = None
            self._drag_mode = None
            self.update()
            return

        if not self._crop.isNull() and self._crop.contains(event.pos()):
            self._drag_mode = None   # 직전 press에서 시작된 드래그 취소
            self._show_preview()

    # ── 내부 헬퍼 ─────────────────────────────────────────────

    def _update_scaled(self):
        if not self._pixmap:
            return
        sw, sh = self.width(), self.height()
        iw, ih = self._pixmap.width(), self._pixmap.height()
        self._scale = min(sw / iw, sh / ih)
        sw2 = int(iw * self._scale)
        sh2 = int(ih * self._scale)
        self._ox = (sw - sw2) // 2
        self._oy = (sh - sh2) // 2
        self._scaled = self._pixmap.scaled(
            sw2, sh2, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )

    def _set_full_crop(self):
        """스케일된 이미지 전체를 크롭 영역으로 설정"""
        if not self._scaled:
            return
        self._crop = QRect(self._ox, self._oy,
                           self._scaled.width(), self._scaled.height())
        self.cropChanged.emit(self.get_image_crop_rect())

    def _clamp(self, pos: QPoint) -> QPoint:
        if not self._scaled:
            return pos
        x = max(self._ox, min(pos.x(), self._ox + self._scaled.width()))
        y = max(self._oy, min(pos.y(), self._oy + self._scaled.height()))
        return QPoint(x, y)

    def _push_history(self):
        if len(self._history) >= _MAX_HIST:
            self._history.pop(0)
        self._history.append(QRect(self._crop))

    def _auto_place(self):
        """비율에 맞춰 이미지 중앙에 최대 크롭 영역 자동 배치"""
        if not self._scaled or not self._ratio:
            return
        rw, rh = self._ratio
        iw, ih = self._scaled.width(), self._scaled.height()
        if iw / ih > rw / rh:
            ch = ih
            cw = int(ch * rw / rh)
        else:
            cw = iw
            ch = int(cw * rh / rw)
        cx = self._ox + (iw - cw) // 2
        cy = self._oy + (ih - ch) // 2
        self._crop = QRect(cx, cy, cw, ch)
        self.cropChanged.emit(self.get_image_crop_rect())

    def _handle_pts(self) -> dict:
        """8개 핸들의 중심 위젯 좌표 반환"""
        if self._crop.isNull():
            return {}
        x1, y1 = self._crop.left(), self._crop.top()
        x2, y2 = self._crop.right(), self._crop.bottom()
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        return {
            'TL': QPoint(x1, y1), 'TC': QPoint(cx, y1), 'TR': QPoint(x2, y1),
            'ML': QPoint(x1, cy),                         'MR': QPoint(x2, cy),
            'BL': QPoint(x1, y2), 'BC': QPoint(cx, y2), 'BR': QPoint(x2, y2),
        }

    def _active_handle_names(self) -> list:
        """현재 비율 모드에 따라 활성 핸들 목록 반환"""
        if self._ratio is None:
            return [n for n, *_ in _HANDLES]
        return list(_CORNER_HANDLES)

    def _hit_handle(self, pos: QPoint) -> str | None:
        pts = self._handle_pts()
        for name in self._active_handle_names():
            hp = pts.get(name)
            if hp and abs(pos.x() - hp.x()) <= _HANDLE_R + 2 and \
                      abs(pos.y() - hp.y()) <= _HANDLE_R + 2:
                return name
        return None

    def _draw_handles(self, p: QPainter):
        pts = self._handle_pts()
        p.setPen(QPen(QColor(60, 60, 60), 1))
        p.setBrush(QBrush(QColor(255, 255, 255)))
        for name in self._active_handle_names():
            hp = pts.get(name)
            if hp:
                p.drawRect(hp.x() - _HANDLE_R, hp.y() - _HANDLE_R,
                           _HANDLE_R * 2, _HANDLE_R * 2)

    def _calc_new_crop(self, end: QPoint):
        x1, y1 = self._drag_start.x(), self._drag_start.y()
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

    def _do_move(self, pos: QPoint):
        dx = pos.x() - self._drag_start.x()
        dy = pos.y() - self._drag_start.y()
        nx = self._snap.x() + dx
        ny = self._snap.y() + dy
        w, h = self._snap.width(), self._snap.height()
        if self._scaled:
            nx = max(self._ox, min(nx, self._ox + self._scaled.width() - w))
            ny = max(self._oy, min(ny, self._oy + self._scaled.height() - h))
        self._crop = QRect(nx, ny, w, h)

    def _do_handle_resize(self, pos: QPoint):
        """핸들 드래그로 크롭 영역 크기 조정 (비율 고정 지원)"""
        dx = pos.x() - self._drag_start.x()
        dy = pos.y() - self._drag_start.y()
        x1, y1 = self._snap.left(), self._snap.top()
        x2, y2 = self._snap.right(), self._snap.bottom()
        h = self._active_handle

        # 각 핸들에 따라 해당 엣지 이동
        if 'L' in h:
            x1 += dx
        if 'R' in h:
            x2 += dx
        if 'T' in h:
            y1 += dy
        if 'B' in h:
            y2 += dy

        # 비율 고정: 모서리 핸들에만 적용
        if self._ratio and h in _CORNER_HANDLES:
            rw, rh = self._ratio
            w = abs(x2 - x1)
            hh = abs(y2 - y1)
            if w / max(hh, 1) > rw / rh:
                new_h = int(w * rh / rw)
                y1 = y2 - new_h if 'T' in h else y1
                y2 = y1 + new_h if 'B' in h else y2
            else:
                new_w = int(hh * rw / rh)
                x1 = x2 - new_w if 'L' in h else x1
                x2 = x1 + new_w if 'R' in h else x2

        # 최소 크기 보장
        if x2 - x1 < 4:
            if 'L' in h:
                x1 = x2 - 4
            else:
                x2 = x1 + 4
        if y2 - y1 < 4:
            if 'T' in h:
                y1 = y2 - 4
            else:
                y2 = y1 + 4

        # 이미지 범위 클램핑
        if self._scaled:
            x1 = max(self._ox, x1)
            y1 = max(self._oy, y1)
            x2 = min(self._ox + self._scaled.width(), x2)
            y2 = min(self._oy + self._scaled.height(), y2)

        if x2 > x1 and y2 > y1:
            self._crop = QRect(x1, y1, x2 - x1, y2 - y1)

    def _show_preview(self):
        """크롭 결과를 미리보기 모드로 전환"""
        img_rect = self.get_image_crop_rect()
        if img_rect.isNull() or not self._pixmap:
            return
        self._preview_px = self._pixmap.copy(img_rect)
        self._preview = True
        self.update()
