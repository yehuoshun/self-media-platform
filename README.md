# 自媒体管理平台（self-media-platform）

管自己的自媒体：一期内容从稿子到各平台发布，以及这一路上的检查。

**现在只有一块：发布前的那道闸**——校验一期工程的 `publish.json`：各平台字数、话题数、外链与引流话术、标签首位，以及成片是不是 faststart。当前只接 B站 / 小红书 / 抖音（见[平台范围](#平台范围)）。取链接、收数据、看板这些还没写，按需再长。

零依赖，纯标准库，一个目录一跑就退出（-16 LUFS 与转码这类事不在这里做）。

## 为什么有这个仓

看 [mdldm-maitian](https://github.com/CzzzzzzJ/mdldm-maitian) 之后的一个判断：**它的规则价值大于它的运行时。**

麦田把一件事做得很好——`publish.json` 这个结构，一期视频要发的每个平台、每个字段、每张封面，全在一份 JSON 里说清。但两头的资产拿不到手：

- 平台字数规则在闭源插件的 `lib/bundle.js`（导出 `PLATFORMS` / `validate` / `len`），仓库只是 `import` 它，规则本身不可复用；
- `skills/maitian-publish/SKILL.md` 里那套实战规则（小红书标题 ≤20、抖音话题 ≤5、小红书与抖音不放链接、成片必须 faststart…）是纯自然语言，人看得懂，机器校验不了。

这个仓把两头接上：**schema 照它的 `publish.json`，规则落成可执行的数据表（`media_platform/rules.py`），运行时一刀不搬。**

## 它不干什么

| 不做 | 为什么 |
|---|---|
| 不碰浏览器、不登录、不发布 | 执行层是麦田商店插件的活，闭源且跟平台赛跑，复制过来只会变成负担 |
| 不起常驻进程、不建数据库 | 本工作区硬约束：非必要不常驻，只做「调一次、跑完退出」 |
| 不代替人点「发布」 | B站、小红书、抖音最后一下都由人点，降风控，这是麦田的设计，也是我们的 |

## 用法

```bash
# 校验一期工程目录（目录里有 publish.json）
python cli.py check /path/to/工程目录

# 顺带检查每个平台第一个标签是不是含账号名
python cli.py check /path/to/工程目录 --account 我的账号名

# 给别的脚本吃
python cli.py check /path/to/工程目录 --json

# 看规则表
python cli.py rules
python cli.py rules xhs

# 从 Markdown 发布素材生成 publish.json
python cli.py make samples/publish-material.example.md --out /path/to/工程目录
```

`make` 只按 [docs/make-contract.md](docs/make-contract.md) 做确定性字段映射：解析 UTF-8 Markdown、规范化相对路径、组装 `version=1` 的 `publish.json`，不生成文案、不处理媒体、不登录或发布。解析失败会报告素材行号，并不会留下半成品输出；生成后再运行 `check` 执行平台规则校验。

退出码：`0` 通过（可能带提醒）、`1` 有会被拦的问题、`2` 用法错。

输出长这样：

```
工程：某队某场｜第 3 期（ep3）
  B站   title 24/80，desc 320/2000  封面 16x9  待你点发布
  小红书 title 24/20，body 410/1000  封面 3x4   待你点发布
❌ [小红书] title 24 字，超过上限 20
❌ [小红书] 这个平台不放外链，正文里有 1 条：https://example.com/x
⚠️ [B站] title 上限 80 未复核，按平台公开限制提醒
校验未通过：2 个问题，1 条提醒
```

## 平台范围

只接三家，多一个都不接（范围 2026-12-16 定）：

| 平台 | `publish.json` 里的键 | 校验的字段 | 话题 | 外链 | 封面 |
|---|---|---|---|---|---|
| 小红书 | `xhs` | `title` ≤20、`body` ≤1000 | 不限 | 不放 | 3:4 |
| 抖音 | `douyin` | `title` ≤30 | ≤5 个 | 不放 | 4:3 或 3:4 |
| B站 | `bilibili` | `title` ≤80、`desc` ≤2000 | 不限 | 可放，要带 `utm_campaign` | 16:9 |

小红书与抖音另拦引流话术和海外模型厂商名；B站 不拦（它本来就是放链接的地方）。

要加平台：`media_platform/rules.py` 加一项、`tests/` 加用例、`docs/borrow-notes.md` 写依据。平台特例（时长上限、体积上限、链接条数、加权计字）**按需再加，别预埋**——没人用的分支就是以后要拆的死代码。

`publish.json` 里出现没登记的平台不会报错，只出一条 ⚠️「未知平台，跳过校验」。

## 校验什么

**结构**：`version` 必须是 1；`video` 存在且文件真在；`covers` 每张封面文件真在；平台引用的封面 key 必须在 `covers` 里定义；平台块里有的首选比例（B站 16:9、小红书 3:4、抖音 4:3 或 3:4）必须被引用。

**成片**：按 top-level box 顺序找第一个 `moov` / `mdat`——先撞 `mdat` 就是没 faststart，小红书会报「无视频流信息」、抖音不出表单。纯 Python 解析，不依赖 ffprobe。

**文字**：按平台规则表逐个字段比上限/下限，按 Unicode 码点计数（与麦田插件 `len = [...s].length` 一致，emoji 算 1）。

**话题与标签**：话题数不超平台上限；`requiredTags` 给的账号名要出现在第一个标签里。

**链接与话术**：小红书 / 抖音出现外链直接拦；B站 放链接可以，但没带 `utm_campaign` 会提醒；引流话术（微信、私信、去主页领…）和海外模型厂商名（Claude、ChatGPT、Gemini…）在小红书 / 抖音拦下。

## 规则可信度

`rules.py` 里每条字段规则带 `source`，决定命中时报 ❌ 还是 ⚠️：

| source | 含义 | 输出级别 |
|---|---|---|
| `maitian-skill` | 麦田 `SKILL.md` 原文写明 | ❌ |
| `maitian-mock` | 从麦田测试的 `PLATFORMS` mock 反推（真实规则在闭源插件里） | ❌ |
| `platform` | 平台公开限制，本仓尚未复核 | ⚠️ |

没把握的数字写成 `verified: False`，只提醒不拦——**宁可多一句提示，不替平台下判决**。复核过就翻 `verified` 并在提交信息里写清依据。

## 与 football-copy-check 的分工

| 仓 | 管什么 | 什么时候跑 |
|---|---|---|
| `football-copy-check` | 文案本身：口播稿、术语、外行词、结构闸门 | 写稿时 |
| `self-media-platform` | 文案落地到各平台的形式：字数、话题、链接、封面、成片封装 | 剪辑完成、发布之前 |

前者能吐 `publish.json` 的字段，这个仓负责在发出去之前把它按住。

## 自测

```bash
python -m unittest discover -s tests -v
```

21 个用例覆盖：faststart 判定、缺文件、版本号、三家平台各一遍、声明时长与实际成片比对、未复核规则只警告、码点计数、标题超限、话题上限、链接与话术红线、`skip` 不算错、标签首位。
