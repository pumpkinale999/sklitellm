# LiteLLM · ASR 服务共识

**用途**：钉死平台经 LiteLLM 对外提供语音转写（ASR）的定位、边界、上游选型、对外契约、凭证与计量、以及落地缺口。  
**版本**：v0.4.1（2026-12-01）  
**状态**：共识已拍 · **实现硬建议已拍（§3）** · 上游 Key 已入生产 · 密钥运维写入 fill-secrets · **经网关冒烟通过（Virtual Key + text + spend）** · **按人会议 VK H1–H9 已拍（§5.2 · 月预算 ¥9≈30h）**  
**运维填密**：[skportal-litellm-fill-secrets.md](./skportal-litellm-fill-secrets.md)（含 `DASHSCOPE_API_KEY` 与 `KEY=value` 纪律）  
**运维白名单**：[asr-file-ops.md](./asr-file-ops.md)（每人会议 VK）  
**对外 API**：`POST /v1/audio/asr/file` · `GET /v1/audio/asr/file/tasks/{id}`  
**仓**：`sklitellm` / 本地目录 `litellm` → `docs/`  
**对照**：[litellm-skstudio集成共识.md](./litellm-skstudio集成共识.md)（身份 / Virtual Key / 计量总册）  
**关联**：会议数字员工小T（[`skfde-小T-数字员工.md`](../../skfde/docs/skfde-小T-数字员工.md) §9.1 / §11.10）

**本阶段明确不谈**：内网 FunASR 切换、按敏感度分流、多上游路由——暂挂起，不进入本期设计与排期。

---

## 0. 一句话

> ASR 是 LiteLLM 网关上的一类可计量调用：**业务只持 skstudio Virtual Key**；`DASHSCOPE_API_KEY` 只住网关。本期上游固定为阿里云百炼 **paraformer-v2 录音文件转写**。对外逻辑名 **`asr-file`**；交互以 **异步任务 + `file_url`** 为第一契约。

---

## 1. 为什么 ASR 要进 LiteLLM

| 诉求 | 不经网关 | 经 LiteLLM |
|------|----------|------------|
| 账号 / 上游 Key | 各产品或 bot 直持云 Key | **唯一落点** `/etc/litellm/litellm.env` |
| 支出 / 预算 | 另记一本账，难与 LLM 对齐 | Virtual Key 预算、spend、按模型统计同一套 |
| 审计 | 分散 | 与现有 LLM 调用流水同体系 |

**红线**（与 LLM 一致）：

- `DASHSCOPE_API_KEY` **永不**下发浏览器、永不进 skagent 用户票据、永不进 git；
- 会议 bot / skfde / skdev 只使用 **Virtual Key** → `https://skportal.shukun.net/litellm`。

---

## 2. 生态位与调用链

```
录音上传到业务/平台对象存储
    → 短时预签名 HTTPS URL（file_url）
    → 会议 bot MCP（Virtual Key）
    → LiteLLM（鉴权 · 异步任务 · 计量）
    → 阿里云百炼 paraformer-v2
    → 转写正文（业务自存；上游结果链约 24h 失效）
    → agent 整理纪要 / tenant 入库
```

| 层 | 职责 | 不负责 |
|----|------|--------|
| **LiteLLM** | ASR 门面、上游适配、Key、预算、spend、任务元数据 | 录音长期存储、会议 UI、纪要结构化、材料库入库 |
| **会议 bot（skagent packages）** | MCP 调转写、引导包、整理流程 | 持有云 Key、自建计费 |
| **tenant（skfde / skdev…）** | 入口、票据、录音存储与留存策略、产物入库 | ASR 引擎本身 |

---

## 3. 实现硬建议（已拍 · 2026-11-30）

施工与评审以本节为准；与旧草案冲突时以本节覆盖。

| # | 议题 | 硬建议 | 为什么 |
|---|------|--------|--------|
| **H1** | 输入 | **只收 HTTPS `file_url`**；长音频 **不**经 litellm multipart 上传 | Paraformer 原生 URL；现网 transcription 整文件进内存，长会不可用；录音本就需业务侧存储 |
| **H2** | 交互 | **异步第一契约**：提交 → `task_id` → 查询；同步等待仅短音频（建议 &lt;2min），超时拒 | 长会数分钟级；同步占 worker、易撞代理超时；产品本就是「转写中」 |
| **H3** | 模型名 | 对外逻辑名 **`asr-file`**，上游映射 **`paraformer-v2`** | 调用方不写死云型号；本期不做多上游，但仍用逻辑名避免以后改 MCP |
| **H4** | 套餐 | **不进全员缺省 tier**；会议 bot / 专用 Virtual Key 白名单放行 | 按小时计费，防 Playground 刷量 |
| **H5** | 说话人 | **`diarization` 默认关**；多人会由会议 bot 显式开 | 默认最便宜最稳；成本优先选型 |
| **H6** | 计量 | 仅 **`SUCCEEDED`** 按结果 **真实时长** 入账；失败/取消不计；PENDING 不计 | 公平；对齐「成功才耗用量」；任务态须持久化以便补记 |
| **H7** | 切段 | **ASR 层 MVP 不切**；单文件单任务（官方 &lt;12h） | 上游已处理长音频；网关切段易重复计费/丢缝；摘要切段属会议 bot |
| **H8** | 调用方 | 会议侧 **MCP → LiteLLM**；进程内 Virtual Key；agent 不碰 `DASHSCOPE_*` | 凭证纪律与 skagent 工具面一致 |
| **H9** | 存储 | 录音与转写**正文长期保存归业务**；litellm 只留 task/时长/模型/key 等计量元数据 | 网关不是内容库；阿里结果链约 24h，正文必须自存 |

**路由形态（落实 H1/H2）**：勿把长会伪装成 OpenAI Whisper 同步上传。建议独立清晰路由（例如 `POST /v1/audio/asr/file` 提交 + `GET …/tasks/{id}` 查询，具体路径实现时可微调，语义不得退回「长会假同步」）。短音频同步若做，须硬时长上限。

---

## 4. 上游：阿里 paraformer-v2

### 4.1 选型（已拍）

| 维度 | 结论 |
|------|------|
| **成本** | 文件转写档位相对实时 / Fun-ASR 云版更便宜 |
| **形态** | 会后批处理，不用实时流式 |

非目标：实时字幕、一句话短指令 ASR（可另立条目）。

### 4.2 协议要点

| 项 | 规格 |
|----|------|
| 产品 | DashScope **录音文件识别** |
| 上游模型 | `paraformer-v2` |
| 地域 | 华北 2（北京）；Key 与地域勿混用 |
| 输入 | 公网 **HTTP(S) URL**，单次 1 个 |
| 调用 | `X-DashScope-Async: enable` → 轮询 `task_id` → 拉 `transcription_url` |
| 限制 | ≤2GB、≤12 小时（官方口径） |
| 默认参数 | `language_hints: ["zh","en"]`；`diarization_enabled: false` |
| 结果 | 下载链约 **24h**；业务自存正文 |

### 4.3 为何不能「只配 model_list」

须在 sklitellm 增加 **DashScope 文件 ASR provider**（URL 提交、异步轮询、响应归一、成功时长写入 spend）并注册路由。Key 已在 env **不等于** 经网关可用。

---

## 5. 凭证与配置

### 5.1 上游 Key

| 项 | 规格 |
|----|------|
| 变量名 | `DASHSCOPE_API_KEY` |
| 生产 | `/etc/litellm/litellm.env`（`root:devops`、`660`） |
| 本机 | `litellm/.env`（勿提交） |
| config | `os.environ/DASHSCOPE_API_KEY`，禁止明文进 git |
| 格式 | **必须** `KEY=value`（`=` 两侧无空格） |

**生产实证（2026-11-30）**：`DASHSCOPE_API_KEY = …` 导致 systemd 未加载；修正并重启后 `present_in_proc`。备份：`/etc/litellm/litellm.env.bak-dashscope-fix`。

### 5.2 业务侧 Key（2026-12-01 修订）

skstudio 凭证 API → Virtual Key → 只打 `https://skportal.shukun.net/litellm`。  
`asr-file` **不**进全员缺省套餐（H4）。

| 裁决 | 说明 |
| ---- | ---- |
| **每人一把会议专用 VK** | 懒创建；与日常 `tier0` 分开；策略 `meeting_asr`（skstudio） |
| **白名单** | `asr-file` + 会议成稿固定便宜 chat；**不**进 tier0 |
| **月预算** | 产品 **¥9 / 约 30h**；网关 **`max_budget=1.20` USD / 30d**（=30h×$0.04/h；**禁止**把 9 当美元填） |
| **调用面** | 仅会议纪要链路（skfde / 小T） |
| **闸** | Key.`models` + 调用纪律；不认 bot_id |
| **已取消** | 共享服务级 `MEETING_LITELLM_KEY`（skfde 配置项已删） |

硬建议全文：[`skfde-小T-数字员工.md`](../../skfde/docs/skfde-小T-数字员工.md) §11.10 H1–H9。运维：[asr-file-ops.md](./asr-file-ops.md)。

---

## 6. 计量

| 项 | 口径 |
|----|------|
| 维度 | 音频时长（`audio_transcription_duration` 或等价） |
| 入账时机 | 任务 **SUCCEEDED** 后按真实时长（H6） |
| **按人** | 会议 VK / `user_id` Usage（每人会议 Key 的 spend） |
| **按服务** | Usage / SpendLogs 按逻辑名 **`asr-file`** 汇总 = 转写整体花费 |
| 展示 | LiteLLM Admin Usage：`tab=users` 与 `tab=models` 双可见 |
| 预算 | 会议 VK：`$1.20` / 30d（对内 ¥9≈30h asr）；超限 429；与 tier0 隔离；禁止轮换洗额度 |
| 持久化 | 异步任务状态须可落库（或等价），避免进程重启丢补记 |

---

## 7. 落地状态与缺口

### 7.1 已完成

| 项 | 证据 |
|----|------|
| 选型与硬建议 H1–H9 | §3–§4 |
| 生产 `DASHSCOPE_API_KEY` + 格式修正 | §5.1 |
| **直连** DashScope 冒烟 | `welcome.mp3` →「欢迎您使用阿里云。」；`SMOKE=PASS` |

### 7.2 代码已落（本仓）

| 项 | 落点 |
|----|------|
| DashScope 客户端 | `litellm/llms/dashscope/audio_asr/` |
| 异步路由 | `litellm/proxy/asr_file_endpoints/` → `POST/GET /v1/audio/asr/file…` |
| 任务持久化 | `LiteLLM_ASRFileJobs`（PG）+ 内存兜底 |
| SUCCEEDED 入账 | `spend.py` → SpendLogs + key spend |
| 价格条目 | `model_prices_and_context_window.json`：`asr-file` / `dashscope/paraformer-v2` |
| model_list | `deploy/skportal/config.yaml` 含 `asr-file` |
| 生产挂载 | `deploy/skportal/patch-asr-into-site-packages.sh`（拷入 site-packages + 路由白名单）；`WorkingDirectory=deploy/skportal` |
| 会议 Key 手册 | `docs/asr-file-ops.md` |

### 7.3 生产验收（2026-11-30）

| 项 | 结果 |
|----|------|
| Virtual Key 无 `DASHSCOPE_*` | PASS（`models: [asr-file]`） |
| 样例 URL 提交/查询 | PASS → `SUCCEEDED`，正文「欢迎您使用阿里云。」 |
| 时长 + spend | PASS（`duration_ms=1698`，SpendLogs 有入账） |
| 会议长期 Key | 按 asr-file-ops 实建；冒烟 Key 仅验证用 |

### 7.4 本阶段不做

- FunASR / 内网切换 / 多上游路由（**暂不考虑**）；
- litellm 内嵌 GPU ASR；
- 会议纪要 LLM 逻辑进 litellm；
- 实时 ASR SKU 充当会后转写；
- 长会假同步；经网关接收整场会议 multipart。

---

## 8. 验收清单（经网关后）

1. Virtual Key 无 `DASHSCOPE_*` 仍能提交/查转写；  
2. 请求体为 `file_url` + 模型 `asr-file`；返回 `task_id`，查到 `SUCCEEDED` 与 `text`；  
3. 非法 / 超预算 Key 被拒；  
4. Usage 可见 `asr-file` 与时长相关 spend（成功才有）；  
5. 非官方样例会议音频可跑通；正文由调用方自存验证；  
6. 全员缺省 Key **不能**调 `asr-file`；**该用户的会议 VK** 可以；  
7. Usage：单用户会议 Key 可见 spend，且全局按 `asr-file` 可汇总。

---

## 9. 修订记录

| 版本 | 日期 | 说明 |
|------|------|------|
| **v0.4.1** | 2026-12-01 | 会议 VK 预算钉死：**¥9/月≈30h** → LiteLLM **`$1.20/30d`**；对齐小T §11.10 H1–H9 |
| **v0.4.0** | 2026-12-01 | **§5.2 / §6**：每人会议专用 VK；按人账 + 按 `asr-file` 总账；废弃长期共享服务 Key；交叉小T §9.1/§11.10；ops 同步 |
| **v0.1.0** | 2026-11-30 | 初版：进网关定位；paraformer 首发；协议缝；Key 与直连冒烟 |
| **v0.2.0** | 2026-11-30 | **实现硬建议 H1–H9 入宪**；对外 `asr-file` + 异步 + `file_url`；套餐默认不放行；**FunASR 切换本期明确不做** |
| **v0.2.1** | 2026-11-30 | 密钥运维闭环：`fill-secrets` / `litellm.env.example` 补 `DASHSCOPE_API_KEY` 与无空格纪律；与本共识 §5 交叉引用 |
| **v0.3.0** | 2026-11-30 | 落地 asr-file 异步 API、job store、spend、价格与 config；ops 白名单文档 |
| **v0.3.1** | 2026-11-30 | 生产经网关冒烟通过；SpendLogs Json 字段串化修复；site-packages 补丁部署；共识 §7.3 验收收口 |
