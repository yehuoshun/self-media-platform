# 借鉴对照：mdldm-maitian → self-media-platform

参照版本：`CzzzzzzJ/mdldm-maitian` @ `9848a3c`（2026-12-11，v0.5.0 之后）。所有引用都指该版本的路径。

## 一、拿了什么

| 拿的东西 | 出处 | 怎么落的 |
|---|---|---|
| `publish.json` 的整体结构 | `src/make-publish.mjs:103-117`（`out` 对象的字段表） | `check.py` 直接认这套字段：`version / id / episode / name / video / durationSec / subtitle / requiredTags / schedule / covers / platforms` |
| 平台 id 与字段名 | 同上 `:78-95` | `bilibili{title,desc,tags}`、`xhs{title,body,topics}`、`douyin{title,body,topics}`、`channels{shortTitle,body,topics}`、`kuaishou`、`zhihu`、`youtube{title,desc,tags}`、`x{text}`、`instagram{caption}`、`threads{text,topic}` |
| 规则的结构 | `tests/zhihu-publish.test.mjs:20-23` 的 `PLATFORMS` mock —— `{name, fields:{字段:[min,max]}, topics, maxTopics, links}` | `rules.py` 的每平台字典同构，加了 `verified/source` 两个字段记录可信度 |
| 校验的判定语义 | 同上 `:24-45` 的 `validate()` mock：空字段「只有 N 字/为空」、超限「N 字，超过上限 M」、话题超额、未知平台只警告 | `check.py` 的 `check_project()` 逐条对应 |
| 计字口径 | 同上 `:19` `const len = (s) => [...(s||'')].length` —— 按码点 | `text_len()` 用 `len(s)`；X 另加 CJK 加权 2 |
| faststart 判定 | `src/validate.mjs:14-21`：顺序找第一个 `moov`/`mdat`，先撞 `mdat` 即非 faststart，报错文案「小红书报无视频流信息、抖音不出表单」 | `mp4.py` 的 `probe()`，并且额外解析 `mvhd` 拿时长 |
| 封面 key 必须已定义 | `tests/zhihu-publish.test.mjs:36` | `check.py` 的「封面 X 没有在 covers 里定义」 |
| 平台规则文字 | `skills/maitian-publish/SKILL.md`「各平台规则（实战总结）」整节 | `rules.py` 逐条转成数字，标 `source="maitian-skill"` |
| 成片 faststart 的转码命令 | 同上「④ 建发布工程」 | README 里给同一条 `-movflags +faststart` |

## 二、没拿什么，以及为什么

| 没拿 | 它是什么 | 为什么不拿 |
|---|---|---|
| `src/hub.mjs` daemon | 常驻进程，30 分钟扫一次 `rootPath`、调度、飞书通知 | 本工作区硬约束：非必要不常驻，只做「调一次跑完退出」。真要调度，用外部调度器敲一次 CLI |
| `src/db.mjs` + `node:sqlite` | 状态机（`LOCKED = ['filled','awaiting_user','scheduled','published']`）、防重、指标采样 | 防重是「发布执行」的问题；这个仓不发布，就没有这份状态要维护 |
| `src/publish-lock.mjs` | 跨进程发布锁（TTL 3 分钟 + `process.kill(pid,0)` 探活 + 续约） | 同上；没有并发写发布状态的场景 |
| `src/chrome-shim.mjs` + CDP | 在 Node 里伪造 `chrome.tabs/chrome.debugger`，把商店插件当库跑 | 这是麦田最巧的一招，也是最重的一处依赖：绑定一个闭源插件、专用 Chrome、调试端口。复刻它等于复刻整条维护链 |
| `src/metrics.mjs` / `followers.mjs` | 靠 `__vue__`、`__reactFiber`、`videoInfo` 扒平台内部结构 | 与平台改版赛跑，天生持续维修；数据回收不是这个仓的问题 |
| `src/web.mjs` 大屏 | 网页看板 + 口令 + Cloudflare Access | 已有 `data-dashboard`，不重复造 |
| `src/feishu.mjs` | 文字 → 飞书卡片 | 通知归调度侧，不归闸门 |
| `make-publish.mjs` 的 md→json 解析 | 从「发布素材.md」抠字段 | 值得做，但那是「生成」不是「校验」。这一版先只做闸门；要做就照 `:36-59` 的切节 / `field()` / `splitTopics()` 逻辑另起一个 `make.py` |

## 三、它最有价值的一条判断（也是这个仓存在的理由）

麦田的 `validate.mjs` 只有 39 行，核心是：

```js
const { validate, PLATFORMS, len } = await import(pathToFileURL(path.join(pluginDir(), 'lib', 'bundle.js')).href);
```

**规则不在仓库里，在闭源插件里。** 仓库调用它，就等于把「规则能不能校验」这件事一起外包给了插件版本。`tests/zhihu-publish.test.mjs` 里那份 `PLATFORMS` mock 反过来说明：插件改规则，仓库的测试不会知道。

于是「借鉴麦田」实际能借鉴的只有两条：**它的 schema（可复用）和 `SKILL.md` 的文字规则（可转成数据）**。剩下的运行时，越像它就越绑死在它身上。

## 四、还差的（下一步候选，按价值排序）

1. **`make.py`**：把「发布素材.md」按 `make-publish.mjs` 的切节规则转成 `publish.json`，直接吃现在写口播稿的 md 流程。
2. **规则复核**：把 `verified: False` 的几条（B站标题 80、B站简介 2000、小红书正文 1000）对着平台后台核对，改 `verified` 并写上日期。
3. **接 `football-copy-check`**：那边出稿，这边出 `publish.json` 并跑一遍闸门，串成一条命令。
4. **faststart 自动修**：`ffmpeg -c copy -movflags +faststart` 封装一层，闸门报错时可一键重封装（现在只是告诉你命令）。

## 五、2026-12-16 范围收窄

第一版按麦田的十个平台全铺了一遍，boss 说「我目前只要 B站 小红书 抖音」，于是砍到三家：

| 砍掉的 | 原规则来源 |
|---|---|
| 视频号 `channels` | `shortTitle` 6–16（SKILL.md） |
| 快手 `kuaishou` | 标题 ≤30、正文 ≤1000（测试 mock） |
| 知乎 `zhihu` | 标题 ≤50、正文 ≤2000、话题 ≤10（测试 mock） |
| YouTube `youtube` | 标题 ≤100、简介 ≤5000、禁 `<>` |
| X `x` | 加权计字 280 |
| Instagram `instagram` | caption ≤2200、话题 ≤30、≤20 分钟、≤1GB |
| Threads `threads` | text ≤500、≤5 分钟、链接 ≤5 条 |

跟着一起删的还有只在上述平台生效的校验分支：`videoMaxSec`、`fileMaxMB`、`linksMax`、`banChars`、加权计字（`text_len(weighted=True)` 保留，有测试，是通用工具函数）。理由同上——没人用的分支就是以后要拆的死代码。

要恢复某个平台：`rules.py` 加回一项，把上表对应行搬回 `tests/`，`README.md` 的平台表加一行即可。规则原文仍在麦田 `skills/maitian-publish/SKILL.md` 与 `tests/zhihu-publish.test.mjs` 的 mock 里。

顺手补的一条校验：`durationSec` 声明值与成片实际时长差超过 2 秒报 ⚠️——防「传错片」这种事故，用上了 `mvhd` 解析出来的时长，不再让它白读。

