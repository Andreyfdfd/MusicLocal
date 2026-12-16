from concurrent.futures import ThreadPoolExecutor
from PyQt6.QtCore import QObject, QTimer, Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget
from .update_core import cached_release, ReleaseResult, CURRENT_VERSION, REPOSITORY
from .lunar_cat import LunarCat

class UpdateController(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window=window
        self.result=None
        self.future=None
        self.manual=False
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.timer=QTimer(self)
        self.timer.setInterval(150)
        self.timer.timeout.connect(self.poll)
        from PyQt6.QtWidgets import QApplication
        QApplication.instance().aboutToQuit.connect(self.shutdown)
        QTimer.singleShot(1500,self.startup)
    def shutdown(self):
        self.timer.stop()
        self.pool.shutdown(wait=False,cancel_futures=True)
    def startup(self):
        if self.window.settings.get('check_updates_on_start',True):
            self.check(False)
    def tr(self,ru,en):
        return en if self.window.settings.get('language')=='en' else ru
    def check(self,manual=True):
        if self.future is not None:
            self.manual=self.manual or manual
            self.render()
            return
        self.manual=manual
        self.future=self.pool.submit(cached_release)
        self.timer.start()
        self.render()
    def poll(self):
        if self.future is None or not self.future.done(): return
        try: self.result=self.future.result()
        except Exception: self.result=ReleaseResult('unavailable')
        self.future=None
        self.timer.stop()
        self.render()
        if not self.manual and self.result.status=='available':
            self.notify(self.result)
    def render(self):
        page=self.window.settings_page
        if page.category=='updates' and page.isVisible(): page.refresh()
    def open_release(self,result):
        if result and result.status=='available' and result.release_url.startswith('https://github.com/Andreyfdfd/MusicLocal/releases/tag/'):
            QDesktopServices.openUrl(QUrl(result.release_url))
    def notify(self,result,preview=False):
        dialog=QDialog(self.window)
        dialog.setWindowTitle('Lunar Update')
        dialog.setStyleSheet('QDialog {background:#111114;color:#eeeeee;} QLabel {color:#eeeeee;} QPushButton {padding:10px;border-radius:8px;background:#29292e;color:#eeeeee;}')
        dialog.resize(440,440)
        layout=QVBoxLayout(dialog)
        cat=LunarCat(title=self.tr('Мяу! У нас обновление!','Meow! An update is here!'),message=self.tr('Я принёс кое-что новенькое с Луны. Обновим нашу музыкальную вселенную?','I brought something new from the Moon. Shall we update our musical universe?'),variant='update')
        layout.addWidget(cat,1)
        label=QLabel(self.tr('Текущая версия: ','Current version: ')+CURRENT_VERSION+'\n'+self.tr('Новая версия: ','New version: ')+result.version)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        buttons=QHBoxLayout()
        later=QPushButton(self.tr('Позже','Later')); later.clicked.connect(dialog.reject)
        update=QPushButton(self.tr('Обновить','Update')); update.setStyleSheet('background:#ffdf00;color:#111114;')
        def accept():
            dialog.accept()
            if not preview: self.open_release(result)
        update.clicked.connect(accept)
        buttons.addWidget(later); buttons.addWidget(update); layout.addLayout(buttons)
        dialog.exec()

def build_updates(page):
    page.toggle('check_updates_on_start','settings.check_updates')
    controller=getattr(page.window(),'lunar_update',None)
    if controller is None: return
    tr=controller.tr
    page.panel_layout.addWidget(page.label(tr('Текущая версия: ','Current version: ')+CURRENT_VERSION))
    page.panel_layout.addWidget(page.label(tr('Канал: стабильный','Channel: stable')))
    controls=QWidget(); layout=QHBoxLayout(controls); layout.setContentsMargins(0,0,0,0)
    check=QPushButton(tr('Проверить обновления','Check for updates')); check.setObjectName('SettingsAction')
    check.setEnabled(controller.future is None); check.clicked.connect(lambda: controller.check(True)); layout.addWidget(check)
    result=controller.result
    if controller.future is not None: status=tr('Проверяем…','Checking…')
    elif result is None: status=''
    elif result.status=='available':
        status=tr('Доступна новая версия ','New version available: ')+result.version
        download=QPushButton(tr('Скачать последнее обновление','Download latest update')); download.setObjectName('SettingsAction'); download.clicked.connect(lambda: controller.open_release(result)); layout.addWidget(download)
    elif result.status in ('current','no_release'): status=tr('Обновлений нет','No updates available')
    else: status=tr('Не удалось проверить обновления. Попробуйте позже.','Could not check for updates. Try again later.')
    page.panel_layout.addWidget(controls)
    page.panel_layout.addWidget(page.label(status,'SettingsHint'))
    import os
    if os.environ.get('LUNAR_UPDATE_PREVIEW')=='1':
        preview=QPushButton('Preview / Предпросмотр'); preview.clicked.connect(lambda: controller.notify(ReleaseResult('available','2.1.0'),True)); page.panel_layout.addWidget(preview)

# LUNAR_UPDATE_CAT_PANEL_10

def build_updates(page):
    from PyQt6.QtWidgets import QFrame
    page.toggle('check_updates_on_start','settings.check_updates')
    controller=getattr(page.window(),'lunar_update',None)
    if controller is None: return
    tr=controller.tr
    panel=QFrame()
    panel.setObjectName('UpdateSummary')
    panel.setStyleSheet('QFrame#UpdateSummary {background:#19191d;border:1px solid #34312a;border-radius:12px;}')
    summary=QVBoxLayout(panel)
    summary.setContentsMargins(16,12,16,12)
    summary.addWidget(page.label(tr('Текущая версия: ','Current version: ')+CURRENT_VERSION))
    summary.addWidget(page.label(tr('Канал: стабильный','Channel: stable'),'SettingsHint'))
    page.panel_layout.addWidget(panel)
    result=controller.result
    busy=controller.future is not None
    variant='playlist'
    if busy:
        title=tr('Мяу! Проверяю обновления…','Meow! Checking for updates…')
        message=tr('Загляну на GitHub.','Let me check GitHub.')
    elif result is None:
        title=tr('Что нового на Луне?','What is new on the Moon?')
        message=tr('Давай проверим обновления!','Let us check for updates!')
    elif result.status=='available':
        variant='update'
        title=tr('Мяу! У нас обновление!','Meow! An update is here!')
        message=tr('Доступна новая версия ','New version available: ')+result.version
    elif result.status in ('current','no_release'):
        title=tr('Мяу! Обновлений нет.','Meow! No updates available.')
        message=tr('Пока на Луне всё спокойно. Наслаждайся музыкой!','All is quiet on the Moon. Enjoy your music!')
    elif result.status=='rate_limited':
        from datetime import datetime
        title=tr('Луна немного занята','The Moon is a little busy')
        message=tr('Лимит GitHub. Повторная проверка после: ', 'GitHub rate limit. Retry after: ')+datetime.fromtimestamp(result.retry_at).strftime('%d.%m %H:%M')
    else:
        title=tr('Пока не удалось связаться с GitHub.','Could not reach GitHub yet.')
        message=tr('Ничего страшного, попробуем позже.','No worries, we can try again later.')
    cat=LunarCat(title=title,message=message,variant=variant)
    cat.setStyleSheet('background:transparent;')
    page.panel_layout.addWidget(cat)
    cat.set_motion(page.preferences.get('lunar_motion') if page.preferences.get('lunar_cat_animation') else 'off')
    controls=QWidget()
    layout=QVBoxLayout(controls)
    layout.setContentsMargins(0,0,0,0)
    check=QPushButton(tr('Проверить обновления','Check for updates'))
    check.setObjectName('SettingsAction')
    check.setMinimumHeight(40)
    check.setEnabled(not busy)
    check.clicked.connect(lambda: controller.check(True))
    layout.addWidget(check)
    if not busy and result and result.status=='available':
        download=QPushButton(tr('Скачать последнее обновление','Download latest update'))
        download.setMinimumHeight(40)
        download.setStyleSheet('QPushButton {background:#ffdf00;color:#111114;border-radius:8px;padding:8px;} QPushButton:hover {background:#ffe84a;}')
        download.clicked.connect(lambda: controller.open_release(result))
        layout.addWidget(download)
    if not busy and result and result.status in ('rate_limited','unavailable','no_release'):
        releases=QPushButton(tr('Открыть страницу релизов','Open releases page'))
        releases.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(f'https://github.com/{REPOSITORY}/releases')))
        layout.addWidget(releases)
    page.panel_layout.addWidget(controls)
    import os
    if os.environ.get('LUNAR_UPDATE_PREVIEW')=='1':
        preview=QPushButton('Preview / Предпросмотр')
        preview.clicked.connect(lambda: controller.notify(ReleaseResult('available','2.1.0'),True))
        page.panel_layout.addWidget(preview)

# LUNAR_UPDATE_DOWNLOAD_55
from .update_download_ui import open_download
UpdateController.open_release = open_download
