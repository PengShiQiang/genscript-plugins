# 插件库（推到 GitHub 就是一个插件商店来源）

把本目录当成仓库根推上去，脚本库里这样接：

> ☰ → 插件商店 → 打开插件商店… → 未安装页 → 管理来源… → 地址填 `你的账号/仓库名`

**来源只要填一条地址**：分支固定 `main`、插件固定放在仓库根下的 `plugins/` 目录，这两条写死，界面上不用填。

装好的插件在「已安装」页管理：运行 / 重新安装 / 设置 / 详情 / 卸载。
按钮不在这里加 —— 脚本面板上右键分组标题，才有「从插件商店添加按钮…」。

## 一个文件夹一个插件

每个插件一个文件夹。日常是**一种形态**（源码、加密件、exe 三选一），**三种也可以同时放在一个文件夹里**，
谁当入口由 `plugin.json` 的 `entry` 决定；没写 `entry` 就按下面顺序取第一个存在的：

```
1. plugin.json 的 entry（写什么跑什么）
2. __init__.gsp      加密优先于明文：共存时默认跑发布形态
3. __init__.py       目录源码
4. 目录里唯一的 .exe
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
打包形态放 `main.exe` 并在 `entry` 里写它。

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
| `settings` | 否 | 参数声明（exe 形态用；源码写 `SETTINGS` 就行） |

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

三种形态把声明放哪儿：

| 形态 | 放哪儿 | 说明 |
| --- | --- | --- |
| 源码 `__init__.py` | 顶层 `SETTINGS = {...}` | 热加载，改完点「重新读取」立刻生效 |
| 加密 `__init__.gsp` | 加密时自动写进文件头的明文段 | 调试台「插件加密…」会自动带上 `SETTINGS` |
| 打包 `main.exe` | `plugin.json` 的 `"settings"` | exe 里没有源码可读 |

优先级：**源码 `SETTINGS` > `plugin.json` 的 `settings`**。

- **源码 / 加密插件**：`ctx.settings.get("tol")`、`ctx.setting("merge", True)`；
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
- **三种形态都支持**：源码与加密 `.gsp` 走 `--action`（同一个子进程，加密的先内存解密）；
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