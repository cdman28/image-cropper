# 🖼️ Image Cropper

> 빠르고 화질 저하 없이 이미지를 크롭하는 윈도우 전용 GUI 앱

![Version](https://img.shields.io/badge/version-V1.0.0-blue)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)
![Python](https://img.shields.io/badge/python-3.12-green)

---

## ✨ 주요 기능

| 기능 | 설명 |
|------|------|
| 🖱️ **마우스 드래그 크롭** | 이미지 위에서 드래그하여 크롭 영역 선택 |
| 📐 **크롭 비율 고정** | 자유 / 1:1 / 4:3 / 3:4 / 16:9 / 9:16 / 2:3 / 3:2 / 커스텀 |
| 🎚️ **화질 조절** | JPEG / WebP 화질을 1~100% 슬라이더로 조절 |
| 💾 **그대로 저장** | 원본 파일 덮어쓰기 |
| 📁 **다른 이름으로 저장** | 원하는 경로 / 형식으로 저장 (JPG, PNG, WebP, BMP) |
| 🔲 **1/3 그리드** | 사진 구도를 돕는 삼분할 그리드 오버레이 |
| 🖱️ **우클릭 메뉴 등록/해제** | 탐색기 이미지 파일 우클릭 → "Image Cropper로 크롭" |

---

## 🚀 사용 방법

### 방법 1 — 실행 파일 직접 실행

```
dist\ImageCropper.exe
```

### 방법 2 — 탐색기 우클릭 메뉴

1. 앱 실행 후 오른쪽 패널 → **"마우스 우클릭 메뉴"** 그룹에서 **"✅ 메뉴 등록"** 클릭
2. 이미지 파일 우클릭 → **"Image Cropper로 크롭"** 선택

> 📌 등록/해제 시 관리자 권한이 필요 없습니다 (현재 사용자 계정 레지스트리 사용).

---

## 📐 크롭 사용법

1. **이미지 열기** 버튼 또는 `Ctrl+O`
2. 오른쪽 패널에서 **크롭 비율** 선택 (필요 시)
3. 이미지 위에서 **마우스 드래그**로 영역 선택
4. **그대로 저장** (`Ctrl+S`) 또는 **다른 이름으로 저장** (`Ctrl+Shift+S`)

---

## 🔧 개발 환경에서 실행

```bash
pip install -r requirements.txt
python main.py
# 이미지 파일 경로를 직접 전달할 수도 있습니다
python main.py C:\Users\사진.jpg
```

---

## 📦 빌드 (실행 파일 생성)

```bash
pyinstaller --onefile --windowed --name ImageCropper main.py
```

빌드 결과물: `dist\ImageCropper.exe`

---

## 🛠️ 기술 스택

- **Python 3.12**
- **PyQt5** — GUI 프레임워크
- **Pillow** — 이미지 처리 (무손실 크롭, EXIF 방향 자동 보정)
- **PyInstaller** — 단일 실행 파일 빌드
- **winreg** — Windows 레지스트리 조작 (우클릭 메뉴)

---

## 📋 지원 이미지 형식

입력: JPG, JPEG, PNG, BMP, WebP, TIFF, GIF  
출력: JPG, PNG, WebP, BMP

---

## 📄 버전 히스토리

[VERSION_HISTORY.md](./VERSION_HISTORY.md) 참조
