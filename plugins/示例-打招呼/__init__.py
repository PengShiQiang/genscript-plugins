# -*- coding: utf-8 -*-
"""示例插件：读当前 JOB/STEP 打招呼（插件库模板自带）

参数在「插件商店 → 已安装 → 设置」里改，插件里用 ctx.settings 读，
默认值写在 plugin.json 的 settings 里。
"""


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