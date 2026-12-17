# Markdown 发布素材契约（v1）

本文冻结 `make` 的输入格式：一份发布素材 Markdown 生成一份 `publish.json`，然后交给现有的 `python cli.py check` 校验。生成器只负责解析和组装数据，不登录、不发布、不处理视频或图片。

## 1. 契约边界与来源

输出必须是现有 `publish.json` 的 `version: 1` 结构。顶层字段来自 [samples/publish.example.json](../samples/publish.example.json)：

- `version`、`id`、`episode`、`name`、`video`、`durationSec`、`subtitle`、`requiredTags`、`schedule`；
- `covers`：封面 key 到相对文件路径的对象；
- `platforms`：平台 id 到平台对象的对象。

平台字段和现有规则表一致：

| Markdown 平台块 | 输出 `platforms` 键 | 输出字段 |
|---|---|---|
| `## xhs` | `xhs` | `covers`、`title`、`body`、`topics` |
| `## douyin` | `douyin` | `covers`、`title`、`body`、`topics` |
| `## bilibili` | `bilibili` | `covers`、`title`、`desc`、`tags` |
| `## skip` | 对应的 `xhs`/`douyin`/`bilibili` | `{ "skip": "原因" }` |

字段名、平台名和输出形状取自当前 `check.py`、`rules.py` 与示例 JSON。下面标注“本次约定”的内容是输入解析层新增的严格性，不修改现有校验规则。

## 2. 文件和总体语法

- 输入是 UTF-8 文本；换行统一按 LF 解释。文件必须以一个一级标题 `# 发布素材` 开始，标题后可有空行。
- 除多行正文块外，每行都是 `键: 值`，键与冒号之间不得有空格；值两端的普通空白去掉，值内部空白保留。按第一个 ASCII 冒号分隔，因此标题或正文可以包含冒号。
- 空行允许出现在字段之间和多行正文中，不产生字段值。
- 顶层字段按出现顺序解析，但输出按固定顺序写出：`version`、`id`、`episode`、`name`、`video`、`durationSec`、`subtitle`、`requiredTags`、`schedule`、`covers`、`platforms`。因此同一输入每次生成相同 JSON。
- 顶层字段必须先于 `## covers`；`## covers` 必须先于平台块。每个键或块最多出现一次（见错误语义）。
- 不支持 YAML front matter、隐式 Markdown 列表、HTML 注释或任意未声明语法。实现者可以接受文件末尾一个换行，但不得把它写入正文值。

### 2.1 顶层字段

以下字段必须出现一次：

| 字段 | 输入值 | 输出 | 约束 |
|---|---|---|---|
| `version` | 整数 | `version` | 必须恰为 `1`；这是现有 `check.py` 的唯一版本 |
| `id` | 非空单行字符串 | `id` | 本次约定：用于稳定标识，不自动改写 |
| `episode` | 十进制整数 | `episode` | 本次约定：必须为非负整数 |
| `name` | 非空单行字符串 | `name` | 与示例一致；供校验报告显示 |
| `video` | 路径字符串 | `video` | 必须是相对媒体路径，规则见第 4 节 |
| `durationSec` | 非负整数或小数 | `durationSec` | 数字原样写入；若提供，现有检查会与 MP4 实际时长比较 |
| `requiredTags` | 逗号列表 | `requiredTags` | 解析为字符串数组；至少一个非空项 |

以下字段可选，最多出现一次；缺省时不写入输出：

| 字段 | 输入值 | 输出 |
|---|---|---|
| `subtitle` | 非空字符串（通常为相对路径） | `subtitle` 原值 |
| `schedule` | 非空字符串 | `schedule` 原值（推荐 ISO 8601，如 `2026-12-18T18:00:00+08:00`） |

`requiredTags`、`topics`、`tags` 和平台 `covers` 都使用同一种逗号列表语法：逗号和中文逗号都可作分隔符；每项去掉两端空白；空项、只有 `#`/`@` 的项和重复分隔符均报错，不静默丢弃。输出保留项内的 `#` 或 `@`，因为现有检查只在比较首个标签时去掉这些前缀。

### 2.2 covers 块

`## covers` 是必需块，块内每行是：

```text
<cover-key>: <相对图片路径>
```

例如：

```text
## covers
3x4: 封面/cover-3x4.png
4x3: 封面/cover-4x3.png
16x9: 封面/cover-16x9.jpg
```

它生成：

```json
"covers": {
  "3x4": "封面/cover-3x4.png",
  "4x3": "封面/cover-4x3.png",
  "16x9": "封面/cover-16x9.jpg"
}
```

至少声明一张封面。key 必须是非空单行字符串；同一个 key 重复时报错。路径必须是相对路径：允许 `/` 或 `\\` 作为输入分隔符，输出统一为 `/`；拒绝盘符路径、以 `/` 或 `\\` 开头的绝对路径，以及含有 `..` 路径段的路径。路径按生成的 `publish.json` 所在工程目录解析，必须能被现有 `check.py` 找到；生成器不检查图片格式，也不复制或加工图片。

### 2.3 平台块

至少声明一个 `xhs`、`douyin`、`bilibili` 或 `skip` 块。每个平台最多只能产生一个输出键；不能同时发布和跳过同一平台。

发布块允许的字段严格如下，字段含义与当前 `rules.py` 相同：

- `xhs`：`covers`、`title`、`body`、`topics`；`title`、`body` 为必填非空字符串。
- `douyin`：`covers`、`title`、`body`、`topics`；`title`、`body` 为必填非空字符串。
- `bilibili`：`covers`、`title`、`desc`、`tags`；`title`、`desc` 为必填非空字符串。

`covers` 必须是非空逗号列表，列表项必须已在 `## covers` 中定义。生成器不擅自补封面：现有规则要求小红书引用 `3x4`，抖音引用 `4x3` 或 `3x4`（首选 `4x3`），B 站引用 `16x9`；缺首选比例交给现有 `check.py` 报错。`topics` 和 `tags` 是逗号列表，分别写入数组；`douyin` 的话题数量仍由现有规则限制为最多 5 个，其他平台按现有规则处理。

正文可用单行值，也推荐用 `|` 开启多行值：

```text
body: |
  第一段正文。

  第二段正文，保留中间空行。
```

`|` 下一行起的缩进正文去掉共同的两个空格，直到遇到下一个不缩进的字段或 `##` 标题；换行和段落空行保留。多行正文不能为空。`desc` 的规则相同。多行正文中不再解析 `键: 值`，所以冒号不会产生新字段。

`## skip` 块只接受以下形式，每行一个平台：

```text
## skip
xhs: 暂无竖版封面
bilibili: 本期暂不投放
```

每个目标平台只能出现一次，原因必须非空。上例生成：

```json
"platforms": {
  "xhs": {"skip": "暂无竖版封面"},
  "bilibili": {"skip": "本期暂不投放"}
}
```

`skip` 只表示该平台本期不生成发布字段；现有 `check.py` 会输出 `info`「跳过：…」，不会把它当作错误。`skip` 块不能把未知平台写入输出，也不能与同平台发布块并存。

## 3. 字段映射速查

| Markdown | `publish.json` | 说明 |
|---|---|---|
| 顶层 `version`…`schedule` | 同名顶层字段 | 不改名、不猜默认值；可选字段缺省不写 |
| `## covers` 下 `<key>: <path>` | `covers[key] = path` | 路径规范化为 `/` |
| `## xhs` 的 `covers/title/body/topics` | `platforms.xhs` 同名字段 | 与示例 xhs 对应 |
| `## douyin` 的 `covers/title/body/topics` | `platforms.douyin` 同名字段 | 与示例 douyin 对应 |
| `## bilibili` 的 `covers/title/desc/tags` | `platforms.bilibili` 同名字段 | 与示例 bilibili 对应 |
| `## skip` 的 `<platform>: <reason>` | `platforms[platform].skip` | 本次约定的输入便利语法，输出采用现有 `check.py` 已支持的 `skip` 字段 |

## 4. 路径、确定性与重复运行

Markdown 与输出 `publish.json` 位于同一个工程目录时，`video`、`subtitle`（若为路径）和 `covers` 路径都相对于该目录。生成器只写相对路径，不把当前机器的绝对路径写入 JSON。路径分隔符统一为 `/`，其他字符串、数组顺序和数字值保持输入语义。

输出对象键按固定顺序写出，平台顺序固定为 `xhs`、`douyin`、`bilibili`；列表顺序按 Markdown 中首次出现的顺序保留。相同输入文件和相同目标目录重复运行，必须得到字节相同的 `publish.json`（包括换行和 JSON 缩进）。不读取当前时间、不生成随机 id、不扫描目录来推断字段；`id`、`schedule` 等值必须来自输入。

## 5. 错误语义与写文件原子性

解析失败、字段类型不对或路径不合法都属于生成失败，错误输出必须包含 `素材文件路径:行号: 错误原因`；行号从 1 开始。重复字段同时报告首次定义行和重复行，便于定位。缺失字段没有自身行号时，顶层字段使用文件末尾行号，平台字段使用对应 `## 平台` 标题行，缺失 `## covers` 使用文件末尾行号；错误原因中仍须明确缺失的字段名。至少覆盖以下错误：

- 缺必填顶层字段、缺 `## covers`、没有任何平台块；
- 重复顶层字段、重复 `covers` key、重复平台块或同平台同时发布和 skip；
- 未知顶层键、未知平台标题、平台块未知键、`skip` 中未知平台；
- `version` 不是 1、数字/列表格式错误、空的必填文本或 skip 原因；
- `topics`/`tags`/平台 `covers` 的空项、重复分隔符或无法解析的值；
- `covers` 未声明被平台引用的 key；绝对路径、路径穿越或空媒体路径。

这些是输入契约错误，生成器不得降级为警告，也不得把未知键或未知平台原样透传。未知平台若已存在于手工编辑的 `publish.json`，仍按当前 `check.py` 的既有行为报 `warn` 并跳过校验；这不改变 Markdown 生成器的严格输入契约。

生成器必须在内存中完成解析、类型检查和结构组装，全部成功后才写文件。建议先写同目录临时文件并使用原子替换；任何失败都不得创建或覆盖 `publish.json`，既有 `publish.json` 也必须保持原样。不得留下可被 `check` 误读的半成品。

生成成功后，再运行：

```bash
python cli.py check <工程目录>
```

该命令仍负责视频是否存在、封面文件是否存在、faststart、平台字数、外链、引流话术、海外模型名、话题上限和标签首位等校验；Markdown 生成器不复制这些规则，也不提前改写文案。

## 6. 完整示例

下面的输入可映射到 `samples/publish.example.json` 的三平台字段。示例媒体文件名是虚构值；生成器不会要求它们存在，但随后串联 `check` 时，现有样例目录会按 README 约定报告找不到成片/封面。

```markdown
# 发布素材
version: 1
id: demo-ep3
episode: 3
name: 示例系列 · 第 3 期｜示例标题
video: 成片.mp4
durationSec: 612
requiredTags: 示例账号
schedule: 2026-12-18T18:00:00+08:00

## covers
3x4: 封面/cover-3x4.png
4x3: 封面/cover-4x3.png
16x9: 封面/cover-16x9.jpg

## xhs
covers: 3x4
title: 这场的换人晚了一步
body: |
  跟朋友讲这周看的这场：为什么两次换人之后，中场反而更空了。

  例子一、例子二、踩过的坑。
topics: 示例账号, 足球

## douyin
covers: 4x3
title: 换人晚了一步，中场就空了
body: 同一件事，短视频版：三个镜头说清。
topics: 示例账号, 足球, 战术

## bilibili
covers: 16x9
title: 示例标题：这场为什么输在中场
desc: |
  开场一段介绍。

  站点：https://example.com/post/3?utm_source=bilibili&utm_medium=video&utm_campaign=demo-ep3

  章节：
  00:00 开场
  01:20 换人
tags: 示例账号, 足球, 战术
```

对应输出的核心结构（换行和键顺序按第 4 节确定）为：

```json
{
  "version": 1,
  "id": "demo-ep3",
  "episode": 3,
  "name": "示例系列 · 第 3 期｜示例标题",
  "video": "成片.mp4",
  "durationSec": 612,
  "requiredTags": ["示例账号"],
  "schedule": "2026-12-18T18:00:00+08:00",
  "covers": {
    "3x4": "封面/cover-3x4.png",
    "4x3": "封面/cover-4x3.png",
    "16x9": "封面/cover-16x9.jpg"
  },
  "platforms": {
    "xhs": {
      "covers": ["3x4"],
      "title": "这场的换人晚了一步",
      "body": "跟朋友讲这周看的这场：为什么两次换人之后，中场反而更空了。\\n\\n例子一、例子二、踩过的坑。",
      "topics": ["示例账号", "足球"]
    },
    "douyin": {
      "covers": ["4x3"],
      "title": "换人晚了一步，中场就空了",
      "body": "同一件事，短视频版：三个镜头说清。",
      "topics": ["示例账号", "足球", "战术"]
    },
    "bilibili": {
      "covers": ["16x9"],
      "title": "示例标题：这场为什么输在中场",
      "desc": "开场一段介绍。\\n\\n站点：https://example.com/post/3?utm_source=bilibili&utm_medium=video&utm_campaign=demo-ep3\\n\\n章节：\\n00:00 开场\\n01:20 换人",
      "tags": ["示例账号", "足球", "战术"]
    }
  }
}
```

接着在该工程目录执行 `python cli.py check <工程目录>`。因为示例没有放二进制成片和封面，预期只出现现有 README 所述的缺文件问题；不应出现未知平台、结构版本或平台字段错误。
