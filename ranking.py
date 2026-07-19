import sys
import urllib.request
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QFileDialog,
                             QScrollArea, QColorDialog, QFrame, QInputDialog,
                             QSlider, QLineEdit, QMessageBox, QLayout, QSizePolicy)
from PyQt5.QtCore import Qt, QMimeData, pyqtSignal, QByteArray, QBuffer, QIODevice, QPoint, QRect, QSize
from PyQt5.QtGui import QDrag, QPixmap, QColor, QImage


# ---------- 自定义流式布局 ----------
class FlowLayout(QLayout):
    def __init__(self, parent=None, margin=0, spacing=-1):
        super().__init__(parent)
        self.setContentsMargins(margin, margin, margin, margin)
        self.setSpacing(spacing)
        self.itemList = []

    def __del__(self):
        item = self.takeAt(0)
        while item:
            item = self.takeAt(0)

    def addItem(self, item):
        self.insertItem(-1, item)

    def insertItem(self, index, item):
        if index < 0 or index > len(self.itemList):
            index = len(self.itemList)
        self.itemList.insert(index, item)

    def count(self):
        return len(self.itemList)

    def itemAt(self, index):
        if 0 <= index < len(self.itemList):
            return self.itemList[index]
        return None

    def takeAt(self, index):
        if 0 <= index < len(self.itemList):
            return self.itemList.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self.doLayout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self.doLayout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self.itemList:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def doLayout(self, rect, testOnly):
        x = rect.x() + self.contentsMargins().left()
        y = rect.y() + self.contentsMargins().top()
        lineHeight = 0

        for item in self.itemList:
            wid = item.widget()
            if not wid:
                continue
            spaceX = self.spacing() + wid.style().layoutSpacing(
                QSizePolicy.PushButton, QSizePolicy.PushButton, Qt.Horizontal)
            spaceY = self.spacing() + wid.style().layoutSpacing(
                QSizePolicy.PushButton, QSizePolicy.PushButton, Qt.Vertical)
            nextX = x + item.sizeHint().width() + spaceX
            if nextX - spaceX > rect.right() + 1 and lineHeight > 0:
                x = rect.x() + self.contentsMargins().left()
                y = y + lineHeight + spaceY
                nextX = x + item.sizeHint().width() + spaceX
                lineHeight = 0

            if not testOnly:
                item.setGeometry(QRect(QPoint(x, y), item.sizeHint()))

            x = nextX
            lineHeight = max(lineHeight, item.sizeHint().height())

        return y + lineHeight - rect.y() + self.contentsMargins().bottom()


# ---------- 可点击标签 ----------
class ClickableLabel(QLabel):
    clicked = pyqtSignal()
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


# ---------- 可拖拽图片 ----------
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
        if not self.original_pixmap.isNull():
            if self.original_pixmap.width() > 500 or self.original_pixmap.height() > 500:
                self.original_pixmap = self.original_pixmap.scaled(
                    500, 500, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.update_size(size)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background-color: transparent; border-radius: 8px;")

    def update_size(self, size):
        self.current_size = size
        if not self.original_pixmap.isNull():
            pixmap = self.original_pixmap.scaled(
                size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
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


# ---------- 垃圾桶区域 ----------
class TrashArea(QFrame):
    def __init__(self, is_dark=True):
        super().__init__()
        self.setAcceptDrops(True)
        self.setFixedSize(140, 60)
        self.is_dark = is_dark
        self.main_layout = QVBoxLayout()
        self.main_layout.setAlignment(Qt.AlignCenter)
        self.setLayout(self.main_layout)
        self.lbl = QLabel("🗑️ 拖至此处删除")
        self.lbl.setStyleSheet(
            "color: #ff4c4c; font-weight: bold; font-size: 14px; border: none; background: transparent;")
        self.main_layout.addWidget(self.lbl)
        self.update_style()

    def update_theme(self, is_dark):
        self.is_dark = is_dark
        self.update_style()

    def update_style(self):
        bg = "#2b1a1a" if self.is_dark else "#ffe6e6"
        self.setStyleSheet(
            f"QFrame {{ background-color: {bg}; border: 2px dashed #ff4c4c; border-radius: 10px; }}")

    def dragEnterEvent(self, event):
        if isinstance(event.source(), DraggableImage):
            event.acceptProposedAction()

    def dropEvent(self, event):
        source_widget = event.source()
        if isinstance(source_widget, DraggableImage):
            source_widget.setParent(None)
            source_widget.deleteLater()
            event.acceptProposedAction()


# ---------- 可拖放区域（图片池 / 等级行） ----------
class DropArea(QFrame):
    def __init__(self, row_height, alignment, is_dark=True, area_type="pool", tier_color="#ffffff"):
        super().__init__()
        self.setAcceptDrops(True)
        self.is_dark = is_dark
        self.current_height = row_height
        self.area_type = area_type
        self.tier_color = tier_color
        self.main_layout = FlowLayout(self, margin=10, spacing=10)
        self.main_layout.setAlignment(alignment)
        self.setLayout(self.main_layout)
        self.update_style()

    def set_tier_color(self, color_hex):
        self.tier_color = color_hex
        self.update_style()

    def update_size(self, row_height):
        self.current_height = row_height
        self.update_style()

    def update_theme(self, is_dark):
        self.is_dark = is_dark
        self.update_style()

    def update_style(self):
        if self.is_dark:
            bg = "#2a2a2a"
            border = "none"
        else:
            if self.area_type == "pool":
                bg = "#ffffff"
                border = "2px dashed #cccccc"
            else:
                c = QColor(self.tier_color)
                bg = f"rgba({c.red()}, {c.green()}, {c.blue()}, 0.2)"
                border = "none"
        self.setStyleSheet(
            f"QFrame {{ border: {border}; background-color: {bg}; border-radius: 10px; }}")

    def dragEnterEvent(self, event):
        if isinstance(event.source(), DraggableImage):
            event.acceptProposedAction()
        elif event.mimeData().hasUrls() or event.mimeData().hasImage():
            event.acceptProposedAction()

    def dropEvent(self, event):
        source_widget = event.source()
        if isinstance(source_widget, DraggableImage):
            target_widget = self.childAt(event.pos())
            if isinstance(target_widget, DraggableImage) and target_widget != source_widget:
                # 交换两个图片所在的布局
                src_layout = source_widget.parentWidget().layout()
                tgt_layout = target_widget.parentWidget().layout()
                if src_layout is None or tgt_layout is None:
                    event.ignore()
                    return

                # 暂缓布局更新，防止布局在修改过程中重绘导致崩溃
                src_layout.setEnabled(False)
                tgt_layout.setEnabled(False)

                # 从布局中移除控件（不销毁）
                src_layout.removeWidget(source_widget)
                tgt_layout.removeWidget(target_widget)

                # 将控件加入对方布局
                # 注意：需要先将控件设为空父对象，否则 addWidget 会认为父对象已存在而产生警告
                source_widget.setParent(None)
                target_widget.setParent(None)
                tgt_layout.addWidget(source_widget)
                src_layout.addWidget(target_widget)

                # 恢复布局更新并刷新
                src_layout.setEnabled(True)
                tgt_layout.setEnabled(True)
                src_layout.update()
                tgt_layout.update()

                event.acceptProposedAction()
                return
            else:
                # 没有碰撞到其他图片，直接移动到当前区域
                self.main_layout.addWidget(source_widget)
                event.acceptProposedAction()
                return

        # 处理从外部拖入的图片（文件/网络/剪贴板）
        mime = event.mimeData()
        current_size = int(self.window().current_row_height * 0.9)
        if mime.hasImage():
            image = QImage(mime.imageData())
            if not image.isNull():
                pixmap = QPixmap.fromImage(image)
                ba = QByteArray()
                buffer = QBuffer(ba)
                buffer.open(QIODevice.WriteOnly)
                pixmap.save(buffer, "PNG")
                img = DraggableImage(image_data=ba.data(), size=current_size)
                if not img.original_pixmap.isNull():
                    self.main_layout.addWidget(img)
                else:
                    img.deleteLater()
                event.acceptProposedAction()
                return

        if mime.hasUrls():
            for url in mime.urls():
                if url.isLocalFile():
                    img = DraggableImage(image_path=url.toLocalFile(), size=current_size)
                    if not img.original_pixmap.isNull():
                        self.main_layout.addWidget(img)
                    else:
                        img.deleteLater()
                elif url.scheme() in ['http', 'https']:
                    try:
                        req = urllib.request.Request(url.toString(),
                                                     headers={'User-Agent': 'Mozilla/5.0'})
                        with urllib.request.urlopen(req, timeout=5) as response:
                            data = response.read()
                        img = DraggableImage(image_data=data, size=current_size)
                        if not img.original_pixmap.isNull():
                            self.main_layout.addWidget(img)
                        else:
                            img.deleteLater()
                    except Exception as e:
                        QMessageBox.warning(self, "加载失败",
                                            f"无法从网络加载图片：{url.toString()}\n错误：{str(e)}")
                else:
                    QMessageBox.information(self, "不支持",
                                            f"暂不支持此来源的图片：{url.toString()}")
            event.acceptProposedAction()


# ---------- 等级行 ----------
class TierRow(QWidget):
    def __init__(self, name, color_hex, row_height, is_dark=True):
        super().__init__()
        self.current_name = name
        self.current_color = color_hex
        self.is_dark = is_dark
        self.main_layout = QHBoxLayout()
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(5)
        self.setLayout(self.main_layout)
        self.label = ClickableLabel(self.current_name)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.clicked.connect(self.edit_tier)
        self.drop_area = DropArea(row_height, Qt.AlignLeft | Qt.AlignVCenter,
                                  is_dark, area_type="tier", tier_color=color_hex)
        self.main_layout.addWidget(self.label)
        self.main_layout.addWidget(self.drop_area)
        self.update_style()
        self.update_size(row_height)

    def update_style(self):
        text_color = "#1a1a1a" if self.is_dark else "#1a1a1a"
        self.label.setStyleSheet(
            f"QLabel {{ background-color: {self.current_color}; color: {text_color}; "
            f"font-weight: bold; font-size: 28px; border-radius: 10px; }}")

    def update_size(self, row_height):
        self.label.setFixedSize(int(row_height * 1.2), row_height)
        self.drop_area.update_size(row_height)

    def update_theme(self, is_dark):
        self.is_dark = is_dark
        self.drop_area.update_theme(is_dark)
        self.update_style()

    def edit_tier(self):
        name, ok = QInputDialog.getText(self, "修改等级", "修改名称:", text=self.current_name)
        if ok and name.strip():
            self.current_name = name
            self.label.setText(self.current_name)
            color = QColorDialog.getColor(QColor(self.current_color), self, "修改颜色")
            if color.isValid():
                self.current_color = color.name()
                self.drop_area.set_tier_color(self.current_color)
            self.update_style()


# ---------- 主窗口 ----------
class TierListApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tier List Maker")
        self.resize(1000, 800)
        self.current_row_height = 160
        self.is_dark_mode = True
        self.is_display_mode = False

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        self.main_layout = QVBoxLayout(main_widget)
        self.main_layout.setContentsMargins(20, 20, 20, 20)
        self.main_layout.setSpacing(15)

        # 顶部按钮栏
        top_bar = QHBoxLayout()
        top_bar.addStretch()
        self.theme_btn = QPushButton("🌓 切换主题")
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.display_btn = QPushButton("👁️ 展示模式")
        self.display_btn.clicked.connect(self.toggle_display)
        top_bar.addWidget(self.theme_btn)
        top_bar.addWidget(self.display_btn)
        self.main_layout.addLayout(top_bar)

        # 标题区域
        title_l = QVBoxLayout()
        title_l.setSpacing(0)
        self.title_edit = QLineEdit("我的排行榜")
        self.title_edit.setAlignment(Qt.AlignCenter)
        self.author_edit = QLineEdit("by  ~")
        self.author_edit.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        title_l.addWidget(self.title_edit)
        title_l.addWidget(self.author_edit)
        self.main_layout.addLayout(title_l)

        # 控制栏
        self.controls = QWidget()
        ctrl_l = QHBoxLayout(self.controls)
        ctrl_l.setContentsMargins(0, 0, 0, 0)
        self.add_b = QPushButton("➕ 添加等级")
        self.add_b.clicked.connect(self.add_tier)
        self.import_b = QPushButton("🖼️ 导入")
        self.import_b.clicked.connect(self.import_images)
        self.size_s = QSlider(Qt.Horizontal)
        self.size_s.setRange(80, 400)
        self.size_s.setValue(self.current_row_height)
        self.size_s.setFixedWidth(200)
        self.size_s.valueChanged.connect(self.on_size_changed)
        ctrl_l.addWidget(self.add_b)
        ctrl_l.addWidget(self.import_b)
        ctrl_l.addWidget(QLabel("尺寸:"))
        ctrl_l.addWidget(self.size_s)
        ctrl_l.addStretch()
        self.main_layout.addWidget(self.controls)

        # 等级行容器
        self.tiers_l = QVBoxLayout()
        self.tiers_l.setSpacing(8)
        self.tiers_l.setAlignment(Qt.AlignTop)
        self.main_layout.addLayout(self.tiers_l)

        # 底部图片池
        self.pool_w = QWidget()
        pool_l = QVBoxLayout(self.pool_w)
        pool_l.setContentsMargins(0, 0, 0, 0)
        pool_h = QHBoxLayout()
        pool_h.addWidget(QLabel("📥 图片拖拉区"))
        pool_h.addStretch()
        self.trash = TrashArea(self.is_dark_mode)
        pool_h.addWidget(self.trash)
        pool_l.addLayout(pool_h)
        self.pool_area = DropArea(self.current_row_height,
                                  Qt.AlignLeft | Qt.AlignTop,
                                  self.is_dark_mode,
                                  area_type="pool")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.pool_area)
        scroll.setMinimumHeight(220)
        pool_l.addWidget(scroll)
        self.main_layout.addWidget(self.pool_w)

        self.apply_theme()
        self.init_default_tiers()

    def toggle_display(self):
        self.is_display_mode = not self.is_display_mode
        self.controls.setVisible(not self.is_display_mode)
        self.pool_w.setVisible(not self.is_display_mode)
        self.display_btn.setText("✏️ 退出展示" if self.is_display_mode else "👁️ 展示模式")

    def toggle_theme(self):
        self.is_dark_mode = not self.is_dark_mode
        self.apply_theme()
        self.trash.update_theme(self.is_dark_mode)
        self.pool_area.update_theme(self.is_dark_mode)
        for r in self.findChildren(TierRow):
            r.update_theme(self.is_dark_mode)

    def apply_theme(self):
        if self.is_dark_mode:
            c_bg = "#121212"
            c_text = "#e0e0e0"
            btn_bg = "#3a3a3a"
            btn_text = "#ffffff"
        else:
            c_bg = "#f5f5f5"
            c_text = "#121212"
            btn_bg = "#e0e0e0"
            btn_text = "#121212"

        self.setStyleSheet(
            f"QMainWindow {{ background-color: {c_bg}; }} "
            f"QLabel {{ color: {c_text}; }} "
            f"QPushButton {{ background-color: {btn_bg}; color: {btn_text}; "
            f"border-radius: 5px; padding: 5px; }}"
        )
        self.title_edit.setStyleSheet(
            f"background: transparent; border: none; color: {c_text}; font-size: 40px; font-weight: bold;"
        )
        self.author_edit.setStyleSheet(
            f"background: transparent; border: none; color: #888; font-size: 18px;"
        )

    def init_default_tiers(self):
        for n, c in [("S", "#ff7f7f"), ("A", "#ffbf7f"), ("B", "#ffff7f"), ("C", "#7fff7f")]:
            self.tiers_l.addWidget(TierRow(n, c, self.current_row_height, self.is_dark_mode))

    def add_tier(self):
        n, ok = QInputDialog.getText(self, "新增等级", "输入等级名称:")
        if ok and n:
            c = QColorDialog.getColor()
            if c.isValid():
                self.tiers_l.addWidget(TierRow(n, c.name(), self.current_row_height, self.is_dark_mode))

    def import_images(self):
        fs, _ = QFileDialog.getOpenFileNames(self, "选择图片", "",
                                             "Images (*.png *.jpg *.jpeg *.bmp)")
        for f in fs:
            img = DraggableImage(image_path=f, size=int(self.current_row_height * 0.9))
            if not img.original_pixmap.isNull():
                self.pool_area.main_layout.addWidget(img)

    def on_size_changed(self, v):
        self.current_row_height = v
        size = int(v * 0.9)
        for i in self.findChildren(DraggableImage):
            i.update_size(size)
        for r in self.findChildren(TierRow):
            r.update_size(v)
        self.pool_area.update_size(v)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TierListApp()
    window.show()
    sys.exit(app.exec_())