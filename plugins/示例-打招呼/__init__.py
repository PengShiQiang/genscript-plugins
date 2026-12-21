# -*- coding: utf-8 -*-
"""示例插件：读当前 JOB/STEP 打招呼（插件库模板自带）

参数声明就写在下面这个 SETTINGS 里 —— 主程序是静态读这段字面量（不执行插件代码）
来画设置页的，所以改完这个字典、回商店点一下「重新读取」，设置页立刻变，不用重启。

除了字段，SETTINGS 里还能声明「操作」（actions）：设置页上会多一排按钮，
点下去在插件自己的子进程里跑 on_action(ctx, key, values)，移动 / 改名 / 生成文件都行。

插件里用 ctx.settings 读值。打包成 exe 的插件读不到源码，退而在 plugin.json 里写
同样结构的 "settings"。
"""
import json
import os
import shutil
import time

SETTINGS = {
    "title": "打招呼设置",
    "fields": [
        {"key": "greet", "label": "问候语", "type": "text", "default": "你好",
         "placeholder": "随便写一句", "help": "打在日志里的开场白"},
        {"key": "times", "label": "重复次数", "type": "int", "default": 1,
         "min": 1, "max": 10, "help": "同一句打几遍"},
        {"key": "with_step", "label": "带上 STEP", "type": "bool", "default": True},
        {"key": "tone", "label": "语气", "type": "choice", "default": "普通",
         "choices": ["普通", "热情"]},
    ],
    "actions": [
        {"key": "export", "label": "把当前参数导出成文件",
         "help": "写到本插件目录的「导出」文件夹里", "confirm": False},
        {"key": "archive", "label": "把导出的文件归档到「导出/历史」",
         "help": "会移动文件（移动完「导出」里就不剩了）", "confirm": True},
        {"key": "clean", "label": "清空「导出/历史」",
         "help": "删掉归档目录里的所有文件，删了就找不回来", "confirm": True,
         "danger": True},
    ],
}


def _export_dir(ctx):
    path = os.path.join(ctx.dir, "导出")
    os.makedirs(path, exist_ok=True)
    return path


def on_action(ctx, key, values):
    """设置页上的操作：可以随便动文件，跑在独立子进程里，崩了也不影响主程序"""
    out = _export_dir(ctx)

    if key == "export":
        name = "参数-%s.json" % time.strftime("%Y%m%d-%H%M%S")
        target = os.path.join(out, name)
        with open(target, "w", encoding="utf-8") as fh:
            json.dump({"job": ctx.job, "step": ctx.step, "settings": values},
                      fh, ensure_ascii=False, indent=2)
        ctx.log("[示例-打招呼] 已写入 %s" % target)
        return "已导出 %s" % name

    if key == "archive":
        done = os.path.join(out, "历史")
        os.makedirs(done, exist_ok=True)
        moved = 0
        for name in sorted(os.listdir(out)):
            src = os.path.join(out, name)
            if os.path.isfile(src) and name.lower().endswith(".json"):
                shutil.move(src, os.path.join(done, name))
                moved += 1
                ctx.log("[示例-打招呼] 移动 %s → 历史\\" % name)
        return "归档 %d 个文件" % moved

    if key == "clean":
        done = os.path.join(out, "历史")
        if not os.path.isdir(done):
            return {"ok": True, "msg": "历史目录还不存在，没什么可清的"}
        killed = 0
        for name in os.listdir(done):
            path = os.path.join(done, name)
            if os.path.isfile(path):
                os.remove(path)
                killed += 1
        return {"ok": True, "msg": "删掉 %d 个文件" % killed}

    return {"ok": False, "msg": "不认识的操作：%s" % key}


def run(ctx):
    cfg = ctx.settings
    st = ctx.status()

    greet = str(cfg.get("greet") or "你好")
    if str(cfg.get("tone") or "普通") == "热情":
        greet += "！"
    try:
        times = max(1, int(cfg.get("times") or 1))
    except Exception:
        times = 1
    step_txt = ("  STEP=%s" % st.get("step")) if cfg.get("with_step") else ""

    for _ in range(times):
        ctx.log("[示例-打招呼] %s  JOB=%s%s  网关=%s"
                % (greet, st.get("job") or "--", step_txt, st.get("gw") or "--"))

    ctx.log("[示例-打招呼] 当前参数：%s" % cfg)
    ctx.log("[示例-打招呼] 装好就能跑，说明 商店下载 → plugins → 子进程执行 → 设置生效 "
            "这条链路是通的")