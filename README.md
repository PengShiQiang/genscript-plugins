# 插件库（推到 GitHub 就是一个插件商店来源）

把本目录当成仓库根推上去，脚本库里这样接：

> ☰ → 插件商店 → 打开插件商店… → 未安装页 → 管理来源… → 地址填 `你的账号/仓库名`

**来源只要填一条地址**：分支固定 `main`、插件固定放在仓库根下的 `plugins/` 目录，这两条写死，界面上不用填。

装好的插件在「已安装」页管理：运行 / 重新安装 / 设置 / 详情 / 卸载。
按钮不在这里加 —— 脚本面板上右键分组标题，才有「从插件商店添加按钮…」。

## 本仓库只放发布件

这里每个插件都是可直接分发的形态（「添加中字」= Cython 编译出来的 `.pyd`），**不含 `.py` 源码**。
插件源码在另一个仓库 **PengShiQiang/genscript-plugins-src**，改完源码在那里提交，再用
`_tools\cy_plugin.py` 编出 `.pyd` 放到本仓库 `plugins/` 下发布。

## 一个文件夹一个插件

每个插件一个文件夹。日常是**一种形态**（源码、加密件、编译件、exe 四选一），**四种也可以同时放在一个文件夹里**，
谁当入口由 `plugin.json` 的 `entry` 决定；没写 `entry` 就按下面顺序取第一个存在的：

```
1. plugin.json 的 entry（写什么跑什么）
2. __init__.gsp      加密优先于明文：共存时默认跑发布形态
3. __init__.py       目录源码
4. __init__.pyd      编译件
5. 目录里唯一的 .exe
```

```
plugins/
    新建料号/                  ← 一个插件一个文件夹
        plugin.json            ← 名称 / 版本 / 介绍 / entry
        __init__.py            ← 入口（源码形态）：SETTINGS / build_ui(ctx) / on_action
        icon.png               ← 卡片图标（256×256 就够）
        group.csh              ← 插件自己带的资源，按 ctx.dir 找
        README.md              ← 详情页里显示这份说明
    你的插件/
        …
```

加密形态把 `__init__.py` 换成 `__init__.gsp`（调试台「插件加密…」生成），
编译形态交给 Cython 编成机器码 `.pyd`（`entry` 写那个 pyd 文件名，目录里不留 `.py`），
打包形态放 `main.exe` 并在 `entry` 里写它。

### 加密件与编译件怎么选

| 形态 | 生成 | 别人拿到手 | 代价 |
| --- | --- | --- | --- |
| 加密 `.gsp` | 调试台「插件加密…」，或 `_tools\pack_plugin_copy.py` | 字节码加密，`load_code()` 就是现成解密器，反编译能还原出近似源码 | 只绑 Python 3.8 字节码 |
| 编译 `.pyd` | `python _tools\cy_plugin.py <源码目录> <输出目录> --name=显示名` | 机器码，反编译只到汇编，看不到函数与常量结构 | 绑 CPython 3.8 Windows x64，编一次只能这一套环境跑 |

## plugin.json 字段

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `name` | 否 | 卡片标题，缺省用文件夹名 |
| `version` | 否 | 版本号，装了以后商店靠它判断「更新」 |
| `author` | 否 | 作者 |
| `description` | 否 | 卡片上那段介绍（90 字以内最好看） |
| `tags` | 否 | 标签数组，卡片底部显示前 4 个 |
| `entry` | 否 | 入口文件，相对插件文件夹；`main.exe` / `__init__.gsp` / `bin\tool.exe` 都行 |
| `run` | 否 | 运行方式：`ui`（建窗口）/ `console`（后台跑，进日志）/ `silent`（静默，不刷日志）。源码插件也可以写模块顶层 `RUN = "ui"`，两边都写以 `plugin.json` 为准 |
| `icon` | 否 | 不写就自动找 `icon.png` / `icon.jpg` / `icon.ico` / `logo.png` |
| `requires` | 否 | 依赖包数组，安装后会问要不要顺手装到插件自己的 libs |
| `homepage` | 否 | 主页链接（详情里显示） |
| `id` | 否 | 稳定标识，缺省用文件夹名 |
| `settings` | 否 | 参数声明（exe 形态用；源码写 `SETTINGS` 就行） |

## run（运行方式，写插件时就定好）

| 值 | 效果 | 适合 |
| --- | --- | --- |
| `ui` | 调用 `build_ui(ctx)` 建界面，窗口关掉进程才退 | 有对话框 / 面板的插件 |
| `console` | 不建窗口（有 `build_ui` 也跳过），输出进运行日志 | 抓数据、发指令、批量处理 |
| `silent` | 不建窗口、不刷日志（错误照样显示） | 后台批处理 |

```json
{ "name": "导出锣带", "entry": "__init__.py", "run": "ui" }
```

```python
# 源码插件也可以写在模块顶层
RUN = "ui"
```

- 优先级：`plugin.json` 的 `run` → 源码 `RUN` → 都不写按老规矩自动判定（有 `build_ui` 就建窗口）；
- 加密 `.gsp`、编译 `.pyd` 读不到源码，只能写 `plugin.json`；**exe 插件可以写 `plugin.py` 描述文件**（见下节）；
- 宽松识别：`window`/`gui` = `ui`，`log`/`cli`/`background` = `console`，`quiet`/`batch` = `silent`，中文「窗口/后台/静默」也认；
- 商店卡片和详情页会显示「运行:窗口」这类标记，启动日志里也会打一行。

骨架（`plugin.json` + `__init__.py` + `README.md`）在脚本库安装目录的 `docs\插件模板\`，复制改名就能开工。

## plugin.py（exe 插件的描述文件）

exe 插件没有源码可读，就在插件文件夹里放一个 `plugin.py`：写描述、参数、运行方式、配置文件。
主程序只**静态读**它（ast 解析顶层字面量），不 import、不执行。

```python
# plugins\我的插件\plugin.py
NAME = "我的插件"
VERSION = "1.0.0"
DESCRIPTION = "一句话说明"
RUN = "ui"                    # ui / console / silent
CONFIG_FILE = "config.json"   # 保存参数时顺带写这个文件，exe 自己读
CONFIG = {"outdir": ""}       # 配置文件打底默认值
SETTINGS = {
    "title": "我的插件设置",
    "fields": [
        {"key": "outdir", "label": "输出目录", "type": "dir", "default": ""},
        {"key": "merge", "label": "合并多 SET", "type": "bool", "default": True},
    ],
}
```

- `SETTINGS` 的优先级：`plugin.py` → `plugin.json` 的 `settings`（描述文件优先，改完点「重新读取」就生效）；
- `RUN` 的优先级：`plugin.json` 的 `run` → `plugin.py` 的 `RUN` → 自动；
- `NAME` / `VERSION` / `DESCRIPTION` 这些只在 `plugin.json` 没写时补上；
- 声明了 `CONFIG_FILE`，保存参数时会写成 `plugins\<你的文件夹>\config.json`（默认值 + 已存值），装插件时先落一份默认，exe 里 `json.load` 直接读；
- 骨架在 `docs\插件模板-exe\`（`plugin.py` 带 `read_config()` / `save_config()`，可以直接复制进 exe 工程）。

## settings（插件参数）

声明写在**插件源码顶层**的 `SETTINGS` 里（字面量），主程序静态读它来画控件，
改完源码在设置页点「重新读取」就热加载，不用重启：

```python
SETTINGS = {
    "title": "导出设置",
    "fields": [
        {"key": "outdir", "label": "输出目录", "type": "dir", "default": "D:/out"},
        {"key": "tol", "label": "公差", "type": "float", "default": 0.05,
         "min": 0.001, "max": 1.0, "suffix": " mm"},
        {"key": "merge", "label": "合并多 SET", "type": "bool", "default": True},
        {"key": "fmt", "label": "格式", "type": "choice", "default": "DXF",
         "choices": ["DXF", "DWG"]},
    ],
}
```

支持的类型：`text` / `password` / `multiline` / `int` / `float` / `bool` / `choice` / `dir` / `file`。

四种形态把声明放哪儿：

| 形态 | 放哪儿 | 说明 |
| --- | --- | --- |
| 源码 `__init__.py` | 顶层 `SETTINGS = {...}` | 热加载，改完点「重新读取」立刻生效 |
| 加密 `__init__.gsp` | 加密时自动写进文件头的明文段 | 调试台「插件加密…」会自动带上 `SETTINGS` |
| 编译 `xxx.pyd` | `plugin.json` 的 `"settings"` | 机器码读不出声明，只能写清单 |
| 打包 `main.exe` | 同目录 `plugin.py` 的 `SETTINGS`，或 `plugin.json` 的 `"settings"` | 描述文件优先；主程序只静态读，不执行 |

优先级：**源码 `SETTINGS` / 描述文件 `plugin.py` 的 `SETTINGS` > `plugin.json` 的 `settings`**。

- **源码 / 加密插件**：`ctx.settings.get("tol")`、`ctx.setting("merge", True)`；
- **打包插件**：读环境变量 `GENESIS_PLUGIN_SETTINGS`（JSON 串），或 `plugin.py` 里声明 `CONFIG_FILE` 后直接读那个配置文件；`GENESIS_JOB` / `GENESIS_STEP` 也在环境变量里。

值存在主程序的 `plugins\.settings.json`，重装插件不会清掉。

## actions（设置页里的操作：搬文件、改文件）

有些设置不是一个值能表达的，比如「把导出文件归档」「删掉旧记录」。这类事在同一个 `SETTINGS` 里用
`actions` 声明，设置页会多出一排按钮，点下去在**插件自己的子进程**里执行，权限跟插件正常跑一样：

```python
SETTINGS = {
    "title": "导出设置",
    "fields": [{"key": "outdir", "label": "导出到", "type": "dir"}],
    "actions": [
        {"key": "archive", "label": "归档到 历史/"},
        {"key": "clean", "label": "清空历史", "danger": True, "confirm": True},
    ],
}


def on_action(ctx, key, values):        # values = 设置页上当前填的值（不必先保存）
    import os, shutil
    base = values.get("outdir") or ctx.dir
    if key == "archive":
        dst = os.path.join(base, "历史")
        os.makedirs(dst, exist_ok=True)
        n = 0
        for name in os.listdir(base):
            p = os.path.join(base, name)
            if os.path.isfile(p) and name.endswith(".json"):
                shutil.move(p, os.path.join(dst, name))
                n += 1
        return "归档了 %d 个" % n            # 也可以返回 {"ok": True, "msg": "..."}
    if key == "clean":
        ...
```

| 字段 | 说明 |
| --- | --- |
| `key` | 操作标识，`on_action` 靠它分支（或用 `ACTIONS = {key: fn}` 字典） |
| `label` | 按钮文字 |
| `help` | 按钮下的小字 |
| `confirm` | 默认 `True`（点了先确认），纯写文件的可设 `False` |
| `danger` | `True` 按钮变红，给删东西用 |

- 读、写、改名、移动、建目录、删文件都能干，`cwd` 就是插件目录；
- **四种形态都支持**：源码、加密 `.gsp` 与编译 `.pyd` 走 `--action`（同一个子进程，加密的先内存解密）；
  exe 形态由 `main.exe` 自己判断 `--action`，声明写在 `plugin.json` 的 `settings.actions`；
- 输出逐行进设置页那个只读框，抛异常显示 `[ERROR] 操作执行失败: ...`，插件崩了不影响主程序。

## 加按钮 / 卸载

按钮属于脚本面板：**脚本面板 → 分组标题右键 → 从插件商店添加按钮…**，选一个已装插件就变成面板上的按钮
（`script` 存 `plugins\插件文件夹`）。按钮的 `type` 是 `plugin`，点下去和商店里的「运行」一样：独立子进程跑。

- 弹窗里可以改按钮名，默认用插件名；
- 同一个插件只加一次：再加会提示已经在哪个分组；
- 卸载时会先看有没有按钮在用这个插件：有就让你选 **一起删按钮** 或 **保留按钮**；
- 选「保留按钮」的话，插件本体没了但按钮还在，以后重装同名插件按钮直接能用；
- 卡片上的「重新安装」= 从当前来源拉一份覆盖，改坏源码时用它复位。

## 本地也能当源

不想用 GitHub 就把这个目录放到共享盘，来源里填 `\\服务器\共享\插件库`，
选本地目录时会直接扫那一层的插件文件夹。