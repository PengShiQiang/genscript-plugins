# 新建料号

脚本库里的「新建料号」插件：输入一个料号，一键把 JOB 建起来。

## 这个插件干什么

复现 CAM_POU 的 `New_job` 流程，全部经脚本库网关发给 Genesis：

```
查 Job 是否存在        info -t job -e <料号> -d EXISTS
（可选）存盘关掉当前 JOB  save_job / close_job
建 JOB                 create_entity → open_job → clipb_open_job → open_job
查 step orig 是否存在   info -t step -e <料号>/orig -d EXISTS
建 step orig           create_entity type=step name=orig
设 group               跑插件目录里的 group.csh（COM set_group 不生效，走 AUX）
保存                   save_job
复查                   job 与 step orig 都在才算成功
建本机文件夹            按设置建 <工作目录>/<料号>/ 及子文件夹
```

成功后问一句「现在导入原稿吗」，选是就接着跑 input 页参数（`input_show_page` /
`input_manual_reset` / `input_set_params`），复现 `input.pl`。

防重复建号：JOB 已存在直接提示换名，不会去覆盖老料号。

## 怎么用

1. 脚本面板 → 分组标题右键 → **从插件商店添加按钮…** → 选「新建料号」，
   面板上多一颗按钮（也可以在插件商店「已安装」里直接点「运行」）；
2. 点按钮弹窗，状态条会显示网关 / 当前 JOB / STEP；
3. 输料号（自动转小写，中文会拦下来）→ 确定。

## 设置

商店 → 已安装 → 新建料号 → **设置**：

| 键 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `create_job_folder` | 勾选 | 开 | 是否在本机建 JOB 文件夹 |
| `work_dir` | 选目录 | `D:/JOB` | JOB 文件夹建在哪，支持 `%VAR%` |
| `folder_name_case` | 下拉 | 小写 | 文件夹名用大写还是小写 |
| `sub_folders` | 多行 | gerber / cam / mi | 一行一个，全建到 JOB 文件夹下 |
| `save_close_current_job` | 勾选 | 开 | 建号前存盘并关掉当前 JOB |

设置页下面还有一个操作按钮 **「打开工作目录」**，点了在资源管理器里打开工作目录（没有就先建）。

## 文件

```
新建料号/
    __init__.py     ← 插件本体：SETTINGS / build_ui / 建号流程 / on_action
    plugin.json     ← 名称、版本、介绍、入口
    icon.png        ← 商店卡片图标
    group.csh       ← 设 group 用（script_run 调它，内部 AUX set_group）
    README.md       ← 这份说明
```

`group.csh` 必须和 `__init__.py` 放在一起，插件按自己的目录去找它。

## 注意

- 插件跑在独立子进程里，建号失败或卡住不会把主程序带下去；
- `group.csh` 依赖 Genesis 的 `$GENESIS_HOME`，跟原来独立 exe 的用法一致；
- 料号只用英文数字下划线，Genesis 不认中文。