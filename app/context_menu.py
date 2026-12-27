import sys
import os

# 레지스트리 경로: HKCU (관리자 권한 불필요)
_REG_ROOT = "Software\\Classes\\SystemFileAssociations\\image\\shell\\ImageCropper"
_MENU_LABEL = "Image Cropper로 크롭"


def _get_exe_path() -> str:
    if getattr(sys, 'frozen', False):
        return sys.executable
    return os.path.abspath(sys.argv[0])


class ContextMenuManager:
    """Windows 탐색기 이미지 파일 우클릭 메뉴 등록/해제"""

    def is_registered(self) -> bool:
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG_ROOT)
            winreg.CloseKey(k)
            return True
        except FileNotFoundError:
            return False
        except Exception:
            return False

    def register(self) -> tuple[bool, str]:
        try:
            import winreg
            exe = _get_exe_path()

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _REG_ROOT) as k:
                winreg.SetValueEx(k, None, 0, winreg.REG_SZ, _MENU_LABEL)
                winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, f'"{exe}",0')

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _REG_ROOT + "\\command") as k:
                winreg.SetValueEx(k, None, 0, winreg.REG_SZ, f'"{exe}" "%1"')

            return True, "등록 완료!\n이미지 파일을 우클릭하면 메뉴에서 확인할 수 있습니다."
        except Exception as e:
            return False, f"등록 실패: {e}"

    def unregister(self) -> tuple[bool, str]:
        try:
            import winreg
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _REG_ROOT + "\\command")
            except FileNotFoundError:
                pass
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _REG_ROOT)
            return True, "해제 완료!\n우클릭 메뉴에서 제거되었습니다."
        except FileNotFoundError:
            return True, "이미 해제되어 있습니다."
        except Exception as e:
            return False, f"해제 실패: {e}"
