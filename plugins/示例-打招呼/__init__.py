# -*- coding: utf-8 -*-
"""示例插件：读当前 JOB/STEP 打招呼（插件库模板自带）"""


def run(ctx):
    st = ctx.status()
    ctx.log("[示例-打招呼] JOB=%s STEP=%s 网关=%s"
            % (st.get("job") or "--", st.get("step") or "--", st.get("gw") or "--"))
    ctx.log("[示例-打招呼] 装好就能跑，说明商店下载 → plugins → 子进程执行这条链路是通的")
