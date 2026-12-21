# -*- coding: utf-8 -*-
"""打包插件的源码：用 PyInstaller 打成 main.exe 后，整个文件夹就是一个「打包插件」

运行时主程序会注入这些环境变量：

    GENESIS_JOB / GENESIS_STEP            当前 JOB / STEP
    GENESIS_LIB_API / GENESIS_LIB_TOKEN   本地通信服务（要发指令、写日志就调它）
    GENESIS_PLUGIN_FOLDER                 插件文件夹名
    GENESIS_PLUGIN_SETTINGS               插件参数（JSON 串）

设置页上的「操作」也走这个 exe：主程序会用 `main.exe --action <key>` 启动它，
当前参数照样从 GENESIS_PLUGIN_SETTINGS 读，工作目录就是插件文件夹。

打成 exe 的命令见同目录 build.md。
"""
import json
import os
import sys
import time


def _settings():
    try:
        return json.loads(os.environ.get("GENESIS_PLUGIN_SETTINGS") or "{}")
    except Exception:
        return {}


def _action(key):
    """设置页上的操作：写 / 删文件都能做，主程序只看退出码和输出"""
    cfg = _settings()
    here = os.environ.get("GENESIS_PLUGIN_FOLDER") or ""
    base = os.path.dirname(os.path.abspath(sys.argv[0]))
    if key == "write_note":
        name = "备注-%s.txt" % time.strftime("%Y%m%d-%H%M%S")
        path = os.path.join(base, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("JOB=%s\nSTEP=%s\n参数=%s\n"
                     % (os.environ.get("GENESIS_JOB") or "--",
                        os.environ.get("GENESIS_STEP") or "--",
                        json.dumps(cfg, ensure_ascii=False)))
        print("[打包示例] 已写入 %s" % path, flush=True)
        print("[操作] 完成：write_note：%s" % name, flush=True)
        return 0
    if key == "clean_notes":
        killed = 0
        for name in os.listdir(base):
            if name.startswith("备注-") and name.endswith(".txt"):
                os.remove(os.path.join(base, name))
                killed += 1
        print("[操作] 完成：clean_notes：删掉 %d 个备注" % killed, flush=True)
        return 0
    print("[操作] 失败：这个 exe 不认操作 %s" % key, flush=True)
    return 2


def main():
    argv = sys.argv[1:]
    if "--action" in argv:
        idx = argv.index("--action")
        key = argv[idx + 1] if idx + 1 < len(argv) else ""
        return _action(key)

    job = os.environ.get("GENESIS_JOB") or "--"
    step = os.environ.get("GENESIS_STEP") or "--"
    folder = os.environ.get("GENESIS_PLUGIN_FOLDER") or ""
    cfg = _settings()

    greet = str(cfg.get("greet") or "你好")
    print("[打包示例] %s  JOB=%s  STEP=%s  插件=%s" % (greet, job, step, folder), flush=True)
    if cfg.get("echo_settings", True):
        print("[打包示例] 参数：%s" % json.dumps(cfg, ensure_ascii=False), flush=True)
    print("[打包示例] 我是 exe，不是 .py —— 主程序只负责启动我、把 JOB/STEP/令牌塞进来",
          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)