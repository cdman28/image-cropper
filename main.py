import sys
from PyQt5.QtWidgets import QApplication
from app import APP_NAME, VERSION, APP_TITLE
from app.ui import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(VERSION)

    image_path = sys.argv[1] if len(sys.argv) > 1 else None
    window = MainWindow(image_path)
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
