# 内置数据

## words.json

按字母数量分组的词库，格式为 `{ "5": [["APPLE", 4.7], ...], ... }`。每一项为大写单词和英文 Zipf 使用频率分数。

- 原词库：Kevin Atkinson 及贡献者维护的 SCOWL / Hunspell，版本 **2026.02.25**，美式和英式 large 词库。
- 频率分数：Robyn Speer 及贡献者维护的 wordfreq **3.1.1**。
- 修改：展开词库中允许的前缀、后缀和可组合词形；保留 5–10 位 ASCII 小写词；去重并转成大写；添加保留两位小数的英文 Zipf 分数。
- 专有名词通常通过原词库大小写过滤排除；这不保证游戏一定接受所有收录词。
- 此派生数据库按 **CC BY-SA 4.0** 分发；继续分发或修改这份数据库时应保留署名、说明修改并采用相同许可证。此要求适用于数据库，不将项目代码的 MIT 许可证改为 CC BY-SA。

来源和许可证地址：

```text
https://github.com/en-wl/wordlist/releases/tag/rel-2026.02.25
https://github.com/rspeer/wordfreq
https://creativecommons.org/licenses/by-sa/4.0/
```

原始词库许可说明见 `dictionary-notice.txt`，完整第三方说明见 `THIRD_PARTY_NOTICES.txt`。

## templates.npz

单个大写字母的标准化图像模板和对应字母。由 Windows 系统字体的多种字号、二值化阈值渲染得到；仅用于辅助图片识别。没有分发任何字体文件。

## sample.png

项目测试和演示用的十字母游戏截图。对应猜测 `AUTHORIZED`、`MEITNERIUM`、`TERRACOTTA`，内置词库中的唯一匹配为 `INDUSTRIAL`。
