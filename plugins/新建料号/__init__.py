# -*- coding: utf-8 -*-
"""新建料号 —— 脚本库源码插件（不打包，直接跑）

复现 CAM_POU 的 New_job 功能：
    查 Job 是否存在 → 查 step orig 是否存在 → 防重复建号
    → create_entity(job) → open_job → clipb_open_job → open_job
    → create_entity(step orig) → set_group(group.csh) → save_job
    → 复查 job / step 都在 → 按设置在本机建 JOB 文件夹 + 子文件夹
    → 成功后可以接着导入原稿（input 页参数）

跟主程序的关系：
    界面        build_ui(ctx) 在主程序里弹一个 Qt 窗口
    执行        run 在插件自己的进程里，崩了不影响主程序
    发指令      ctx.com("...")              → 经主程序网关发给 Genesis
    查状态      ctx.status() / ctx.job / ctx.step
    读设置      ctx.settings（商店 → 已安装 → 设置 里改，改完立刻生效）
    插件目录    ctx.dir（group.csh 就放在插件目录里）
"""
import os
import random
import re
import sys
import threading
import time

from PyQt5.QtCore import QObject, Qt, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QVBoxLayout)


# ============================================================
# 插件清单：商店卡片 / 已装列表 / 版本比对 / 运行方式都读这一份，不需要 plugin.json
# 必须全是字面量，主程序用 ast 静态读它（不 import、不执行插件代码）
# ============================================================
PLUGIN = {
    "name": "新建料号",
    "id": "new-job",
    "version": "1.0.0",
    "author": "PengShiQiang",
    "description": "输入料号一键建号：查重 → 建 JOB → 建 step orig → 设 group → 保存 → 复查，"
                   "再按设置在本机建 JOB 文件夹，成功后可直接导入原稿。",
    "tags": ["新建", "料号", "JOB", "流程"],
    "homepage": "https://github.com/PengShiQiang/genscript-plugins",
    "run": "ui",
    "entry": "__init__.py",
    "requires": [],
}


# ============================================================
# 设置（商店「已安装 → 设置」按这份声明画控件）
# ============================================================
SETTINGS = {
    "title": "新建料号设置",
    "fields": [
        {"key": "create_job_folder", "label": "同时建 JOB 文件夹", "type": "bool",
         "default": True, "help": "勾上就在工作目录里建一个和料号同名的文件夹"},
        {"key": "work_dir", "label": "工作目录", "type": "dir", "default": "D:/JOB",
         "help": "JOB 文件夹建在哪，支持 %VAR% 环境变量"},
        {"key": "folder_name_case", "label": "文件夹名大小写", "type": "choice",
         "default": "lower",
         "choices": [{"value": "lower", "label": "小写"}, {"value": "upper", "label": "大写"}]},
        {"key": "sub_folders", "label": "子文件夹", "type": "multiline",
         "default": "gerber\ncam\nmi", "help": "一行一个，全部建到 JOB 文件夹下面"},
        {"key": "save_close_current_job", "label": "建号前保存并关闭当前 JOB",
         "type": "bool", "default": True,
         "help": "Genesis 同时只开一个 JOB，当前开着别的就勾上"},
    ],
    "actions": [
        {"key": "open_workdir", "label": "打开工作目录", "confirm": False,
         "help": "在资源管理器里打开上面填的工作目录（没有就先建出来）"},
    ],
}

DEFAULT_STEP = "orig"
GROUP_CSH = "group.csh"


# ============================================================
# 一、小工具
# ============================================================
def _tmpdir():
    """Genesis 写 info 结果用的临时目录"""
    for key in ("GENESIS_TMP", "TEMP", "TMP"):
        val = os.environ.get(key, "")
        if val:
            path = val.replace("\\", "/")
            try:
                os.makedirs(path, exist_ok=True)
                return path
            except Exception:
                pass
    for path in ("C:/tmp", "/tmp"):
        try:
            os.makedirs(path, exist_ok=True)
            return path
        except Exception:
            pass
    return "."


def _plugin_dir(ctx):
    try:
        return ctx.dir or os.path.dirname(os.path.abspath(__file__))
    except Exception:
        return os.path.dirname(os.path.abspath(__file__))


def _sub_folders(ctx):
    raw = ctx.settings.get("sub_folders") or ""
    out = []
    for line in str(raw).replace(",", "\n").replace(";", "\n").split("\n"):
        name = line.strip().strip("/\\")
        if name and name not in out:
            out.append(name)
    return out


# ============================================================
# 二、查询 / 指令
# ============================================================
def entity_exists(ctx, etype, epath, retries=30):
    """用 info 命令查 entity 在不在：etype=job/step，epath=名称 或 "job/orig" """
    path = os.path.join(_tmpdir(), "newjob_%d_%d.txt"
                        % (os.getpid(), random.randint(0, 99999))).replace("\\", "/")
    cmd = ("info,out_file=%s,write_mode=replace,units=mm,"
           "args=-t %s -e %s -d EXISTS") % (path, etype, epath)
    ctx.com(cmd, timeout=30)

    text = ""
    for _ in range(retries):
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
            if text.strip():
                break
        except Exception:
            pass
        time.sleep(0.1)
    try:
        os.unlink(path)
    except Exception:
        pass
    return "yes" in text.lower()


def run_group_csh(ctx, job, step=DEFAULT_STEP):
    """设置 group：COM set_group 不生效，改跑插件目录里的 group.csh"""
    script = os.path.join(_plugin_dir(ctx), GROUP_CSH).replace("\\", "/")
    if not os.path.isfile(script.replace("/", "\\")):
        return False, "插件目录里缺 %s，group 没设上" % GROUP_CSH
    ctx.com("script_run,name=%s,dirmode=global,params=,env1=JOB=%s,env2=STEP=%s"
            % (script, job, step), timeout=60)
    return True, "group 设置指令已发出"


def save_close_current_job(ctx):
    """建号前把当前开着的 JOB 存盘关掉（Genesis 一次只开一个）"""
    try:
        cur = str(ctx.job or "").strip()
        if not cur or cur.lower() in ("none", "0"):
            return True, ""
        ctx.com("save_job,job=%s" % cur, timeout=60)
        ctx.com("close_job,job=%s" % cur, timeout=30)
        return True, "已保存并关闭当前 JOB %s" % cur
    except Exception as exc:
        return False, "保存/关闭当前 JOB 失败: %s" % str(exc)[:80]


def create_job_folders(ctx, name):
    """按设置在本机建 JOB 文件夹 + 子文件夹；失败不抛异常，交给调用方合并提示"""
    if not ctx.settings.get("create_job_folder", True):
        return True, ""

    case = str(ctx.settings.get("folder_name_case", "lower") or "lower").lower()
    fname = name.lower() if case == "lower" else name.upper()

    work = str(ctx.settings.get("work_dir") or "D:/JOB").strip()
    work = os.path.expandvars(work).replace("/", "\\")
    job_dir = os.path.join(work, fname)
    try:
        os.makedirs(job_dir, exist_ok=True)
    except Exception as exc:
        return False, "建 JOB 文件夹失败: %s（%s）" % (job_dir, exc)

    made = []
    for sub in _sub_folders(ctx):
        try:
            os.makedirs(os.path.join(job_dir, sub), exist_ok=True)
            made.append(sub)
        except Exception as exc:
            return False, "建子文件夹 %s 失败: %s" % (sub, exc)

    if made:
        return True, "已建文件夹: %s\\%s（子: %s）" % (work, fname, ", ".join(made))
    return True, "已建文件夹: %s\\%s" % (work, fname)


def create_new_job(ctx, name):
    """主流程，返回 (ok, msg)"""
    if entity_exists(ctx, "job", name):
        return False, "料号 %s 已存在，换个名字" % name

    if ctx.settings.get("save_close_current_job", True):
        ok_save, msg_save = save_close_current_job(ctx)
        if not ok_save:
            return False, msg_save

    ctx.com("create_entity,job=,is_fw=no,type=job,name=%s,db=genesis,fw_type=form"
            % name, timeout=60)
    ctx.com("open_job,job=%s" % name, timeout=30)
    ctx.com("clipb_open_job,job=%s,update_clipboard=view_job" % name, timeout=30)
    ctx.com("open_job,job=%s" % name, timeout=30)

    if entity_exists(ctx, "step", "%s/%s" % (name, DEFAULT_STEP)):
        return False, "step %s 已存在（job %s），换个名字" % (DEFAULT_STEP, name)

    ctx.com("create_entity,job=%s,is_fw=no,type=step,name=%s,db=genesis,fw_type=form"
            % (name, DEFAULT_STEP), timeout=60)

    ok, msg = run_group_csh(ctx, name, DEFAULT_STEP)
    if not ok:
        return False, msg

    ctx.com("save_job,job=%s,override=no" % name, timeout=60)

    if not (entity_exists(ctx, "job", name)
            and entity_exists(ctx, "step", "%s/%s" % (name, DEFAULT_STEP))):
        return False, "已执行创建，但复查没确认，请到 Genesis 看下 %s" % name

    ok_dir, msg_dir = create_job_folders(ctx, name)
    if not ok_dir:
        return True, "料号 %s 创建成功（step: %s）；但%s" % (name, DEFAULT_STEP, msg_dir)
    if msg_dir:
        return True, "料号 %s 创建成功（step: %s）\n%s" % (name, DEFAULT_STEP, msg_dir)
    return True, "料号 %s 创建成功（step: %s）" % (name, DEFAULT_STEP)


def run_input_flow(ctx, job, step=DEFAULT_STEP):
    """导入原稿前的 input 页设置（复现 input.pl）"""
    try:
        try:
            ctx.com("get_user_name", timeout=30)
        except Exception:
            pass

        ok, msg = run_group_csh(ctx, job, step)
        if not ok:
            return False, msg

        ctx.com("input_show_page", timeout=60)
        ctx.com("input_manual_reset", timeout=60)
        ctx.com("input_set_params,path=,job=%s,step=%s,"
                "exclude=*tar;*zip;*tgz;*exe;*gz;*rar;*eml;*pdf" % (job, step), timeout=120)
        return True, "输入页参数设置完成（job=%s step=%s）" % (job, step)
    except Exception as exc:
        return False, "导入原稿失败: %s" % str(exc)[:100]


# ============================================================
# 三、设置页里的「操作」
# ============================================================
def on_action(ctx, key, values):
    """设置页按钮：在插件自己的进程里跑，可以动文件"""
    values = dict(values or {})

    if key == "open_workdir":
        work = str(values.get("work_dir") or ctx.settings.get("work_dir") or "D:/JOB")
        work = os.path.expandvars(work).replace("/", "\\")
        try:
            os.makedirs(work, exist_ok=True)
        except Exception as exc:
            return {"ok": False, "msg": "建目录失败: %s（%s）" % (work, exc)}
        try:
            os.startfile(work)          # 任务栏里弹资源管理器
            return {"ok": True, "msg": "已打开 %s" % work}
        except Exception as exc:
            return {"ok": False, "msg": "打不开 %s：%s" % (work, exc)}
    return {"ok": False, "msg": "未知操作：%s" % key}


# ============================================================
# 四、界面（PyQt5，跑在主线程）
# ============================================================
def _qss():
    try:
        from ui.style import build_qss
        return build_qss("light")
    except Exception:
        return ""


class _Bridge(QObject):
    """后台线程 → 界面线程"""
    done = pyqtSignal(bool, str, str)      # ok, msg, phase


class NewJobDialog(QDialog):
    def __init__(self, ctx):
        super(NewJobDialog, self).__init__(None)
        self.ctx = ctx
        self._job = ""
        self._busy = False
        self.bridge = _Bridge()
        self.bridge.done.connect(self._on_done)

        self.setWindowTitle("新建料号")
        style = _qss()
        if style:
            self.setStyleSheet(style)
        self.setFixedWidth(470)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        self.lbl_status = QLabel(self)
        self.lbl_status.setAlignment(Qt.AlignCenter)
        self.lbl_status.setWordWrap(True)
        root.addWidget(self.lbl_status)

        row = QHBoxLayout()
        row.setSpacing(8)
        tag = QLabel("料号", self)
        tag.setFixedWidth(40)
        tag.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(tag)
        self.ed_job = QLineEdit(self)
        self.ed_job.setPlaceholderText("只能用英文数字下划线，例如 12s4i00113a0")
        f = QFont()
        f.setPointSize(11)
        self.ed_job.setFont(f)
        self.ed_job.returnPressed.connect(self.on_ok)
        row.addWidget(self.ed_job, 1)
        root.addLayout(row)

        self.lbl_tip = QLabel("建号会自动转小写，中文不支持", self)
        self.lbl_tip.setProperty("muted", True)
        self.lbl_tip.setStyleSheet("color: #7a8290; font-size: 9pt;")
        self.lbl_tip.setContentsMargins(48, 0, 0, 0)
        root.addWidget(self.lbl_tip)

        btns = QHBoxLayout()
        btns.addStretch(1)
        self.btn_cancel = QPushButton("取 消", self)
        self.btn_cancel.setMinimumWidth(90)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_ok = QPushButton("确 定", self)
        self.btn_ok.setProperty("btnStyle", "primary")
        self.btn_ok.setMinimumWidth(110)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.on_ok)
        btns.addWidget(self.btn_cancel)
        btns.addWidget(self.btn_ok)
        root.addLayout(btns)

        self._set_status("正在读状态…", "normal")
        self.ed_job.setFocus()
        self.refresh_status()

    # ------------------------------------------------------------ 状态条
    def _set_status(self, text, kind="normal"):
        colors = {"normal": ("#eef2f8", "#333b47"),
                  "ok": ("#e6f6ec", "#1a7f45"),
                  "warn": ("#fff4e0", "#9a6400"),
                  "bad": ("#fdebec", "#b3261e")}
        bg, fg = colors.get(kind, colors["normal"])
        self.lbl_status.setText(text)
        self.lbl_status.setStyleSheet(
            "background: %s; color: %s; border-radius: 6px; padding: 6px 8px;" % (bg, fg))

    def refresh_status(self):
        try:
            st = self.ctx.status()
        except Exception as exc:
            self._set_status("读状态失败：%s" % str(exc)[:60], "bad")
            return
        gw = str(st.get("gw") or "--")
        if gw == "ok":
            self._set_status("网关已连接   JOB=%s   STEP=%s"
                             % (st.get("job") or "-", st.get("step") or "-"), "ok")
        else:
            self._set_status("网关没连上，先在主界面连 Genesis 再建号", "warn")

    # ------------------------------------------------------------ 确定
    def on_ok(self):
        if self._busy:
            return
        name = self.ed_job.text().strip()
        if not name:
            QMessageBox.warning(self, "新建料号", "料号不能为空。")
            self.ed_job.setFocus()
            return
        if re.search(r"[\u4e00-\u9fff]", name):
            QMessageBox.warning(self, "新建料号", "料号不能有中文，重新输一个。")
            self.ed_job.setFocus()
            return
        name = name.lower()
        self.ed_job.setText(name)
        self._job = name
        self._busy = True
        self.btn_ok.setEnabled(False)
        self.btn_cancel.setEnabled(False)
        self._set_status("正在检查 / 创建 %s …" % name, "normal")
        threading.Thread(target=self._work_create, args=(name,), daemon=True).start()

    def _work_create(self, name):
        try:
            ok, msg = create_new_job(self.ctx, name)
        except Exception as exc:
            ok, msg = False, "%s: %s" % (type(exc).__name__, exc)
        self.bridge.done.emit(ok, msg, "create")

    def _work_input(self):
        try:
            ok, msg = run_input_flow(self.ctx, self._job, DEFAULT_STEP)
        except Exception as exc:
            ok, msg = False, str(exc)
        self.bridge.done.emit(ok, msg, "input")

    def _on_done(self, ok, msg, phase):
        self._busy = False
        self.btn_ok.setEnabled(True)
        self.btn_cancel.setEnabled(True)

        if phase == "input":
            self._set_status("导入原稿完成" if ok else "导入原稿失败", "ok" if ok else "bad")
            if ok:
                QMessageBox.information(self, "导入原稿", msg)
            else:
                QMessageBox.warning(self, "导入原稿", msg)
            self.accept()
            return

        if not ok:
            self._set_status("失败", "bad")
            QMessageBox.warning(self, "新建料号", msg)
            self.ed_job.setFocus()
            return

        self._set_status("完成 · 料号 %s" % self._job, "ok")
        ask = QMessageBox.question(self, "新建料号", msg + "\n\n现在导入原稿吗？",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if ask == QMessageBox.Yes:
            self._busy = True
            self.btn_ok.setEnabled(False)
            self.btn_cancel.setEnabled(False)
            self._set_status("正在导入原稿 …", "normal")
            threading.Thread(target=self._work_input, daemon=True).start()
        else:
            self.accept()


def build_ui(ctx):
    """主程序点按钮 → 这里弹窗"""
    dlg = NewJobDialog(ctx)
    dlg.show()
    return dlg