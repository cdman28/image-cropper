# 📋 Version History — Image Cropper

---

## V1.0.0 (2026-12-27)

### 🎉 최초 릴리스

**핵심 기능**
- 마우스 드래그로 이미지 크롭 영역 선택
- 크롭 비율 프리셋: 자유 / 1:1 / 4:3 / 3:4 / 16:9 / 9:16 / 2:3 / 3:2 / 커스텀
- 화질 슬라이더: JPEG / WebP 1~100%
- 그대로 저장 (원본 덮어쓰기) / 다른 이름으로 저장
- EXIF 방향 자동 보정 (회전된 사진도 올바르게 크롭)
- PNG 무손실 저장
- 선택 영역 1/3 그리드 오버레이
- 선택 영역 좌표 / 크기 실시간 표시
- 탐색기 이미지 파일 우클릭 메뉴 등록 / 해제
- PyInstaller 단일 실행 파일 (.exe) 빌드

**지원 형식**
- 입력: JPG, PNG, BMP, WebP, TIFF, GIF
- 출력: JPG, PNG, WebP, BMP

**기술 스택**
- Python 3.12 / PyQt5 / Pillow / PyInstaller / winreg
