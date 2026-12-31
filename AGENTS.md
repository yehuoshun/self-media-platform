# self-media-platform（自媒体管理平台）项目约定

## 这是什么

自媒体管理平台。**当前只有一块：发布素材门禁**——吃 mdldm-maitian 那套 `publish.json`，校验字数 / 话题 / 链接 / 引流话术 / 封面 / 成片 faststart。零依赖 Python，跑完就退。

以后长别的模块（取链接、收数据、看板）时，一个模块一个文件放 `media_platform/` 下，命令行在 `script/cli.py` 加一个子命令；别把校验逻辑挪进新模块，它现在是唯一跑得通的。

## 硬约束

- **平台只有三家：B站 / 小红书 / 抖音**（2026-12-16 定）。不自行加视频号、快手、知乎、海外平台；要加先问。

- **不起常驻进程**：没有 daemon、没有轮询、没有文件监听。要定时就由外部调度器敲一次 `python script/cli.py check`。
- **不碰浏览器、不登录、不发布**：执行层不归这个仓。
- **零第三方依赖**：只用标准库。`requirements.txt` 不存在不是遗漏。
- **规则必须标来源**：往 `media_platform/rules.py` 加规则，`source` 只能是 `maitian-skill` / `maitian-mock` / `platform`，依据写进 `docs/borrow-notes.md`。没核对过的写 `verified: False`（只提醒不拦），核对过才翻 true。
- 仓库内每个代码文件和 Markdown 文件均不得超过 300 行；超出时按职责拆分，门面保留原公开名。

## 目录

| 路径 | 放什么 |
|---|---|
| `media_platform/rules.py` | 平台规则数据表（唯一需要经常改的文件） |
| `media_platform/check.py` | 校验主体 |
| `media_platform/mp4.py` | MP4 box 解析（faststart + 时长），纯标准库 |
| `script/cli.py` | 命令行入口 |
| `tests/` | unittest，改规则必须同时加用例 |
| `docs/borrow-notes.md` | 与麦田的借鉴对照：拿了什么、没拿什么、为什么 |
| `samples/` | 示例 `publish.json`，全虚构值 |

## 验收

```bash
python -m unittest discover -s tests -v
python script/cli.py check samples/publish.example.json --json
```

第二条对示例应当只报「找不到成片 / 封面」（样例目录不放二进制），**不该出现「未知平台」**——那说明 `rules.py` 和示例对不上。

## 提交

中文提交信息，格式 `范围: 改了什么(为什么)`，范围用 `rules` / `check` / `cli` / `docs` / `tests`。一改一推。
