import os
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QComboBox, QSlider, QFileDialog,
    QGroupBox, QMessageBox, QAction, QSpinBox, QButtonGroup,
)
from PyQt5.QtCore import Qt, QRect
from PyQt5.QtGui import QPixmap, QKeySequence

from app import APP_TITLE
from app.crop_widget import CropWidget
from app.image_handler import ImageHandler
from app.context_menu import ContextMenuManager

# 비율 프리셋: (표시명, base_ratio 또는 None/"custom")
# base_ratio는 항상 가로 기준. 세로 선택 시 w·h 교환 적용.
_RATIO_PRESETS = [
    ("자유 (제한 없음)", None),
    ("1:1 (정사각형)", (1, 1)),
    ("4:3", (4, 3)),
    ("16:9", (16, 9)),
    ("2:3", (2, 3)),
    ("3:2", (3, 2)),
    ("커스텀", "custom"),
]

_IMAGE_FILTER = "이미지 파일 (*.jpg *.jpeg *.png *.bmp *.webp *.tiff *.gif);;모든 파일 (*.*)"
_SAVE_FILTER = "JPEG (*.jpg *.jpeg);;PNG (*.png);;WebP (*.webp);;BMP (*.bmp);;모든 파일 (*.*)"


def _shorten_path(path: str, max_len: int = 36) -> str:
    """긴 폴더 경로를 '드라이브:\\...\\끝 2단계' 형식으로 축약"""
    if len(path) <= max_len:
        return path
    sep = os.sep
    parts = [p for p in path.split(sep) if p]  # 빈 문자열 제거
    if len(parts) <= 2:
        return path
    drive = parts[0]           # 예: 'D:'
    tail = sep.join(parts[-2:])  # 예: '사진\\여름여행'
    short = f"{drive}{sep}...{sep}{tail}"
    return short if len(short) <= max_len else f"...{sep}{parts[-1]}"


class MainWindow(QMainWindow):
    def __init__(self, image_path: str | None = None):
        super().__init__()
        self._handler = ImageHandler()
        self._ctx = ContextMenuManager()
        self._image_path: str | None = None
        self._crop_rect = QRect()
        self._unsaved = False   # 크롭 영역이 변경되었으나 미저장 상태

        self._build_ui()
        self._build_menu()

        if image_path and os.path.isfile(image_path):
            self._load_image(image_path)

    # ── UI 구성 ───────────────────────────────────────────────

    def _build_ui(self):
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(900, 600)
        self.resize(1120, 700)

        center = QWidget()
        self.setCentralWidget(center)
        row = QHBoxLayout(center)
        row.setContentsMargins(6, 6, 6, 6)
        row.setSpacing(6)

        self._crop_widget = CropWidget()
        self._crop_widget.cropChanged.connect(self._on_crop_changed)
        row.addWidget(self._crop_widget, stretch=1)
        row.addWidget(self._build_panel())

        self.statusBar().showMessage("이미지를 열어주세요 (파일 메뉴 또는 이미지 열기 버튼)")

    def _build_panel(self) -> QWidget:
        panel = QWidget()
        panel.setFixedWidth(230)
        col = QVBoxLayout(panel)
        col.setSpacing(8)

        # 파일 열기
        btn_open = QPushButton("📂  이미지 열기")
        btn_open.setMinimumHeight(36)
        btn_open.clicked.connect(self.open_image)
        col.addWidget(btn_open)

        # ── 이미지 회전 ───────────────────
        grp_rotate = QGroupBox("이미지 회전")
        v_rotate = QVBoxLayout(grp_rotate)
        rotate_row = QHBoxLayout()
        btn_rotate_ccw = QPushButton("↺  반시계")
        btn_rotate_cw = QPushButton("시계  ↻")
        btn_rotate_ccw.clicked.connect(lambda: self._rotate_image(-90))
        btn_rotate_cw.clicked.connect(lambda: self._rotate_image(90))
        rotate_row.addWidget(btn_rotate_ccw)
        rotate_row.addWidget(btn_rotate_cw)
        v_rotate.addLayout(rotate_row)
        col.addWidget(grp_rotate)

        # ── 크롭 비율 ───────────────────
        grp_ratio = QGroupBox("크롭 비율")
        v_ratio = QVBoxLayout(grp_ratio)

        # 가로 / 세로 방향 버튼
        orient_row = QHBoxLayout()
        self._btn_land = QPushButton("🔲 가로")
        self._btn_port = QPushButton("📱 세로")
        btn_style = "QPushButton:checked { background:#4a9eed; color:white; border:1px solid #2d7bd4; }"
        self._btn_land.setCheckable(True)
        self._btn_port.setCheckable(True)
        self._btn_land.setChecked(True)
        self._btn_land.setStyleSheet(btn_style)
        self._btn_port.setStyleSheet(btn_style)
        self._orient_group = QButtonGroup(panel)
        self._orient_group.addButton(self._btn_land, 0)
        self._orient_group.addButton(self._btn_port, 1)
        self._orient_group.setExclusive(True)
        self._orient_group.buttonClicked.connect(lambda _: self._apply_ratio())
        orient_row.addWidget(self._btn_land)
        orient_row.addWidget(self._btn_port)
        v_ratio.addLayout(orient_row)

        self._ratio_combo = QComboBox()
        self._ratio_combo.addItems([label for label, _ in _RATIO_PRESETS])
        self._ratio_combo.currentIndexChanged.connect(self._on_ratio_changed)
        v_ratio.addWidget(self._ratio_combo)

        # 커스텀 비율 입력 (기본 숨김)
        self._custom_w = QSpinBox(); self._custom_w.setRange(1, 9999); self._custom_w.setValue(16)
        self._custom_h = QSpinBox(); self._custom_h.setRange(1, 9999); self._custom_h.setValue(9)
        custom_row = QHBoxLayout()
        custom_row.addWidget(self._custom_w)
        custom_row.addWidget(QLabel(":"))
        custom_row.addWidget(self._custom_h)
        self._custom_widget = QWidget()
        self._custom_widget.setLayout(custom_row)
        self._custom_widget.setVisible(False)
        self._custom_w.valueChanged.connect(self._apply_ratio)
        self._custom_h.valueChanged.connect(self._apply_ratio)
        v_ratio.addWidget(self._custom_widget)
        col.addWidget(grp_ratio)

        # ── 화질 설정 ───────────────────
        grp_quality = QGroupBox("화질 설정 (JPEG / WebP)")
        v_quality = QVBoxLayout(grp_quality)
        self._quality_lbl = QLabel("화질: 95%")
        self._quality_slider = QSlider(Qt.Horizontal)
        self._quality_slider.setRange(1, 100)
        self._quality_slider.setValue(95)
        self._quality_slider.valueChanged.connect(
            lambda v: self._quality_lbl.setText(f"화질: {v}%")
        )
        v_quality.addWidget(self._quality_lbl)
        v_quality.addWidget(self._quality_slider)
        col.addWidget(grp_quality)

        # ── 선택 영역 정보 ──────────────
        grp_info = QGroupBox("선택 영역 정보")
        v_info = QVBoxLayout(grp_info)
        self._info_lbl = QLabel("선택된 영역 없음")
        self._info_lbl.setWordWrap(True)
        v_info.addWidget(self._info_lbl)
        col.addWidget(grp_info)

        # 선택 초기화
        btn_reset = QPushButton("↺  선택 초기화")
        btn_reset.clicked.connect(self._reset_crop)
        col.addWidget(btn_reset)

        col.addStretch()

        # ── 저장 버튼 ───────────────────
        grp_save = QGroupBox("저장")
        v_save = QVBoxLayout(grp_save)
        self._btn_save = QPushButton("💾  그대로 저장")
        self._btn_save.setMinimumHeight(36)
        self._btn_save.setEnabled(False)
        self._btn_save.clicked.connect(self.save_overwrite)
        self._btn_save_as = QPushButton("📁  다른 이름으로 저장")
        self._btn_save_as.setMinimumHeight(36)
        self._btn_save_as.setEnabled(False)
        self._btn_save_as.clicked.connect(self.save_as)
        v_save.addWidget(self._btn_save)
        v_save.addWidget(self._btn_save_as)
        col.addWidget(grp_save)

        # ── 우클릭 메뉴 등록 ────────────
        grp_ctx = QGroupBox("마우스 우클릭 메뉴")
        v_ctx = QVBoxLayout(grp_ctx)
        self._ctx_lbl = QLabel()
        self._btn_register = QPushButton("✅  메뉴 등록")
        self._btn_unregister = QPushButton("❌  메뉴 해제")
        self._btn_register.clicked.connect(self._register_ctx)
        self._btn_unregister.clicked.connect(self._unregister_ctx)
        v_ctx.addWidget(self._ctx_lbl)
        v_ctx.addWidget(self._btn_register)
        v_ctx.addWidget(self._btn_unregister)
        col.addWidget(grp_ctx)

        self._refresh_ctx_status()
        return panel

    def _build_menu(self):
        mb = self.menuBar()

        # 파일 메뉴
        fm = mb.addMenu("파일(&F)")

        def act(label, shortcut, slot):
            a = QAction(label, self)
            if shortcut:
                a.setShortcut(shortcut)
            a.triggered.connect(slot)
            fm.addAction(a)
            return a

        act("열기(&O)", QKeySequence.Open, self.open_image)
        fm.addSeparator()
        act("저장(&S)", QKeySequence.Save, self.save_overwrite)
        act("다른 이름으로 저장(&A)", QKeySequence.SaveAs, self.save_as)
        fm.addSeparator()
        act("종료(&X)", "Alt+F4", self.close)

        # 편집 메뉴 (되돌리기)
        em = mb.addMenu("편집(&E)")
        undo_act = QAction("되돌리기(&Z)", self)
        undo_act.setShortcut(QKeySequence.Undo)
        undo_act.triggered.connect(self._crop_widget.undo)
        em.addAction(undo_act)

    # ── 이미지 로드 ───────────────────────────────────────────

    def open_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "이미지 열기", "", _IMAGE_FILTER)
        if path:
            self._load_image(path)

    def _rotate_image(self, angle: int):
        """이미지를 회전 (angle: 90 또는 -90)"""
        if not self._image_path:
            QMessageBox.warning(self, "알림", "먼저 이미지를 열어주세요.")
            return
        try:
            self._handler.rotate(angle)
            # 회전 후 QPixmap 재생성
            px = self._handler.get_image().copy()
            from PyQt5.QtGui import QPixmap
            from PIL import Image
            img_pil = self._handler.get_image()
            # PIL Image를 QPixmap으로 변환
            rgb_img = img_pil.convert('RGB') if img_pil.mode != 'RGB' else img_pil
            px = QPixmap()
            px.loadFromData(rgb_img.tobytes('raw', 'RGB'), 'PPM')
            # 더 안정적인 방식: PIL to QPixmap
            from PIL.ImageQt import ImageQt
            px = QPixmap.fromImage(ImageQt(img_pil))
            
            self._crop_widget.set_image(px)
            self._reset_crop()
            
            img = self._handler.get_image()
            name = os.path.basename(self._image_path)
            self.statusBar().showMessage(
                f"{name}  |  {img.width} × {img.height} px  ✅ 회전됨"
            )
            self._unsaved = True
        except Exception as e:
            QMessageBox.critical(self, "회전 오류", str(e))

    def _load_image(self, path: str):
        px = QPixmap(path)
        if px.isNull():
            QMessageBox.warning(self, "오류", "이미지를 불러올 수 없습니다.")
            return
        try:
            self._handler.load(path)
        except Exception as e:
            QMessageBox.critical(self, "오류", f"이미지 로드 실패:\n{e}")
            return

        self._image_path = path
        self._crop_widget.set_image(px)
        self._reset_crop()

        img = self._handler.get_image()
        name = os.path.basename(path)
        folder = _shorten_path(os.path.dirname(os.path.abspath(path)))
        self.statusBar().showMessage(
            f"{name}  |  {img.width} × {img.height} px  |  📁 {folder}"
        )
        self.setWindowTitle(f"{APP_TITLE} — {name}")
        self._unsaved = False

    # ── 크롭 처리 ─────────────────────────────────────────────

    def _on_crop_changed(self, rect: QRect):
        self._crop_rect = rect
        ok = rect.width() > 0 and rect.height() > 0
        if ok:
            self._unsaved = True
            self._info_lbl.setText(
                f"X: {rect.x()},  Y: {rect.y()}\n"
                f"크기: {rect.width()} × {rect.height()} px"
            )
        else:
            self._info_lbl.setText("선택된 영역 없음")
        self._btn_save.setEnabled(ok and self._image_path is not None)
        self._btn_save_as.setEnabled(ok and self._image_path is not None)

    def _reset_crop(self):
        self._crop_rect = QRect()
        self._unsaved = False
        self._crop_widget.clear_crop()
        self._info_lbl.setText("선택된 영역 없음")
        self._btn_save.setEnabled(False)
        self._btn_save_as.setEnabled(False)

    def _on_ratio_changed(self, idx: int):
        _, val = _RATIO_PRESETS[idx]
        is_custom = (val == "custom")
        self._custom_widget.setVisible(is_custom)
        # 1:1은 방향 의미 없음 → 버튼 비활성
        is_square = (val == (1, 1))
        self._btn_land.setEnabled(not is_square)
        self._btn_port.setEnabled(not is_square)
        self._apply_ratio()

    def _apply_ratio(self):
        """현재 콤보 + 방향 설정으로 crop_widget에 비율 적용"""
        idx = self._ratio_combo.currentIndex()
        _, val = _RATIO_PRESETS[idx]

        if val is None:
            self._crop_widget.set_aspect_ratio(None)
            return

        if val == "custom":
            rw, rh = self._custom_w.value(), self._custom_h.value()
        else:
            rw, rh = val

        # 세로 모드: 가로·세로 교환
        if self._orient_group.checkedId() == 1 and rw != rh:
            rw, rh = rh, rw

        self._crop_widget.set_aspect_ratio((rw, rh))

    # ── 저장 ──────────────────────────────────────────────────

    def _do_save(self, path: str) -> bool:
        if self._crop_rect.isNull() or self._crop_rect.width() < 1:
            QMessageBox.warning(self, "알림", "크롭 영역을 먼저 선택해주세요.")
            return False
        try:
            self._handler.crop_and_save(self._crop_rect, path, self._quality_slider.value())
            return True
        except Exception as e:
            QMessageBox.critical(self, "저장 오류", str(e))
            return False

    def save_overwrite(self):
        if not self._image_path:
            return
        reply = QMessageBox.question(
            self, "덮어쓰기 확인",
            f"원본 파일을 덮어씁니다.\n{os.path.basename(self._image_path)}\n\n계속하시겠습니까?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes and self._do_save(self._image_path):
            self._unsaved = False
            self._load_image(self._image_path)
            self.statusBar().showMessage(
                self.statusBar().currentMessage() + "  ✅ 저장 완료"
            )

    def save_as(self):
        if not self._image_path:
            return
        base = os.path.splitext(os.path.basename(self._image_path))
        default = os.path.join(os.path.dirname(self._image_path), f"{base[0]}_crop{base[1]}")
        path, _ = QFileDialog.getSaveFileName(self, "다른 이름으로 저장", default, _SAVE_FILTER)
        if path and self._do_save(path):
            self._unsaved = False
            folder = _shorten_path(os.path.dirname(os.path.abspath(path)))
            self.statusBar().showMessage(
                f"✅ 저장 완료  |  {os.path.basename(path)}  |  📁 {folder}"
            )
            QMessageBox.information(self, "저장 완료", f"저장되었습니다:\n{path}")

    # ── 우클릭 메뉴 등록/해제 ────────────────────────────────

    def _refresh_ctx_status(self):
        registered = self._ctx.is_registered()
        self._ctx_lbl.setText("상태: ✅ 등록됨" if registered else "상태: ❌ 미등록")
        self._btn_register.setEnabled(not registered)
        self._btn_unregister.setEnabled(registered)

    def _register_ctx(self):
        ok, msg = self._ctx.register()
        (QMessageBox.information if ok else QMessageBox.warning)(self, "컨텍스트 메뉴", msg)
        self._refresh_ctx_status()

    def _unregister_ctx(self):
        ok, msg = self._ctx.unregister()
        (QMessageBox.information if ok else QMessageBox.warning)(self, "컨텍스트 메뉴", msg)
        self._refresh_ctx_status()

    # ── 종료 처리 ─────────────────────────────────────────────

    def closeEvent(self, event):
        """창 닫기 시 미저장 크롭 영역 있으면 저장 여부 확인"""
        has_unsaved = (
            self._unsaved
            and self._image_path is not None
            and not self._crop_rect.isNull()
            and self._crop_rect.width() > 0
        )
        if not has_unsaved:
            event.accept()
            return

        reply = QMessageBox.question(
            self, "종료 확인",
            "크롭 영역이 저장되지 않았습니다.\n저장하고 종료하시겠습니까?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        if reply == QMessageBox.Save:
            self.save_as()
            # 저장 다이얼로그에서 취소 → 그대로 종료하지 않음
            if self._unsaved:
                event.ignore()
                return
        elif reply == QMessageBox.Cancel:
            event.ignore()
            return
        event.accept()
