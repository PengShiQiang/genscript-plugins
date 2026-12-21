# 示例-加密插件

演示**加密形态**：文件夹里的入口是 `__init__.gsp`，磁盘上没有明文 `.py`。

```
示例-加密插件/
    plugin.json          ← entry 写 __init__.gsp
    __init__.gsp         ← 加密件：头部一段明文参数声明 + 压缩字节码 + 对称加密 + HMAC
    icon.png             ← 卡片图标
    README.md            ← 这份说明
```

## 怎么生成自己的 .gsp

1. 正常写一个目录插件，入口文件叫 `__init__.py`，参数声明写成顶层的 `SETTINGS = {...}`；
2. 打开 **☰ → 调试命令台 → 插件加密…**，选那个 `.py`（勾「绑定本机」就只有这台机器能跑）；
3. 生成同目录的 `__init__.gsp`，确认能跑之后把 `__init__.py` 删掉（或挪走存档）；
4. `plugin.json` 里写 `"entry": "__init__.gsp"`。

命令行等价：

```
GenScript脚本工坊.exe --cli pack-plugin --path 我的插件\__init__.py
GenScript脚本工坊.exe --cli pack-dir    --path 我的插件
```

## 要点

- **一个文件夹只放一种形态**：这个文件夹只有 `.gsp`，别同时留 `__init__.py`（真要共存就写 `entry` 指定）；
- 加密件和解释器版本绑定（当前 3.8），升级主程序解释器要重新加密；
- 改一个字节就拒绝加载，拷到未绑定的机器也拒绝加载（开了 bind 时）；
- **参数照样能用**：源码里的 `SETTINGS` 会在加密时被写成明文段放进 `.gsp` 头部，商店的「设置」照样能画控件，
  但看不到实现代码；插件里读 `ctx.settings`，值存在主程序 `plugins\.settings.json`。