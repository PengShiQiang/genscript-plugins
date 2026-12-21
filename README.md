# 插件库模板（推到 GitHub 就是一个插件商店来源）

把本目录当成一个仓库根，推到 GitHub 后，在脚本库里：

> ☰ → 插件商店 → 打开插件商店… → 未安装页 → 管理来源… → 仓库填 `你的账号/仓库名`，子目录填 `plugins`

装好的插件在「已安装」页管理：运行 / 重新安装 / 设置（改参数）/ 详情 / 卸载。
按钮不在这里加——脚本面板上右键分组标题，才有「从插件商店添加按钮…」。
主界面 ☰ → 插件商店 的子菜单不再逐个列插件，都在商店里操作。

## 铁律：一个文件夹一个插件

每个插件一个文件夹。日常是**一种形态**（源码、加密件、exe 三选一），但**三种也可以同时放在一个文件夹里**，
谁当入口由 `plugin.json` 的 `entry` 决定；没写 `entry` 就按下面顺序取第一个存在的：

```
1. plugin.json 的 entry（写什么跑什么）
2. __init__.gsp      加密优先于明文：共存时默认跑发布形态
3. __init__.py       目录源码
4. 目录里唯一的 .exe
```

所以「源码 + 加密件」共存时默认跑加密件；想在本地直接跑源码，就在 plugin.json 里写
`"entry": "__init__.py"`。三种都在、想跑 exe，就写 `"entry": "main.exe"`。卡片上会显示当前实际用的是哪种。

```
plugins/
    示例-打招呼/               ① 源码形态
        plugin.json            entry 不写 = 用 __init__.py
        __init__.py            入口：def run(ctx)
        icon.png               卡片图标（128×128，40×40 也够）
        README.md              详情页里显示的说明
    示例-加密插件/             ② 加密形态
        plugin.json            "entry": "__init__.gsp"
        __init__.gsp           调试台「插件加密…」生成，磁盘上没有明文
        icon.png
        README.md
    示例-打包插件/             ③ 打包形态
        plugin.json            "entry": "main.exe"
        main.exe               PyInstaller 打出来的（已经打好，6 MB 左右）
        src/main.py            打包前的源码，只留档
        icon.png
        README.md
    另一个插件/
        …
```

## plugin.json 字段

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `name` | 否 | 卡片标题，缺省用文件夹名 |
| `version` | 否 | 版本号，装了以后商店靠它判断「更新」 |
| `author` | 否 | 作者 |
| `description` | 否 | 卡片上那段介绍（90 字以内最好看） |
| `tags` | 否 | 标签数组，卡片底部显示前 4 个 |
| `entry` | 否 | 入口文件，相对插件文件夹；`main.exe` / `__init__.gsp` / `bin\tool.exe` 都行 |
| `icon` | 否 | 不写就自动找 `icon.png` / `icon.jpg` / `icon.ico` / `logo.png` |
| `requires` | 否 | 依赖包数组，安装后会问要不要顺手装到插件自己的 libs |
| `homepage` | 否 | 主页链接（详情里显示） |
| `id` | 否 | 稳定标识，缺省用文件夹名 |
| `settings` | 否 | 参数声明，商店「设置」里按它自动生成控件 |

## settings（插件参数）

声明写在**插件源码顶层**的 `SETTINGS` 里（字面量），主程序静态读它来画控件，改完源码在设置页点
「重新读取」就热加载，不用重启：

```python
SETTINGS = {
    "title": "打招呼设置",
    "fields": [
        {"key": "greet", "label": "问候语", "type": "text", "default": "你好"},
        {"key": "times", "label": "重复次数", "type": "int", "default": 1, "min": 1, "max": 10},
        {"key": "with_step", "label": "带上 STEP", "type": "bool", "default": True},
        {"key": "tone", "label": "语气", "type": "choice", "default": "普通",
         "choices": ["普通", "热情"]},
    ],
}
```

支持的类型：`text` / `password` / `multiline` / `int` / `float` / `bool` / `choice` / `dir` / `file`。

三种形态把声明放哪儿：

| 形态 | 放哪儿 | 说明 |
| --- | --- | --- |
| 源码 `__init__.py` | 顶层 `SETTINGS = {...}` | 热加载，改完点「重新读取」立刻生效 |
| 加密 `__init__.gsp` | 加密时自动写进文件头的明文段 | 调试台「插件加密…」会自动带上 `SETTINGS` |
| 打包 `main.exe` | `plugin.json` 的 `"settings"` | exe 里没有源码可读 |

优先级：**源码 `SETTINGS` > `plugin.json` 的 `settings`**。

- **源码 / 加密插件**：`ctx.settings.get("greet")`、`ctx.setting("times", 1)`；
- **打包插件**：读环境变量 `GENESIS_PLUGIN_SETTINGS`（JSON 串），`GENESIS_JOB` / `GENESIS_STEP` 也在里面。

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
        {"key": "clean", "label": "清空历史", "danger": True,
         "confirm": True, "help": "只删 历史/ 里的文件"},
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
- **三种形态都支持**：源码与加密 `.gsp` 走 `--action`（同一个子进程，加密的先内存解密）；
  exe 形态由 `main.exe` 自己判断 `--action`，声明写在 `plugin.json` 的 `settings.actions`；
- 输出逐行进设置页那个只读框，抛异常显示 `[ERROR] 操作执行失败: ...`，插件崩了不影响主程序。

## 加按钮 / 卸载

按钮属于脚本面板：**脚本面板 → 分组标题右键 → 从插件商店添加按钮…**，选一个已装插件就变成面板上的按钮
（`script` 存 `plugins\插件文件夹`）。按钮的 `type` 是 `plugin`，点下去和商店里的「运行」一样：独立子进程跑，
主程序不受影响。

- 弹窗里可以改按钮名，默认用插件名。
- 同一个插件只加一次：再加会提示已经在哪个分组；要改名换分组就在面板上右键那个按钮 →「编辑按钮」。
- 卸载时会先看有没有按钮在用这个插件：有就告诉你几个、在哪个分组，让你选 **一起删按钮** 或 **保留按钮**。
- 选「保留按钮」的话，插件本体没了但按钮还在，以后重装同名插件按钮直接能用，不用重新加。
- 卡片上的「重新安装」= 从当前来源拉一份覆盖，改坏源码时用它复位。

## 本地也能当源

不想用 GitHub 就把这个目录放到共享盘，来源里填 `\\服务器\共享\插件库`，
子目录填 `plugins`，局域网里所有人都能从商店装。