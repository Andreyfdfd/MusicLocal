"""Тема Qt для основных страниц и компонентов."""

from .design import ACCENT, ACCENT_HOVER, ACCENT_PRESSED, BG, BORDER, DIM, SURFACE_ACTIVE, SURFACE_HOVER, TEXT


def apply_stylesheet(window, extra="") -> None:
    window.setStyleSheet(
        f"""
        QWidget {{
            background-color: transparent;
            color: {TEXT};
            font-family: "Segoe UI";
            font-size: 13px;
        }}
        QMainWindow {{
            background: {BG};
            color: {TEXT};
            font-family: "Segoe UI";
            font-size: 13px;
        }}
        QLabel {{
            background: transparent;
        }}
        QToolTip {{
            background: #232329;
            color: white;
            border: 1px solid #3a3a3d;
            border-radius: 8px;
            padding: 7px 10px;
            font-size: 13px;
        }}
        #Sidebar {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #111114, stop:1 #0c0c0f);
            border-right: 1px solid #202023;
        }}
        #LogoMark {{
            color: {ACCENT};
            font-size: 32px;
            font-weight: 800;
        }}
        #LogoText {{
            color: white;
            font-weight: 750;
            letter-spacing: 2.5px;
            font-size: 15px;
        }}
        #SidebarSub {{ color: {DIM}; font-size: 11px; }}
        #SidebarCaption {{
            color: #65656a;
            font-size: 10px;
            font-weight: 750;
            letter-spacing: 1.3px;
            padding: 0 10px 5px 10px;
        }}
        #SidebarPath {{
            color: #85858d;
            font-size: 10px;
            padding: 7px 10px 0 42px;
        }}
        #SidebarStatus {{
            color: #83bb50;
            font-size: 11px;
            padding: 0 10px;
        }}
        #SideButton {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 15px;
            color: #b8b8c1;
            text-align: left;
            padding: 0 15px;
            font-size: 13px;
            font-weight: 550;
            spacing: 12px;
        }}
        #SideButton:hover {{
            background: #1c1c20;
            border-color: #2b2b30;
            color: #f5f5f7;
        }}
        #SideButton:checked {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 #302b1c, stop:0.72 #23221e, stop:1 #1d1d20);
            border: 1px solid #49412a;
            color: #ffdf00;
            font-weight: 700;
        }}
        #SideButton:pressed {{
            background: #3a321d;
            border-color: #65562b;
        }}
        #Content {{ background: transparent; }}
        #PlayerBarContainer, #LibraryPage {{ background: transparent; }}
        #SearchIcon {{ color: #b1b1b9; font-size: 28px; }}
        #SearchField {{
            background: #1c1c21;
            border: 1px solid transparent;
            border-radius: 27px;
            color: white;
            padding: 0 22px;
            selection-background-color: #3a3a3d;
            font-size: 15px;
        }}
        #SearchField:hover {{ background: #1b1b1c; }}
        #SearchField:focus {{
            background: #1c1c1f;
            border-color: #4a4429;
        }}
        #HeaderStatus {{ color: #a0a0a9; font-size: 12px; min-width: 82px; }}
        #PageTitle {{ font-size: 32px; font-weight: 850; color: white; }}
        #PageTitleLarge {{ font-size: 34px; font-weight: 850; color: white; }}
        #SectionTitle {{ font-size: 22px; font-weight: 800; color: white; }}
        #MutedText {{ color: #c2c2c9; font-size: 12px; }}
        #DimText {{ color: #a1a1a9; font-size: 12px; }}
        #AccentCaption {{
            color: {ACCENT};
            font-size: 10px;
            font-weight: 800;
            letter-spacing: 1.4px;
        }}
        #HeroTitle {{ font-size: 28px; font-weight: 850; color: white; }}
        #HeroArtist {{ font-size: 15px; font-weight: 700; color: #f0f0f3; }}
        #HeroMeta {{ color: #b1b1b5; font-size: 11px; }}
        #HeroMetaSecondary {{ color: #77777c; font-size: 10px; }}
        #NowPlayingHero {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #302b1d, stop:0.38 #222124, stop:1 #19191d);
            border: 1px solid #61552b;
            border-radius: 26px;
        }}
        #AlbumHero {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #2c291e, stop:0.48 #202024, stop:1 #18181c);
            border: 1px solid #51462a;
            border-radius: 26px;
        }}
        #AlbumCard {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #222227, stop:1 #19191e);
            border: 1px solid #51472b;
            border-radius: 24px;
        }}
        #AlbumCard:hover {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #302c1c, stop:1 #222227);
            border-color: #6a5d27;
        }}
        #AlbumCard QLabel {{
            background: transparent;
        }}
        #AlbumPlayButton {{
            background: {ACCENT};
            color: #161616;
            border: none;
            border-radius: 26px;
            font-size: 18px;
            font-weight: 800;
        }}
        #AlbumPlayButton:hover {{ background: {ACCENT_HOVER}; }}
        #AccentButton {{
            background: {ACCENT};
            color: #181818;
            border: none;
            border-radius: 19px;
            padding: 14px 23px;
            font-size: 15px;
            font-weight: 800;
        }}
        #AccentButton:hover {{ background: {ACCENT_HOVER}; }}
        #AccentButton:pressed {{ background: {ACCENT_PRESSED}; }}
        #GhostButton {{
            background: #252528;
            color: #f4f4f5;
            border: 1px solid #393940;
            border-radius: 18px;
            padding: 13px 20px;
            font-size: 14px;
        }}
        #GhostButton:hover {{
            background: #34332b;
            border-color: #4b4323;
            color: {ACCENT_HOVER};
        }}
        #Combo, #QueueCombo {{
            background: #202025;
            color: #ededf0;
            border: 1px solid #34343b;
            border-radius: 18px;
            padding: 8px 14px;
            min-height: 38px;
            font-size: 13px;
        }}
        #Combo:hover, #QueueCombo:hover {{
            background: #25252b;
            border-color: #4a4530;
        }}
        #Combo::drop-down, #QueueCombo::drop-down {{
            border: none;
            width: 28px;
            subcontrol-origin: padding;
            subcontrol-position: top right;
        }}
        #Combo QAbstractItemView, #QueueCombo QAbstractItemView {{
            background: #1b1b1d;
            color: white;
            border: 1px solid #323235;
            selection-background-color: #2b2b2e;
            selection-color: {ACCENT};
        }}
        #IconButton {{
            background: transparent;
            color: #c0c0c8;
            border: 1px solid transparent;
            border-radius: 24px;
        }}
        #IconButton:hover {{ background: #29292f; border-color: #3a3a42; color: white; }}
        #IconButton:checked {{ background: #332e1b; border-color: #665a2a; color: {ACCENT_HOVER}; }}
        #IconButton[repeatActive="true"] {{ color: {ACCENT}; }}
        #IconButton[repeatOne="true"] {{ background: #2a2926; color: {ACCENT}; }}
        QToolButton#TrackFavoriteButton {{ color: #777780; border: 0; border-radius: 28px; padding: 0; }}
        QToolButton#TrackFavoriteButton:hover {{ background: #29292f; color: #f0c94a; }}
        QToolButton#TrackFavoriteButton:checked {{ color: {ACCENT}; }}
        QToolButton#PlayerTransportButton {{
            background: transparent;
            color: #d5d5dc;
            border: 1px solid transparent;
            border-radius: 21px;
            padding: 0;
            font-size: 18px;
            font-weight: 700;
        }}
        QToolButton#PlayerTransportButton:hover {{
            background: #332e1b;
            border-color: #665a2a;
            color: {ACCENT_HOVER};
        }}
        QToolButton#PlayerTransportButton:pressed {{
            background: #453b1e;
            border-color: #8c792e;
            color: white;
        }}
        QToolButton#PlayerPlayButton {{
            background: {ACCENT};
            color: #131313;
            border: 1px solid rgba(255, 240, 120, 180);
            border-radius: 27px;
            padding: 0;
        }}
        QToolButton#PlayerPlayButton:hover {{
            background: {ACCENT_HOVER};
            border-color: #fff3a0;
        }}
        QToolButton#PlayerPlayButton:pressed {{
            background: {ACCENT_PRESSED};
            border-color: #d7be00;
        }}
        #TableHeader {{ color: #77777f; font-size: 10px; text-transform: uppercase; letter-spacing: .8px; }}
        #TrackRow {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 12px;
        }}
        #TrackRow:hover {{
            background: #222227;
            border-color: #35353b;
        }}
        #TrackRow[playing="true"] {{
            background: #2a271a;
            border-color: #665b27;
        }}
        #TrackRow:focus {{
            border-color: #8a762b;
            background: #25231e;
        }}
        #TrackRow[playing="true"]:focus {{
            border-color: #aa9036;
        }}
        #RowNum {{ color: #85858c; font-size: 11px; }}
        #RowYear {{ color: #85858c; font-size: 10px; }}
        #RowListened {{ color: #a0a0a7; font-size: 11px; }}
        #TrackRow[playing="true"] #RowListened {{ color: {ACCENT}; font-weight: 650; }}
        #RowDuration {{ color: #b0b0b6; font-size: 11px; }}
        #PlayerBar {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #2a281f, stop:0.18 #222126, stop:0.74 #1b1b20, stop:1 #232016);
            border: 1px solid #554b2c;
            border-radius: 25px;
        }}
        #ShuffleButton, #RepeatButton, #PlayerFavoriteButton {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 20px;
        }}
        #ShuffleButton:hover, #RepeatButton:hover, #PlayerFavoriteButton:hover {{
            background: #302b1d;
            border-color: #514522;
        }}
        #ShuffleButton:checked {{
            background: #40371e;
            border: 1px solid #6b5b28;
        }}
        #RepeatButton[repeatActive="true"] {{
            background: #332e1b;
            border-color: #5d5128;
        }}
        #RepeatButton[repeatOne="true"] {{
            background: #40371e;
            border-color: #74602b;
        }}
        #PlayerFavoriteButton:checked {{
            background: #3a301a;
            border-color: #65562a;
        }}

        #SideButton:focus {{
            border: 1px solid #8a762b;
        }}
        #AlbumCard:focus {{
            border-color: #9a812e;
        }}
        #AlbumPlayButton:pressed {{
            background: {ACCENT_PRESSED};
        }}
        #AlbumPlayButton:focus {{
            border: 2px solid #fff0a0;
        }}
        #AccentButton:focus {{
            border: 2px solid #fff0a0;
        }}
        #GhostButton:pressed {{
            background: #403a29;
            border-color: #77632b;
            color: white;
        }}
        #GhostButton:focus {{
            border-color: #a18a39;
        }}
        #Combo:focus, #QueueCombo:focus {{
            border-color: #8a762b;
        }}
        #IconButton:pressed {{
            background: #40371e;
            border-color: #6b5b28;
        }}
        QToolButton#TrackFavoriteButton:pressed {{
            background: #40371e;
            color: {ACCENT_HOVER};
        }}
        #VolumeSlider:focus::handle:horizontal {{
            border: 2px solid #8a762b;
        }}
        QToolButton#PlayerTransportButton:focus,
        QToolButton#PlayerPlayButton:focus,
        #ShuffleButton:focus,
        #RepeatButton:focus,
        #PlayerFavoriteButton:focus {{
            border: 1px solid #8a762b;
        }}
        #ShuffleButton:pressed, #RepeatButton:pressed,
        #PlayerFavoriteButton:pressed {{
            background: #40371e;
            border-color: #6b5b28;
        }}
        #SideButton:disabled, #AccentButton:disabled,
        #GhostButton:disabled, #AlbumPlayButton:disabled,
        #IconButton:disabled, #Combo:disabled, #QueueCombo:disabled,
        QToolButton#TrackFavoriteButton:disabled,
        QToolButton#PlayerTransportButton:disabled,
        QToolButton#PlayerPlayButton:disabled,
        #ShuffleButton:disabled, #RepeatButton:disabled,
        #PlayerFavoriteButton:disabled {{
            background: #202024;
            border-color: #303036;
            color: #686871;
        }}
        #TinyText {{ color: #b9b9c1; font-size: 11px; font-weight: 650; }}
        #VolumeIcon {{ color: #d0d0d6; font-size: 21px; }}
        /* The seek bar is painted manually by SeekSlider.paintEvent().
           Do not style ::groove / ::sub-page / ::handle: Qt may clip their
           rounded subcontrols to rectangular regions on some styles. */
        #ProgressSlider {{
            min-height: 30px;
            padding: 0;
            margin: 0;
            border: none;
            background: transparent;
        }}
        #VolumeSlider::groove:horizontal {{ background: #45454c; height: 6px; border-radius: 3px; }}
        #VolumeSlider::sub-page:horizontal {{ background: {ACCENT}; height: 6px; border-radius: 3px; }}
        #VolumeSlider::handle:horizontal {{ background: #f5f5f5; border: 2px solid #28251c; width: 14px; height: 14px; margin: -4px 0; border-radius: 7px; }}
        #ScrollArea {{ border: none; background: transparent; }}
        QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
        QScrollBar::handle:vertical {{ background: #494952; border-radius: 3px; min-height: 40px; }}
        QScrollBar::handle:vertical:hover {{ background: #777780; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        #HistoryMetricCard {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #302d20, stop:1 #1f1f24);
            border: 1px solid #494126;
            border-radius: 22px;
        }}
        #HistoryMetricCaption {{
            color: #aaaaaf;
            font-size: 11px;
            font-weight: 750;
            letter-spacing: 1.1px;
        }}
        #HistoryMetricValue {{
            color: {ACCENT_HOVER};
            font-size: 30px;
            font-weight: 850;
        }}
        #EmptyState {{
            color: #a0a0a7;
            background: #161619;
            border: 1px dashed #343439;
            border-radius: 20px;
            padding: 30px;
            font-size: 14px;
        }}
        QTableWidget#HistoryTable {{
            background: #19191e;
            alternate-background-color: #202025;
            color: #f4f4f5;
            border: 1px solid #36363e;
            border-radius: 18px;
            padding: 6px;
            font-size: 14px;
            selection-background-color: #4a4123;
            selection-color: #ffffff;
            outline: 0;
        }}
        QTableWidget#HistoryTable::item {{
            padding: 10px 12px;
            border-bottom: 1px solid #2c2c32;
        }}
        QTableWidget#HistoryTable::item:selected {{
            background: #40391f;
            color: #ffffff;
        }}
        QHeaderView::section {{
            background: #242429;
            color: #c1c1c8;
            border: none;
            border-bottom: 1px solid #45454d;
            padding: 13px 12px;
            font-size: 11px;
            font-weight: 750;
        }}
        #StatusBar {{ background: #111114; color: #b5b5bd; border-top: 1px solid #35353c; font-size: 12px; padding: 4px 10px; }}
        #ScanOverlay {{ background: rgba(8, 8, 9, 230); }}
        #ScanCard {{ background: #1d1d21; border: 1px solid #44444c; border-radius: 22px; }}
        #ScanTitle {{ font-size: 21px; font-weight: 800; }}
        QProgressBar {{
            background: #29292f;
            border: 1px solid #403e34;
            border-radius: 7px;
            text-align: center;
            height: 14px;
            color: #151515;
            font-size: 11px;
        }}
        QProgressBar::chunk {{ background: {ACCENT}; border-radius: 7px; }}
        #OverviewHero {{
            background: rgba(25, 25, 29, 232);
            border: 1px solid {BORDER};
            border-radius: 14px;
        }}
        #OverviewTrack {{ font-size: 25px; font-weight: 700; }}
        #CollectionList {{
            background: rgba(25, 25, 29, 218);
            border: 1px solid {BORDER};
            border-radius: 12px;
            padding: 5px;
            outline: 0;
        }}
        #CollectionList::item {{ min-height: 38px; padding: 3px 12px; border-radius: 7px; }}
        #CollectionList::item:hover {{ background: {SURFACE_HOVER}; }}
        #CollectionList::item:selected {{ background: {SURFACE_ACTIVE}; color: {ACCENT}; }}
        #CollectionList:focus {{ border-color: {ACCENT}; }}
        QMessageBox, QInputDialog {{ background: #19191e; color: {TEXT}; }}
        QMessageBox QLabel, QInputDialog QLabel {{ color: {TEXT}; font-size: 15px; padding: 6px; }}
        QMessageBox QPushButton, QInputDialog QPushButton {{
            color: {TEXT}; border: 1px solid #383840; border-radius: 16px; min-width: 88px;
            padding: 8px 14px; background: #25252b;
        }}
        QMessageBox QPushButton:hover, QInputDialog QPushButton:hover {{ background: #35353b; }}
        QMessageBox QPushButton:focus, QInputDialog QPushButton:focus {{ border-color: {ACCENT}; }}
        QMessageBox QPushButton:pressed, QInputDialog QPushButton:pressed {{ background: #433c23; }}
        QInputDialog QLineEdit {{ background: #121216; border: 1px solid #484852; border-radius: 9px; padding: 9px; }}
        QComboBox QAbstractItemView {{ background: #19191e; padding: 5px; border: 1px solid #383840;
            selection-background-color: #352f20; selection-color: {ACCENT}; }}
        QComboBox QAbstractItemView::item {{ min-height: 32px; padding: 0 9px; border-radius: 7px; }}
        #EmptyState {{ color: #c1c1ca; padding: 12px 4px; font-size: 16px; }}
        #ScanCard {{ background: #1b1b20; border: 1px solid #37373f; border-radius: 22px; }}
        #ScanCard QProgressBar {{ background: #303038; border: 0; border-radius: 5px; min-height: 10px; }}
        #ScanCard QProgressBar::chunk {{ background: {ACCENT}; border-radius: 5px; }}
        QMenu::separator {{ height: 1px; background: #34343b; margin: 5px 12px; }}
        QMenu {{
            background: #1d1d23;
            color: white;
            border: 1px solid #45454d;
            border-radius: 15px;
            padding: 8px;
            font-size: 14px;
        }}
        QMenu::item {{ padding: 9px 20px; border-radius: 8px; }}
        /* LUNAR_INTERACTION_STANDARD_10 */
        QMenu::item:disabled {{ color: #686871; background: transparent; }}
        #SearchField:disabled {{ color: #686871; background: #202024; }}
        #CollectionList::item:selected:hover {{ background: {SURFACE_ACTIVE}; color: {ACCENT}; }}
        QMenu::item:selected {{ background: #2c2c2f; color: {ACCENT}; }}
        """ + extra
    )
