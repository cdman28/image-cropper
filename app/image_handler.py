import os
from PIL import Image, ImageOps
from PyQt5.QtCore import QRect


class ImageHandler:
    """이미지 로드, 크롭, 저장 처리"""

    def __init__(self):
        self._image = None
        self._path = None

    def load(self, path: str):
        img = Image.open(path)
        # EXIF 방향 자동 보정 (회전된 사진 대응)
        self._image = ImageOps.exif_transpose(img)
        self._path = path

    def get_image(self):
        return self._image

    def rotate(self, angle: int):
        """이미지를 시계 방향으로 회전 (90, 180, 270도)"""
        if self._image is None:
            raise RuntimeError("이미지가 로드되지 않았습니다")
        # expand=True: 회전 후 이미지 크기를 자동 조정 (가로↔세로 전환)
        # PIL의 rotate는 반시계 방향이므로 음수 처리
        self._image = self._image.rotate(-angle, expand=True)

    def crop_and_save(self, rect: QRect, save_path: str, quality: int = 95):
        if self._image is None:
            raise RuntimeError("이미지가 로드되지 않았습니다")

        x, y = rect.x(), rect.y()
        x2 = min(x + rect.width(), self._image.width)
        y2 = min(y + rect.height(), self._image.height)
        x, y = max(0, x), max(0, y)

        cropped = self._image.crop((x, y, x2, y2))

        ext = os.path.splitext(save_path)[1].lower()
        if ext in ('.jpg', '.jpeg'):
            if cropped.mode in ('RGBA', 'P', 'LA'):
                cropped = cropped.convert('RGB')
            cropped.save(save_path, 'JPEG', quality=quality, optimize=True)
        elif ext == '.webp':
            cropped.save(save_path, 'WEBP', quality=quality)
        elif ext == '.png':
            cropped.save(save_path, 'PNG', optimize=True)
        else:
            cropped.save(save_path)
