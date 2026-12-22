# -*- coding: utf-8 -*-
"""中文轮廓字 —— 给 Genesis 加中文（轮廓字 / 空心字）

Genesis 自带的 add_text 只有 ASCII 笔画字体，中文得自己造。这里不依赖汉字库：
    系统字体（宋体/黑体/微软雅黑/楷体…）→ QPainterPath 取字形轮廓
    → 曲线打散成折线 → Genesis 的 add_line 逐段画出来
跟 pcbren 那篇《PCB Genesis增加轮廓字 实现原理》一个路子，只是取轮廓用 Qt，
不用装 .NET / PIL / 字体解析库。

插件形态：源码插件（RUN="ui"），界面预览 → 写一份 csh 脚本 → script_run 交给 Genesis 批量执行。

跟主程序的关系：
    界面        build_ui(ctx) 在主程序里弹窗
    发指令      ctx.com("script_run,...")  → 经主程序网关交给 Genesis
    读设置      ctx.settings（商店 → 已安装 → 设置 里改）
"""
import math
import os
import tempfile
import threading
import time

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox,
                             QFontComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
                             QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
                             QVBoxLayout, QWidget)

try:
    import cn_outline
    import genesis_point
except ImportError:                             # 插件目录没在 sys.path 时自己补一下
    import sys as _sys
    _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import cn_outline
    import genesis_point


# ============================================================
# 设置（商店「已安装 → 设置」按这份声明画控件，也是界面的默认值）
# ============================================================
SETTINGS = {
    "title": "中文轮廓字设置",
    "fields": [
        {"key": "font", "label": "默认字体", "type": "text",
         "default": "Microsoft YaHei", "help": "写系统里的字体名，例如 SimSun / SimHei"},
        {"key": "height", "label": "默认字高 (mm)", "type": "float", "default": 3.0,
         "min": 0.2, "max": 200},
        {"key": "symbol", "label": "默认符号（线宽）", "type": "text", "default": "r500",
         "help": "Genesis 符号库里的名字，例如 r500 = 0.5mm 圆；留空则不写 symbol（零宽线）"},
        {"key": "layer", "label": "默认层", "type": "text", "default": "",
         "help": "留空＝用当前受影响层；填了就 affected_layer 指到这一层"},
        {"key": "attrs", "label": "加属性", "type": "bool", "default": False,
         "help": "勾上则 add_line 带 attributes=yes（沿当前属性），一般不用"},
    ],
}

RUN = "ui"

TITLE = "中文轮廓字"


# ============================================================
# 一、折线 → Genesis 指令
# ============================================================
def _num(value):
    """数字转指令里的写法：去掉多余的 0，负数照常"""
    text = ("%.6f" % float(value)).rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def build_commands(polylines, symbol="r500", layer="", attrs=False,
                   polarity="positive"):
    """折线 → add_line 指令列表（不含 units / affected_layer）"""
    sym = str(symbol or "").strip()
    tail = ",polarity=%s%s" % (polarity, ",attributes=yes" if attrs else "")
    cmds = []
    for poly in polylines:
        for i in range(len(poly) - 1):
            xs, ys = poly[i]
            xe, ye = poly[i + 1]
            if abs(xs - xe) < 1e-9 and abs(ys - ye) < 1e-9:
                continue
            cmd = "add_line,xs=%s,ys=%s,xe=%s,ye=%s" % (
                _num(xs), _num(ys), _num(xe), _num(ye))
            if sym:
                cmd += ",symbol=%s" % sym
            cmds.append(cmd + tail)
    return cmds


def build_csh(cmds, layer="", log_path="", first_count=1):
    """生成 csh 脚本：单位、受影响层、逐条 add_line，首条结果写进日志文件

    跟 group.csh 一个写法（Genesis 的 csh 里有 COM 这个内建命令），
    走 script_run 一次执行，比一条一条走网关快得多。
    """
    lines = ["#!$GENESIS_HOME/bin/csh -f",
             "# 中文轮廓字：由脚本工坊「中文轮廓字」插件生成",
             "COM units,type=mm"]
    if str(layer or "").strip():
        lines.append("COM affected_layer,name=%s,mode=Single,affected=Yes"
                     % str(layer).strip())
    log = str(log_path or "").replace("\\", "/")
    for idx, cmd in enumerate(cmds):
        lines.append("COM %s" % cmd)
        if log and idx == max(0, int(first_count) - 1):
            lines.append('echo "FIRST=$COMANS" > %s' % log)
    if log:
        lines.append('echo "DONE" >> %s' % log)
    return "\n".join(lines) + "\n"


def script_path(name="cn_text"):
    """临时目录里放一份 csh（每次生成换文件名，避免 Genesis 读到旧的）"""
    folder = os.environ.get("TEMP") or os.environ.get("TMP") or tempfile.gettempdir()
    folder = os.path.join(folder, "GenScriptCN")
    try:
        os.makedirs(folder, exist_ok=True)
    except Exception:
        folder = tempfile.gettempdir()
    return os.path.join(folder, "%s_%d_%d.csh" % (name, os.getpid(),
                                                  int(time.time() * 1000) % 100000))


def run_in_genesis(ctx, cmds, layer="", log_cb=None, symbol=""):
    """写脚本 → script_run 交给 Genesis；返回 (ok, msg)

    首条 add_line 的 COMANS 会被写进日志文件，读回来能判断符号/层对不对
    （符号不存在时 Genesis 报 ERROR，这里能看见）。
    """
    say = log_cb or (lambda s: None)
    path = script_path()
    log_path = path[:-4] + ".log"
    try:
        os.remove(log_path)
    except Exception:
        pass
    text = build_csh(cmds, layer=layer, log_path=log_path)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    say("脚本已生成：%s（%d 条指令）" % (path, len(cmds) + 2))

    try:
        job = str(getattr(ctx, "job", "") or "")
        step = str(getattr(ctx, "step", "") or "")
        cmd = ("script_run,name=%s,dirmode=global,params=,env1=JOB=%s,env2=STEP=%s"
               % (path.replace("\\", "/"), job, step))
        ctx.com(cmd, timeout=300)
    except Exception as exc:
        return False, "script_run 失败：%s" % str(exc)[:160]

    first = ""
    for _ in range(40):
        try:
            with open(log_path, "r", encoding="utf-8", errors="ignore") as fh:
                data = fh.read()
            if "DONE" in data:
                break
            for line in data.splitlines():
                if line.startswith("FIRST="):
                    first = line[6:].strip()
        except Exception:
            pass
        time.sleep(0.15)
    if "ERROR" in first.upper():
        return False, ("Genesis 报错：%s\n（多半是符号「%s」不存在，或层名写错；"
                       "换个已有符号再试）" % (first[:120], symbol or "空"))
    if first:
        return True, "已画进 Genesis（%d 条线），首条返回：%s" % (len(cmds), first[:40])
    return True, "指令已发给 Genesis（%d 条线），日志文件：%s" % (len(cmds), log_path)


def write_export(path, cmds, layer=""):
    """导出 csh 给别的机器用"""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(build_csh(cmds, layer=layer, log_path=""))
    return path


# ============================================================
# 二、预览控件
# ============================================================
class OutlinePreview(QWidget):
    """把折线按 mm 等比画出来（y 向上），给个比例尺和尺寸标注"""

    def __init__(self, parent=None):
        super(OutlinePreview, self).__init__(parent)
        self.result = None
        self.setMinimumSize(320, 220)

    def set_result(self, result):
        self.result = result
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#ffffff"))
        # 底纹：淡灰细线
        p.setPen(QPen(QColor("#eef1f5"), 1))
        step = 24
        for x in range(0, self.width(), step):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), step):
            p.drawLine(0, y, self.width(), y)

        res = self.result
        if not res or not res.get("polylines"):
            p.setPen(QColor("#9aa3af"))
            p.drawText(self.rect(), Qt.AlignCenter, "这里预览轮廓\n左边改文字，自动刷新")
            return

        width = res["width"] or 1.0
        height = res["height"] or 1.0
        minx, miny, maxx, maxy = cn_outline.extent(res["polylines"])
        s = cn_outline.preview_scale(width, height, self.width(), self.height(), 26)
        p.save()
        p.translate(22, self.height() - 22)
        p.scale(s, -s)
        p.translate(-minx, -miny)               # 文字可能被平移到很远，先拉回视口
        pen = QPen(QColor("#c0392b"), 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        pen.setCosmetic(True)                   # 线宽固定 1.4px，不随放大变粗
        p.setPen(pen)
        for poly in res["polylines"]:
            p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in poly]))
        p.restore()

        # 尺寸标注
        p.setPen(QColor("#59616d"))
        font = QFont(p.font())
        font.setPointSize(8)
        p.setFont(font)
        p.drawText(QRectF(8, 6, self.width() - 16, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   "宽 %.2f × 高 %.2f mm · %d 段" % (width, height, res["segments"]))


# ============================================================
# 三、界面
# ============================================================
def _qss():
    try:
        from ui.style import build_qss
        return build_qss("light")
    except Exception:
        return ""


class PickHint(QWidget):
    """取点时浮在最上面的小提示条（不抢焦点，鼠标还能点 Genesis）"""

    def __init__(self, parent=None):
        super(PickHint, self).__init__(None)
        self.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setStyleSheet(
            "PickHint{background:#1f2733;border-radius:8px;}"
            "QLabel{color:#f4f6f9;font-size:13px;}"
            "QLabel#xy{color:#7fd1a6;font-size:12px;}"
            "QPushButton{background:#33405a;color:#e8ecf3;border:0;border-radius:6px;"
            "padding:4px 10px;font-size:12px;}"
            "QPushButton:hover{background:#40506f;}")
        self.setObjectName("PickHint")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 10, 8)
        lay.setSpacing(10)
        self.lbl = QLabel("在 Genesis 里单击取点", self)
        self.lbl_xy = QLabel("X —  Y —", self)
        self.lbl_xy.setObjectName("xy")
        self.btn = QPushButton("取消 (Esc)", self)
        lay.addWidget(self.lbl)
        lay.addWidget(self.lbl_xy)
        lay.addWidget(self.btn)

    def set_xy(self, xy):
        if xy:
            self.lbl_xy.setText("X %.3f   Y %.3f" % (xy[0], xy[1]))
        else:
            self.lbl_xy.setText("X —  Y —（把鼠标移到 Genesis 视图里）")

    def say(self, text):
        self.lbl.setText(str(text))


class CnTextDialog(QDialog):
    """中文轮廓字：左边参数、右边预览、底下生成"""

    sig_done = pyqtSignal(bool, str)

    def __init__(self, ctx, parent=None):
        # 插件跑在独立进程里时，ctx.window 是 RemoteWindow（不是 QWidget），不能直接当 parent
        if parent is None:
            parent = getattr(ctx, "window", None)
        if not isinstance(parent, QWidget):
            parent = None
        super(CnTextDialog, self).__init__(parent)
        self.ctx = ctx
        self.result = None
        self._busy = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(160)
        self._timer.timeout.connect(self.refresh_preview)

        self.setWindowTitle(TITLE)
        style = _qss()
        if style:
            self.setStyleSheet(style)
        self.resize(860, 520)

        root = QHBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(14)

        # ---------------------------------------------------- 左：参数
        left = QVBoxLayout()
        left.setSpacing(8)
        form_host = QFrame(self)
        form_host.setObjectName("CtxCard")
        form = QFormLayout(form_host)
        form.setContentsMargins(12, 10, 12, 10)
        form.setSpacing(8)

        self.ed_text = QPlainTextEdit(form_host)
        self.ed_text.setPlaceholderText("要加的中文，可以多行")
        self.ed_text.setPlainText("共赢加油")
        self.ed_text.setFixedHeight(78)
        self.ed_text.textChanged.connect(self._kick)
        form.addRow("文字", self.ed_text)

        self.cb_font = QFontComboBox(form_host)
        self.cb_font.setCurrentFont(QFont(self._setting("font", "Microsoft YaHei")))
        self.cb_font.currentFontChanged.connect(self._kick)
        form.addRow("字体", self.cb_font)

        self.chk_bold = QCheckBox("加粗", form_host)
        self.chk_bold.toggled.connect(self._kick)
        form.addRow("", self.chk_bold)

        self.sp_height = self._spin(0.2, 200.0, float(self._setting("height", 3.0)),
                                    0.5, " mm")
        self.sp_height.valueChanged.connect(self._kick)
        form.addRow("字高", self.sp_height)

        self.sp_gap = self._spin(0.0, 200.0, 5.0, 1.0, " %")
        self.sp_gap.valueChanged.connect(self._kick)
        form.addRow("字距", self.sp_gap)

        self.sp_line = self._spin(0.6, 5.0, 1.35, 0.05, " 倍")
        self.sp_line.valueChanged.connect(self._kick)
        form.addRow("行距", self.sp_line)

        self.ed_symbol = QLineEdit(str(self._setting("symbol", "r500")), form_host)
        self.ed_symbol.setPlaceholderText("符号名，例如 r500（留空=零宽线）")
        self.ed_symbol.textChanged.connect(self._kick)
        form.addRow("符号", self.ed_symbol)

        self.ed_layer = QLineEdit(str(self._setting("layer", "")), form_host)
        self.ed_layer.setPlaceholderText("留空＝当前受影响层")
        form.addRow("层", self.ed_layer)

        pos = QHBoxLayout()
        self.sp_x = self._spin(-100000.0, 100000.0, 0.0, 1.0)
        self.sp_y = self._spin(-100000.0, 100000.0, 0.0, 1.0)
        pos.addWidget(QLabel("X"))
        pos.addWidget(self.sp_x, 1)
        pos.addWidget(QLabel("Y"))
        pos.addWidget(self.sp_y, 1)
        form.addRow("左下角", self._wrap(pos))

        self.cb_anchor = QComboBox(form_host)
        self.cb_anchor.addItem("点在左下角", "lb")
        self.cb_anchor.addItem("点在中心", "c")
        self.cb_anchor.currentIndexChanged.connect(self._kick)
        form.addRow("取点锚位", self.cb_anchor)

        self.sp_angle = self._spin(-360.0, 360.0, 0.0, 15.0, " °")
        form.addRow("旋转", self.sp_angle)

        self.chk_mirror = QCheckBox("左右镜像", form_host)
        self.chk_mirror.toggled.connect(self._kick)
        form.addRow("", self.chk_mirror)

        left.addWidget(form_host)
        left.addStretch(1)
        root.addLayout(left, 0)

        # ---------------------------------------------------- 右：预览 + 按钮
        right = QVBoxLayout()
        right.setSpacing(8)
        self.preview = OutlinePreview(self)
        right.addWidget(self.preview, 1)

        self.lbl_hint = QLabel("轮廓字默认是空心；要实体字可以在 Genesis 里用 surface 填充。", self)
        self.lbl_hint.setProperty("muted", True)
        self.lbl_hint.setWordWrap(True)
        right.addWidget(self.lbl_hint)

        self.lbl_status = QLabel("", self)
        self.lbl_status.setWordWrap(True)
        right.addWidget(self.lbl_status)

        btns = QHBoxLayout()
        self.btn_export = QPushButton("导出 csh…", self)
        self.btn_export.setProperty("btnStyle", "secondary")
        self.btn_export.clicked.connect(self.on_export)
        btns.addWidget(self.btn_export)
        btns.addStretch(1)
        self.btn_close = QPushButton("关 闭", self)
        self.btn_close.setMinimumWidth(84)
        self.btn_close.clicked.connect(self.reject)
        btns.addWidget(self.btn_close)
        self.btn_pick = QPushButton("点击添加…", self)
        self.btn_pick.setProperty("btnStyle", "secondary")
        self.btn_pick.setMinimumWidth(104)
        self.btn_pick.setToolTip("点一下这个按钮，再去 Genesis 里单击，文字就画在那一点上")
        self.btn_pick.clicked.connect(self.start_pick)
        btns.addWidget(self.btn_pick)
        self.btn_go = QPushButton("画进 Genesis", self)
        self.btn_go.setProperty("btnStyle", "primary")
        self.btn_go.setMinimumWidth(130)
        self.btn_go.clicked.connect(self.on_generate)
        btns.addWidget(self.btn_go)
        right.addLayout(btns)
        root.addLayout(right, 1)

        self.sig_done.connect(self._on_done)
        self._refresh_status()
        self.refresh_preview()

    # ------------------------------------------------------------ 小工具
    @staticmethod
    def _wrap(layout):
        box = QWidget()
        box.setLayout(layout)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        return box

    @staticmethod
    def _spin(lo, hi, value, step, suffix=""):
        box = QDoubleSpinBox()
        box.setRange(lo, hi)
        box.setDecimals(3)
        box.setSingleStep(step)
        box.setValue(value)
        if suffix:
            box.setSuffix(suffix)
        return box

    def _setting(self, key, default=None):
        try:
            return self.ctx.settings.get(key, default)
        except Exception:
            return default

    def _kick(self):
        self._timer.start()

    def _refresh_status(self):
        try:
            st = self.ctx.status()
            ok = str(st.get("gw") or "") == "ok"
            job = st.get("job") or "-"
            step = st.get("step") or "-"
        except Exception:
            ok, job, step = False, "-", "-"
        if ok:
            self.lbl_status.setText("网关已连接   JOB=%s   STEP=%s" % (job, step))
            self.lbl_status.setStyleSheet("color:#1a7f45;")
        else:
            self.lbl_status.setText("网关没连上：先在主界面连 Genesis，再点「画进 Genesis」")
            self.lbl_status.setStyleSheet("color:#9a6400;")
        return ok

    # ------------------------------------------------------------ 预览
    def current_result(self):
        text = self.ed_text.toPlainText()
        if not text.strip():
            return None
        res = cn_outline.text_to_outlines(
            text,
            height_mm=self.sp_height.value(),
            font=self.cb_font.currentFont().family(),
            bold=self.chk_bold.isChecked(),
            spacing_pct=self.sp_gap.value(),
            line_spacing=self.sp_line.value(),
            x_mm=0.0, y_mm=0.0,
            angle_deg=self.sp_angle.value(),
            mirror=self.chk_mirror.isChecked())
        if not res or not res["polylines"]:
            return res
        # 锚位：X/Y 指的是左下角还是中心（旋转后按实际包围盒算，不是旋转前的宽高）
        minx, miny, maxx, maxy = cn_outline.extent(res["polylines"])
        if self.cb_anchor.currentData() == "c":
            dx = self.sp_x.value() - (minx + maxx) / 2.0
            dy = self.sp_y.value() - (miny + maxy) / 2.0
        else:
            dx = self.sp_x.value() - minx
            dy = self.sp_y.value() - miny
        if abs(dx) > 1e-9 or abs(dy) > 1e-9:
            res["polylines"] = [[(round(x + dx, 6), round(y + dy, 6)) for x, y in poly]
                                for poly in res["polylines"]]
        return res

    def refresh_preview(self):
        try:
            res = self.current_result()
        except Exception as exc:
            self.lbl_hint.setText("算轮廓失败：%s" % str(exc)[:100])
            return
        self.result = res
        self.preview.set_result(res)
        if res:
            self.lbl_hint.setText(
                "宽 %.2f × 高 %.2f mm，%d 段折线；线段会用符号「%s」画，符号在 Genesis 里必须已存在。"
                % (res["width"], res["height"], res["segments"],
                   self.ed_symbol.text().strip() or "无（零宽线）"))

    # ------------------------------------------------------------ 取点（点哪画哪）
    def start_pick(self):
        """点「点击添加」：窗口先收起来，去 Genesis 里点一下，回来直接画"""
        if self._busy:
            return
        if not self._refresh_status():
            QMessageBox.warning(self, TITLE, "网关没连上，先在主界面连 Genesis。")
            return
        if not self.result or not self.result["polylines"]:
            QMessageBox.warning(self, TITLE, "没有可画的轮廓，先输入文字。")
            return
        ok, why = genesis_point.can_read(getattr(self.ctx, "base_dir", None))
        if not ok:
            QMessageBox.warning(self, TITLE, why + "\n\n也可以直接在 X / Y 里填坐标，用「画进 Genesis」。")
            return

        self._pick_xy = None
        self._pick_wait_release = True           # 等这一下左键松开，别把点按钮那下算成取点
        self._pick_started = time.time()
        self.hide()
        self.pick_hint = PickHint()
        self.pick_hint.btn.clicked.connect(self._pick_cancel)
        self.pick_hint.adjustSize()
        self._place_hint()
        self.pick_hint.show()

        self._pick_timer = QTimer(self)
        self._pick_timer.setInterval(35)
        self._pick_timer.timeout.connect(self._pick_tick)
        self._pick_timer.start()

    def _place_hint(self):
        """提示条放在 Genesis 窗口上方居中；拿不到就放屏幕上方中间"""
        hint = getattr(self, "pick_hint", None)
        if hint is None:
            return
        hwnd = genesis_point.window_under_cursor()
        rect = None
        try:
            import ctypes
            from ctypes import wintypes
            r = wintypes.RECT()
            if hwnd and genesis_point.USER32.GetWindowRect(wintypes.HWND(hwnd),
                                                           ctypes.byref(r)):
                rect = (r.left, r.top, r.right, r.bottom)
        except Exception:
            rect = None
        if rect:
            x = (rect[0] + rect[2] - hint.width()) // 2
            y = rect[1] + 14
        else:
            screen = self.screen().availableGeometry() if self.screen() else None
            x = (screen.width() - hint.width()) // 2 if screen else 200
            y = (screen.top() + 40) if screen else 40
        hint.move(int(x), int(y))

    def _pick_tick(self):
        hint = getattr(self, "pick_hint", None)
        try:
            if genesis_point.esc_down():
                self._pick_cancel()
                return
            over = genesis_point.cursor_over_genesis()
            pressed = genesis_point.left_down()
            if self._pick_wait_release:
                if not pressed:
                    self._pick_wait_release = False
                elif time.time() - self._pick_started > 2.5:
                    self._pick_wait_release = False
                return
            if over:
                xy = genesis_point.read_xy(getattr(self.ctx, "base_dir", None))
                if xy:
                    self._pick_xy = xy
                    if hint:
                        hint.set_xy(xy)
            if pressed and over:
                xy = genesis_point.read_xy(getattr(self.ctx, "base_dir", None)) or self._pick_xy
                if xy:
                    self._pick_done(xy)
                else:
                    if hint:
                        hint.say("这里读不到坐标，换个位置再点")
        except Exception as exc:
            self._pick_cancel()
            self.lbl_status.setText("取点出错：%s" % str(exc)[:120])

    def _stop_pick(self, show=True):
        timer = getattr(self, "_pick_timer", None)
        if timer is not None:
            timer.stop()
            self._pick_timer = None
        hint = getattr(self, "pick_hint", None)
        if hint is not None:
            hint.hide()
            hint.deleteLater()
            self.pick_hint = None
        if show:
            self.show()
            self.raise_()
            self.activateWindow()

    def closeEvent(self, event):
        self._stop_pick(show=False)
        super(CnTextDialog, self).closeEvent(event)

    def _pick_cancel(self):
        self._stop_pick()
        self.lbl_status.setText("已取消取点")

    def _pick_done(self, xy):
        self._stop_pick()
        self.sp_x.setValue(round(float(xy[0]), 3))
        self.sp_y.setValue(round(float(xy[1]), 3))
        self.refresh_preview()
        self.lbl_status.setText("取到 X %.3f  Y %.3f，正在画…" % (xy[0], xy[1]))
        self.lbl_status.setStyleSheet("color:#1a7f45;")
        self.on_generate()

    # ------------------------------------------------------------ 生成
    def on_generate(self):
        if self._busy:
            return
        if not self._refresh_status():
            QMessageBox.warning(self, TITLE, "网关没连上，先在主界面连 Genesis。")
            return
        if not self.result or not self.result["polylines"]:
            QMessageBox.warning(self, TITLE, "没有可画的轮廓，先输入文字。")
            return
        cmds = build_commands(self.result["polylines"],
                              symbol=self.ed_symbol.text().strip(),
                              layer=self.ed_layer.text().strip())
        if not cmds:
            QMessageBox.warning(self, TITLE, "算出来 0 条线，检查一下文字和字体。")
            return
        if len(cmds) > 40000:
            ask = QMessageBox.question(self, TITLE,
                                       "这次要画 %d 条线，Genesis 可能要跑一会儿，继续？" % len(cmds),
                                       QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if ask != QMessageBox.Yes:
                return
        self._busy = True
        self.btn_go.setEnabled(False)
        self.lbl_status.setText("正在生成 %d 条线…" % len(cmds))
        self.lbl_status.setStyleSheet("color:#333b47;")
        threading.Thread(target=self._work, args=(cmds,), daemon=True).start()

    def _work(self, cmds):
        try:
            ok, msg = run_in_genesis(self.ctx, cmds,
                                     layer=self.ed_layer.text().strip(),
                                     symbol=self.ed_symbol.text().strip(),
                                     log_cb=lambda s: self.ctx.log("[中文轮廓字] " + s))
        except Exception as exc:
            ok, msg = False, "%s: %s" % (type(exc).__name__, exc)
        self.sig_done.emit(ok, msg)

    def _on_done(self, ok, msg):
        self._busy = False
        self.btn_go.setEnabled(True)
        self.lbl_status.setText(msg.split("\n")[0])
        self.lbl_status.setStyleSheet("color:#1a7f45;" if ok else "color:#b3261e;")
        if ok:
            self.ctx.log("[中文轮廓字] " + msg)
        else:
            QMessageBox.warning(self, TITLE, msg)

    # ------------------------------------------------------------ 导出
    def on_export(self):
        from PyQt5.QtWidgets import QFileDialog
        if not self.result or not self.result["polylines"]:
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出 csh", "中文轮廓字.csh",
                                              "Genesis 脚本 (*.csh);;所有文件 (*)")
        if not path:
            return
        cmds = build_commands(self.result["polylines"],
                              symbol=self.ed_symbol.text().strip(),
                              layer=self.ed_layer.text().strip())
        try:
            write_export(path, cmds, layer=self.ed_layer.text().strip())
        except Exception as exc:
            QMessageBox.warning(self, TITLE, "写文件失败：%s" % exc)
            return
        self.lbl_status.setText("已导出 %s（%d 条线）" % (path, len(cmds)))


def build_ui(ctx):
    """主程序点按钮 → 这里弹窗"""
    dlg = CnTextDialog(ctx)
    dlg.show()
    return dlg