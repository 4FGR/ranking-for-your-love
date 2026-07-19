import sys
import urllib.request
from PyQt5.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFileDialog, QScrollArea, QColorDialog, QFrame, QInputDialog, QSlider, QLineEdit
from PyQt5.QtCore import Qt, QMimeData, pyqtSignal
from PyQt5.QtGui import QDrag, QPixmap, QColor

class ClickableLabel(QLabel):
    clicked = pyqtSignal()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

class DraggableImage(QLabel):
    def __init__(self, image_path=None, image_data=None, size=144):
        super().__init__()
        self.image_path = image_path
        self.image_data = image_data
        self.current_size = size
        self.original_pixmap = QPixmap()
        
        if image_path:
            self.original_pixmap.load(image_path)
        elif image_data:
            self.original_pixmap.loadFromData(image_data)
            
        self.update_size(size)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background-color: transparent; border-radius: 8px;")

    def update_size(self, size):
        self.current_size = size
        if not self.original_pixmap.isNull():
            pixmap = self.original_pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.setPixmap(pixmap)
        self.setFixedSize(size, size)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_start_position = event.pos()

    def mouseMoveEvent(self, event):
        if not (event.buttons() & Qt.LeftButton):
            return
        if (event.pos() - self.drag_start_position).manhattanLength() < QApplication.startDragDistance():
            return
        drag = QDrag(self)
        mime_data = QMimeData()
        drag.setMimeData(mime_data)
        drag.setPixmap(self.pixmap())
        drag.setHotSpot(event.pos())
        drag.exec_(Qt.MoveAction)

class TrashArea(QFrame):
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setFixedSize(140, 60)
        self.setStyleSheet("""
            QFrame {
                background-color: #2b1a1a;
                border: 2px dashed #ff4c4c;
                border-radius: 10px;
            }
        """)
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)
        self.setLayout(layout)
        lbl = QLabel("🗑️ 拖至此处删除")
        lbl.setStyleSheet("color: #ff4c4c; font-weight: bold; font-size: 14px; border: none; background: transparent;")
        layout.addWidget(lbl)

    def dragEnterEvent(self, event):
        if isinstance(event.source(), DraggableImage):
            event.acceptProposedAction()

    def dropEvent(self, event):
        source_widget = event.source()
        if isinstance(source_widget, DraggableImage):
            source_widget.setParent(None)
            source_widget.deleteLater()
            event.acceptProposedAction()

class DropArea(QFrame):
    def __init__(self, row_height, alignment):
        super().__init__()
        self.setAcceptDrops(True)
        self.layout = QHBoxLayout()
        self.layout.setAlignment(alignment)
        self.layout.setContentsMargins(15, 10, 15, 10)
        self.layout.setSpacing(10)
        self.setLayout(self.layout)
        self.update_size(row_height)

    def update_size(self, row_height):
        self.setStyleSheet(f"QFrame {{ border: none; min-height: {row_height}px; background-color: #2a2a2a; border-radius: 10px; }}")

    def dragEnterEvent(self, event):
        if isinstance(event.source(), DraggableImage):
            event.acceptProposedAction()
        elif event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        source_widget = event.source()
        if isinstance(source_widget, DraggableImage):
            target_widget = self.childAt(event.pos())
            if isinstance(target_widget, DraggableImage) and target_widget != source_widget:
                source_layout = source_widget.parentWidget().layout()
                target_layout = target_widget.parentWidget().layout()
                source_idx = source_layout.indexOf(source_widget)
                target_idx = target_layout.indexOf(target_widget)
                source_layout.insertWidget(source_idx, target_widget)
                target_layout.insertWidget(target_idx, source_widget)
            else:
                self.layout.addWidget(source_widget)
            event.acceptProposedAction()
            
        elif event.mimeData().hasUrls():
            event.acceptProposedAction()
            main_window = self.window()
            current_size = int(main_window.current_row_height * 0.9) if hasattr(main_window, 'current_row_height') else 144
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    file_path = url.toLocalFile()
                    self.layout.addWidget(DraggableImage(image_path=file_path, size=current_size))
                elif url.scheme() in ['http', 'https']:
                    try:
                        req = urllib.request.Request(url.toString(), headers={'User-Agent': 'Mozilla/5.0'})
                        image_data = urllib.request.urlopen(req).read()
                        self.layout.addWidget(DraggableImage(image_data=image_data, size=current_size))
                    except Exception:
                        pass

class TierRow(QWidget):
    def __init__(self, name, color_hex, row_height):
        super().__init__()
        self.current_name = name
        self.current_color = color_hex
        
        self.layout = QHBoxLayout()
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(5)
        self.setLayout(self.layout)
        
        self.label = ClickableLabel(self.current_name)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.clicked.connect(self.edit_tier)
        
        self.drop_area = DropArea(row_height, Qt.AlignLeft | Qt.AlignVCenter)
        
        self.layout.addWidget(self.label)
        self.layout.addWidget(self.drop_area)
        self.update_style()
        self.update_size(row_height)

    def update_style(self):
        self.label.setStyleSheet(f"""
            QLabel {{
                background-color: {self.current_color}; 
                color: #1a1a1a; 
                font-weight: bold; 
                font-size: 28px;
                border-radius: 10px;
            }}
        """)

    def update_size(self, row_height):
        self.label.setFixedSize(int(row_height * 1.2), row_height)
        self.drop_area.update_size(row_height)

    def edit_tier(self):
        name, ok = QInputDialog.getText(self, "修改等级", "修改等级名称:", text=self.current_name)
        if ok:
            if name.strip():
                self.current_name = name
                self.label.setText(self.current_name)
            
            initial_color = QColor(self.current_color)
            color = QColorDialog.getColor(initial_color, self, "修改颜色")
            if color.isValid():
                self.current_color = color.name()
                
            self.update_style()

class TierListApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tier List Maker")
        self.resize(1000, 800)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #121212;
            }
            QLabel {
                color: #e0e0e0;
                font-family: 'Segoe UI', Arial, sans-serif;
            }
            QPushButton {
                background-color: #3a3a3a;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #505050;
            }
            QPushButton:pressed {
                background-color: #2a2a2a;
            }
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollBar:vertical {
                border: none;
                background: #1e1e1e;
                width: 10px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical {
                background: #555555;
                min-height: 20px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover {
                background: #777777;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                border: none;
                background: none;
            }
            QScrollBar:horizontal {
                border: none;
                background: #1e1e1e;
                height: 10px;
                border-radius: 5px;
            }
            QScrollBar::handle:horizontal {
                background: #555555;
                min-width: 20px;
                border-radius: 5px;
            }
            QScrollBar::handle:horizontal:hover {
                background: #777777;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                border: none;
                background: none;
            }
            QSlider::groove:horizontal {
                border-radius: 4px;
                height: 8px;
                background: #3a3a3a;
            }
            QSlider::handle:horizontal {
                background: #ffffff;
                width: 16px;
                height: 16px;
                margin: -4px 0;
                border-radius: 8px;
            }
        """)
        self.current_row_height = 160
        
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        self.main_layout = QVBoxLayout(main_widget)
        self.main_layout.setContentsMargins(20, 20, 20, 20)
        self.main_layout.setSpacing(15)
        
        self.title_edit = QLineEdit("排行榜")
        self.title_edit.setAlignment(Qt.AlignCenter)
        self.title_edit.setStyleSheet("""
            QLineEdit {
                background-color: transparent;
                border: none;
                color: #ffffff;
                font-size: 40px;
                font-weight: bold;
                padding: 10px;
                margin-bottom: 10px;
            }
            QLineEdit:hover {
                background-color: #1e1e1e;
                border-radius: 10px;
            }
            QLineEdit:focus {
                background-color: #1e1e1e;
                border-radius: 10px;
                border: 2px solid #3a3a3a;
            }
        """)
        self.main_layout.addWidget(self.title_edit)
        
        self.tiers_layout = QVBoxLayout()
        self.tiers_layout.setSpacing(8)
        self.main_layout.addLayout(self.tiers_layout)
        
        control_layout = QHBoxLayout()
        self.add_tier_btn = QPushButton("➕ 添加排名等级")
        self.add_tier_btn.clicked.connect(self.add_tier)
        self.import_btn = QPushButton("🖼️ 导入图片")
        self.import_btn.clicked.connect(self.import_images)
        
        self.slider_label = QLabel("调整尺寸:")
        self.slider_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.size_slider = QSlider(Qt.Horizontal)
        self.size_slider.setRange(80, 400)
        self.size_slider.setValue(self.current_row_height)
        self.size_slider.setFixedWidth(200)
        self.size_slider.valueChanged.connect(self.on_size_changed)
        
        control_layout.addWidget(self.add_tier_btn)
        control_layout.addWidget(self.import_btn)
        control_layout.addSpacing(20)
        control_layout.addWidget(self.slider_label)
        control_layout.addWidget(self.size_slider)
        control_layout.addStretch()
        self.main_layout.addLayout(control_layout)
        
        pool_header_layout = QHBoxLayout()
        pool_label = QLabel("📥 图片拖拉区")
        pool_label.setStyleSheet("font-weight: bold; font-size: 16px;")
        pool_header_layout.addWidget(pool_label)
        pool_header_layout.addStretch()
        self.trash_area = TrashArea()
        pool_header_layout.addWidget(self.trash_area)
        self.main_layout.addLayout(pool_header_layout)
        
        self.pool_area = DropArea(self.current_row_height, Qt.AlignLeft | Qt.AlignTop)
        self.pool_scroll = QScrollArea()
        self.pool_scroll.setWidgetResizable(True)
        self.pool_scroll.setWidget(self.pool_area)
        self.pool_scroll.setMinimumHeight(220)
        self.main_layout.addWidget(self.pool_scroll)
        
        self.init_default_tiers()

    def init_default_tiers(self):
        defaults = [("S", "#ff7f7f"), ("A", "#ffbf7f"), ("B", "#ffff7f"), ("C", "#7fff7f")]
        for name, color in defaults:
            self.tiers_layout.addWidget(TierRow(name, color, self.current_row_height))

    def add_tier(self):
        name, ok = QInputDialog.getText(self, "新增等级", "输入等级名称 (如 SS, D):")
        if ok and name:
            color = QColorDialog.getColor()
            if color.isValid():
                self.tiers_layout.addWidget(TierRow(name, color.name(), self.current_row_height))

    def import_images(self):
        files, _ = QFileDialog.getOpenFileNames(self, "选择图片", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        image_size = int(self.current_row_height * 0.9)
        for file_path in files:
            img = DraggableImage(image_path=file_path, size=image_size)
            self.pool_area.layout.addWidget(img)

    def on_size_changed(self, value):
        self.current_row_height = value
        image_size = int(value * 0.9)
        for img in self.findChildren(DraggableImage):
            img.update_size(image_size)
        for row in self.findChildren(TierRow):
            row.update_size(value)
        self.pool_area.update_size(value)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TierListApp()
    window.show()
    sys.exit(app.exec_())