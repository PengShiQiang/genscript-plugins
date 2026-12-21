# 示例-打包插件

演示**打包形态**：文件夹里的入口不是 `.py`，而是一个编译好的 `main.exe`。

```
示例-打包插件/
    plugin.json          ← entry 指到 main.exe
    main.exe             ← 真正跑的入口（已经打好的）
    src\main.py          ← 打包前的源码，只是留档，运行时不看它
    icon.png             ← 卡片图标
    README.md            ← 这份说明
```

主程序启动它的时候会注入这些环境变量，exe 里直接读就行：

| 变量 | 内容 |
|---|---|
| `GENESIS_JOB` / `GENESIS_STEP` | 当前 JOB / STEP |
| `GENESIS_LIB_API` / `GENESIS_LIB_TOKEN` | 本地通信服务的地址与令牌（要发 Genesis 指令、写日志就调它） |
| `GENESIS_PLUGIN_FOLDER` | 插件文件夹名 |
| `GENESIS_PLUGIN_SETTINGS` | 插件参数，JSON 串（就是「设置」里改的那些） |

exe 的 stdout 会实时进主界面日志，和源码插件一样。

## 打包方式（src\main.py）

```
python -m PyInstaller --noconfirm --onefile --name main ^
    --distpath . --workpath build --specpath build src\main.py
```

打完整目录就是插件：`plugin.json`（`entry` 写 `main.exe`）+ `main.exe` + `icon.png` + `README.md`。

## 要点

- **一个文件夹只放一种形态**：这个文件夹只有 exe，别同时留 `__init__.py`（真共存就在 `entry` 里写清跑哪个）；
- `entry` 里写相对路径（`main.exe`、`bin\tool.exe` 都行），不写就按 `__init__.py` → `__init__.gsp` → 目录里唯一的 `.exe` 猜；
- exe 挂了只影响它自己那个进程，主程序不受影响；
- **参数声明只能写在 `plugin.json` 的 `settings` 里**（exe 里没有源码可供主程序静态读取），
  和源码插件一样在商店「设置」里改，exe 从 `GENESIS_PLUGIN_SETTINGS` 读；
- 想读参数就解析 `GENESIS_PLUGIN_SETTINGS`，别自己写配置文件。