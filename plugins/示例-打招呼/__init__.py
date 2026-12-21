# -*- coding: utf-8 -*-
"""示例插件：读当前 JOB/STEP 打招呼（插件库模板自带）

参数声明就写在下面这个 SETTINGS 里 —— 主程序是静态读这段字面量（不执行插件代码）
来画设置页的，所以改完这个字典、回商店点一下「重新读取」，设置页立刻变，不用重启。

插件里用 ctx.settings 读值。打包成 exe 的插件读不到源码，退而在 plugin.json 里写
同样结构的 "settings"。
"""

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
}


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