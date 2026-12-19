# Wordle求解器

一个离线运行的 Windows 小工具：读取 Wordle 截图中的字母和反馈颜色，按完整规则筛选候选词，再按英文常用程度排序。支持 **5–10 个字母**。

## 下载与使用

前往本仓库的 **Releases** 下载 `Wordle求解器.exe`。双击即可运行，无需安装 Python。

1. 单词长度选择“自动识别”，或指定游戏中的 5–10 个字母。
2. 点击“导入截图”，或复制截图后点击“读取剪贴板”。在主界面按 `Ctrl+V` 也可以读取图片。
3. 核对识别出的字母和颜色。左侧输入框可修改整行单词；点击方格切换 **灰 → 黄 → 绿**，右键可以直接选色。
4. 点击“推导候选词”。双击候选词即可复制。
5. 输入下一次猜测后，再导入新的截图。

整页截图无法识别时，先用“裁剪图片”框选完整棋盘。也可以选择“手动录入 / 清空”，自行填写猜词与颜色。

适用于 Windows 10 / 11 的 64 位电脑；当前版本已在 Windows 11 测试。首次启动可能需要几秒钟解压内置组件。

## 功能

- 自动识别 5–10 列棋盘，支持 PNG、JPEG、BMP、WebP 等图片。
- 使用 Windows 英语 OCR 与内置字形模板，截图在本机处理。
- 按完整 Wordle 反馈规则筛选，包括重复字母数量限制。
- 内置约 9.3 万个 5–10 字母词，包含美式、英式拼写和词形变化。
- 按英文使用频率排序，可选择“仅常用词”。
- 支持手动纠正识别结果、添加或删除猜词行。
- 可导入 UTF-8 TXT / CSV 自定义词库；每行一个词，或用空格、逗号分隔。导入词库仅在本次运行中生效。

## 示例

![十字母 Wordle 示例](data/sample.png)

点击程序中的“载入示例”会识别：

| 猜测 | 反馈 |
| --- | --- |
| AUTHORIZED | 黄黄黄灰灰黄黄灰灰黄 |
| MEITNERIUM | 灰灰黄黄黄灰绿绿黄灰 |
| TERRACOTTA | 黄灰黄灰黄灰灰灰灰灰 |

在内置词库中，唯一符合这些线索的答案是 **INDUSTRIAL**。

## 重复字母规则

程序先分配绿色，再从左到右分配黄色。同一字母一处灰色、另一处黄色或绿色时，灰色会限制该字母的出现次数。

例如 `ALLEY` 对答案 `APPLE` 的反馈为：**绿、黄、灰、黄、灰**。第二个 `L` 变灰，是因为答案中只有一个 `L`。

## 识别和排序的范围

- 清晰、完整的棋盘截图效果更好；模糊、遮挡、特殊字体或配色可能需要手动修正。
- 未安装 Windows 英语 OCR 语言包时，程序会使用内置字形识别和词库辅助校正。请核对橙色边框的方格。
- 排名依据常用程度，是启发式排序，不是游戏官方答案概率。
- 游戏的实际答案可能不在内置词库中；此时可以导入游戏词库。
- 程序运行时不联网、不上传截图。

## 从源码运行

需要 Windows 和 Python 3.13 x64。在项目根目录打开 PowerShell：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

## 测试与打包

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm WordleSolver.spec
```

打包结果为 `dist/Wordle求解器.exe`。依赖和数据会一起打包，使用者无需安装 Python。

GitHub Actions 会在推送代码或手动运行工作流时执行测试并构建 Windows EXE，可在运行结果的 **Artifacts** 下载。

## 项目文件

```text
app.py                   界面、图片导入与手动修正
core.py                  图像识别、反馈计算与候选词筛选
data/                    字形模板、词库与示例图片
tests/                   规则、识别与输入验证测试
WordleSolver.spec        Windows 单文件打包配置
requirements.txt         固定版本依赖
.github/workflows/       自动测试与打包
docs/GITHUB_UPLOAD.md    上传 GitHub 与发布 EXE 的步骤
THIRD_PARTY_NOTICES.txt  第三方许可证与词库署名
```

## 许可证与数据来源

本项目的程序代码采用 [MIT 许可证](LICENSE)。

`data/words.json` 根据 SCOWL / Hunspell 美式、英式词库扩展词形，并附加 wordfreq 的英文 Zipf 频率分数；这份派生数据按 **CC BY-SA 4.0** 分发。字形模板由 Windows 系统字体渲染，项目没有分发字体文件。

词库、依赖软件的来源、修改说明和完整署名见 [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt) 与 [数据说明](data/README.md)。代码的 MIT 许可证不替代这些第三方许可证。
