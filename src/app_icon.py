"""Keep the development launcher distinct from other pythonw windows."""
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_ID = 'yiboTvT.OkSpa.Desktop'


def apply_icon(window):
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    icon = QIcon(str(ROOT / 'icons/icon.ico'))
    if icon.isNull():
        icon = QIcon(str(ROOT / 'icons/icon.png'))
    if icon.isNull():
        return
    QApplication.setWindowIcon(icon)
    window.setWindowIcon(icon)
    if getattr(window, 'tray', None) is not None:
        window.tray.setIcon(icon)

    # Packaged builds have their own launcher identity. Only group source windows.
    from src.config import version
    if sys.platform == 'win32' and version == 'dev':
        try:
            from win32com.propsys import propsys, pscon
            store = propsys.SHGetPropertyStoreForWindow(int(window.winId()), propsys.IID_IPropertyStore)
            store.SetValue(pscon.PKEY_AppUserModel_ID, propsys.PROPVARIANTType(APP_ID))
        except Exception:
            logging.getLogger(__name__).warning('Could not set taskbar identity', exc_info=True)
