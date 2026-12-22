# 中文轮廓字

给 Genesis 加中文。Genesis 自带的 `add_text` 只有 ASCII 笔画字体，汉字得自己造。

做法（跟 pcbren《PCB Genesis增加轮廓字 实现原理》同一路子）：

```
系统字体（宋体 / 黑体 / 微软雅黑 / 楷体…）
   → QPainterPath.addText 取每个字的轮廓（一个汉字 = 若干封闭多边形，含贝塞尔曲线）
   → toSubpathPolygons 把曲线按容差打散成折线
   → 折算成 mm、翻 y、缩放、旋转、镜像
   → 逐段 add_line 交给 Genesis（走 script_run 批量执行）
```

不依赖汉字库、不依赖 .NET / PIL，系统里装了的字体都能用；轮廓字默认空心，
要实体字可以在 Genesis 里选中用 surface 填充。

## 界面参数

| 参数 | 说明 |
|---|---|
| 文字 | 可以多行，一行一行拼 |
| 字体 | 系统字体，中文常用 微软雅黑 / 黑体 SimHei / 宋体 SimSun / 楷体 KaiTi |
| 字高 | mm，按字形实际高度缩放（不是 em） |
| 字距 | 字高的百分比，0 = 贴着排 |
| 行距 | 字高的倍数 |
| 符号 | Genesis 符号名，例如 `r500`（0.5mm 圆）；留空则不写 `symbol`，用零宽线 |
| 层 | 填了就 `affected_layer,name=…,mode=Single,affected=Yes`；留空用当前受影响层 |
| 左下角 X/Y | 文字包围盒左下角放在哪 |
| 旋转 / 左右镜像 | 绕左下角转、绕包围盒中线翻 |

## 生成的两条路

1. **画进 Genesis**：写一份临时 csh → `script_run` 批量执行。
   脚本头两条是 `COM units,type=mm` 和 `COM affected_layer,…`，首条 `add_line` 的
   `$COMANS` 会写进日志文件，插件读回来判断符号/层是否正确（报错会直接弹出来）。
2. **导出 csh…**：存成 `.csh`，拷到别的机器用 `script_run` 或 Genesis 脚本菜单跑。

一条线一条 `COM add_line,xs=…,ys=…,xe=…,ye=…,symbol=…,polarity=positive`，
4 个汉字大约 500 条线，Genesis 里几秒钟画完。

## 注意

- **符号必须已存在**：`r500` 这类名字对不上 Genesis 符号库会报 ERROR（插件会把报错读回来）；
  小字（2–3mm）建议用细一点的符号，0.5mm 线会把笔画糊在一起；
- 空心字是折线，不是 surface；要实体字在 Genesis 里填充/合并；
- 文字越大、字体越花（楷体/书法体），折线越多，40000 条以上会先问一句再画；
- 预览里的红线是折线路径，跟 Genesis 里画出来的一致（只是 Genesis 里带符号线宽）。