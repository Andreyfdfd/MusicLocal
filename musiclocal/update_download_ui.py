from concurrent.futures import ThreadPoolExecutor
from threading import Event
import subprocess, os, hashlib
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QDialog,QVBoxLayout,QLabel,QProgressBar,QPushButton,QMessageBox
from .update_download import download,validate,verify_installer

def open_download(self,result):
    tr=self.tr
    if getattr(self,'_download_dialog',None) is not None: return
    try: validate(result)
    except (ValueError,TypeError):
        QMessageBox.information(self.window,'Lunar Update',tr('Нет проверяемого установщика. Загрузка недоступна.','No verifiable installer is available.'))
        return
    dialog=QDialog(self.window); self._download_dialog=dialog
    dialog.setWindowTitle('Lunar Update'); dialog.resize(440,180)
    dialog.setStyleSheet('QDialog {background:#111114;} QLabel {color:#eeeeee;} QPushButton {padding:8px;background:#29292e;color:#eeeeee;border-radius:8px;} QProgressBar {color:#eeeeee;border:1px solid #49412a;border-radius:6px;text-align:center;} QProgressBar::chunk {background:#d4b52c;}')
    layout=QVBoxLayout(dialog); label=QLabel(tr('Скачивание обновления…','Downloading update…')); layout.addWidget(label)
    bar=QProgressBar(); bar.setRange(0,0); layout.addWidget(bar)
    button=QPushButton(tr('Отмена','Cancel')); layout.addWidget(button)
    cancel=Event(); state=[0,0]; pool=ThreadPoolExecutor(max_workers=1)
    def progress(n,total): state[:]=[n,total]
    future=pool.submit(download,result,cancel,progress)
    timer=QTimer(dialog); timer.setInterval(150)
    def stop():
        cancel.set(); button.setEnabled(False); label.setText(tr('Отмена…','Cancelling…'))
    button.clicked.connect(stop)
    dialog.rejected.connect(cancel.set)
    def poll():
        n,total=state
        if total: bar.setRange(0,100); bar.setValue(min(100,int(n*100/total)))
        if not cancel.is_set(): label.setText(f'{n/1048576:.1f} MB'+(f' / {total/1048576:.1f} MB' if total else ''))
        if not future.done(): return
        timer.stop(); pool.shutdown(wait=False); self._download_dialog=None
        visible=dialog.isVisible(); dialog.accept()
        try: path=future.result()
        except Exception:
            if visible and not cancel.is_set(): QMessageBox.warning(self.window,'Lunar Update',tr('Загрузка или проверка целостности не удалась.','Download or integrity verification failed.'))
            return
        if cancel.is_set() or not visible:
            path.unlink(missing_ok=True); path.parent.rmdir(); return
        answer=QMessageBox.question(self.window,'Lunar Update',tr('Файл проверен. Запустить установщик? Перед установкой закройте Music Local.','File verified. Launch installer? Close Music Local before installation.'))
        if answer==QMessageBox.StandardButton.Yes:
            try:
                if os.name!='nt': raise OSError('Windows only')
                # Installer must handle running-app detection and profile preservation.
                _verify_before_launch(self, path, result)
            except (OSError, ValueError):
                _discard_installer(path)
                QMessageBox.warning(self.window,'Lunar Update',tr('Не удалось проверить или запустить установщик.','Could not verify or launch installer.'))
        else:
            path.unlink(missing_ok=True); path.parent.rmdir()
    timer.timeout.connect(poll); timer.start(); dialog.show()


# LUNAR_UPDATE_FINAL_10B

def _discard_installer(path):
    try:
        path.unlink(missing_ok=True)
        path.parent.rmdir()
    except OSError:
        pass


def _verify_before_launch(self, path, result):
    tr = self.tr
    dialog = QDialog(self.window)
    dialog.setWindowTitle('Lunar Update')
    dialog.setModal(True)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel(tr('Повторная проверка установщика…', 'Rechecking installer…')))
    bar = QProgressBar(dialog)
    bar.setRange(0, 0)
    layout.addWidget(bar)
    button = QPushButton(tr('Отмена', 'Cancel'), dialog)
    layout.addWidget(button)
    self._download_dialog = dialog
    cancelled = Event()
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(verify_installer, path, result)
    timer = QTimer(dialog)
    timer.setInterval(100)
    button.clicked.connect(dialog.reject)
    dialog.rejected.connect(cancelled.set)

    def poll():
        if not future.done():
            return
        timer.stop()
        pool.shutdown(wait=False)
        self._download_dialog = None
        try:
            future.result()
            if cancelled.is_set() or not dialog.isVisible():
                _discard_installer(path)
                return
            subprocess.Popen([str(path)], cwd=str(path.parent), shell=False)
        except Exception:
            _discard_installer(path)
            if not cancelled.is_set() and dialog.isVisible():
                QMessageBox.warning(dialog, 'Lunar Update', tr('Не удалось проверить или запустить установщик.', 'Could not verify or launch installer.'))
        finally:
            dialog.accept()
            dialog.deleteLater()

    timer.timeout.connect(poll)
    timer.start()
    dialog.show()
