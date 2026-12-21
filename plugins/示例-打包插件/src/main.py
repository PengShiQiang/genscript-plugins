# -*- coding: utf-8 -*-
"""打包插件的源码：用 PyInstaller 打成 main.exe 后，整个文件夹就是一个「打包插件」

运行时主程序会注入这些环境变量：

    GENESIS_JOB / GENESIS_STEP            当前 JOB / STEP
    GENESIS_LIB_API / GENESIS_LIB_TOKEN   本地通信服务（要发指令、写日志就调它）
    GENESIS_PLUGIN_FOLDER                 插件文件夹名
    GENESIS_PLUGIN_SETTINGS               插件参数（JSON 串）

打成 exe 的命令见同目录 build.md。
"""
import json
import os


def main():
    job = os.environ.get("GENESIS_JOB") or "--"
    step = os.environ.get("GENESIS_STEP") or "--"
    folder = os.environ.get("GENESIS_PLUGIN_FOLDER") or ""
    try:
        cfg = json.loads(os.environ.get("GENESIS_PLUGIN_SETTINGS") or "{}")
    except Exception:
        cfg = {}

    greet = str(cfg.get("greet") or "你好")
    print("[打包示例] %s  JOB=%s  STEP=%s  插件=%s" % (greet, job, step, folder), flush=True)
    if cfg.get("echo_settings", True):
        print("[打包示例] 参数：%s" % json.dumps(cfg, ensure_ascii=False), flush=True)
    print("[打包示例] 我是 exe，不是 .py —— 主程序只负责启动我、把 JOB/STEP/令牌塞进来",
          flush=True)


if __name__ == "__main__":
    main()