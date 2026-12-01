# LiteLLM · web-search 服务共识

**用途**：钉死平台经 LiteLLM 对外提供 **Web Search（联网检索）** 的定位、边界、上游选型、对外契约、凭证与计量、与数字员工的分工。  
**版本**：v0.2.4（2026-12-02）  
**状态**：共识已拍 · **平台实现已落地** · 首发上游博查 · 逻辑名不绑厂商 · **经网关冒烟通过** · **月预算 ¥10≈278 次** · **每人独立 VK + 懒创建（skstudio 已落地）+ 不对全员缺省开放** · **§7 正确应用示例已写入** · skfde MCP `search_presales_public` 已挂  
**运维填密**：[skportal-litellm-fill-secrets.md](./skportal-litellm-fill-secrets.md)（含 `BOCHA_API_KEY`）  
**运维白名单**：[web-search-ops.md](./web-search-ops.md)  
**对外 API**：`POST /v1/web-search`  
**对照**：[litellm-skstudio集成共识.md](./litellm-skstudio集成共识.md)（身份 / Virtual Key / 计量总册）  
**对照（同类能力）**：[litellm-asr服务共识.md](./litellm-asr服务共识.md)（ASR 进网关的分工样板）  
**关联（业务用法）**：[skfde-售前共识.md](../../skfde/docs/skfde-售前共识.md)（项目背景 / 项目级开关）· [skfde-数字员工共识.md](../../skfde/docs/skfde-数字员工共识.md)（host 零业务词）  
**仓**：`sklitellm` / 本地目录 `litellm` → `docs/`

**本阶段明确不谈**：自建爬虫索引、SearXNG 私有化、Anthropic/OpenAI **模型内置** web_search 当平台主路径、按敏感度多上游智能路由——可后置，不进本期排期。

---

## 0. 一句话

> **web-search** 是 LiteLLM 网关上的一类可计量调用：业务与数字员工只持 **skstudio Virtual Key**；博查等上游 Key 只住网关。对外逻辑名固定 **`web-search`**（不写死 bocha）；计次入账、套餐/预算闸与 LLM/ASR 同一套。业务语义（项目级开关、写进项目背景、引用落库）留在 **tenant MCP / 员工手册**，网关不解析。

---

## 1. 为什么 web-search 要进 LiteLLM

绝大多数数字员工都可能要联网查公开信息（客户背景、竞品新闻、政策条文…），且都要 **预算与计费**。这与 ASR 同属「跨产品、可计量、上游可换」的平台能力，不应散落在各 bot 直连厂商。

| 诉求 | 不经网关（租户/MCP 直持 Bocha Key） | 经 LiteLLM |
|------|--------------------------------------|------------|
| 上游 Key | 每产品/每环境各持一份，难轮换 | **唯一落点** `/etc/litellm/litellm.env` |
| 支出 / 预算 | 另记一本账，难与 LLM/ASR 对齐 | Virtual Key 预算、spend、按逻辑名统计同一套 |
| 换上游 | MCP/多处改代码与密钥 | 逻辑名不变，网关改映射 |
| 审计 | 分散 | 与现有调用流水同体系 |
| host / 员工 | 易把厂商细节写进种子 | host 零业务；员工只知「可调 web-search」 |

**红线**（与 LLM / ASR 一致）：

- `BOCHA_API_KEY`（及日后其它搜索上游 Key）**永不**下发浏览器、永不进 skagent 用户票据、永不进 git；
- 数字员工 / skfde / skdev 只使用 **Virtual Key** → `https://skportal.shukun.net/litellm`（或现行 litellm 入口）；
- **不**把 Anthropic/OpenAI 模型内置 `web_search` 当作平台主供给——难做统一预算、难跨模型、难项目级关断。

---

## 2. 生态位与调用链

```
数字员工（小坤 / 小M / …）或 tenant 服务
    → MCP 或业务 API（Virtual Key；可先查项目级开关）
    → LiteLLM（鉴权 · 白名单 · 计量 · 上游适配）
    → 搜索上游（首发：博查 Web Search）
    → 结构化结果（标题 / URL / 摘要 / 站点 / 时间…）
    → 员工整理引用 →（若写入业务真源）必批工具入库
```

| 层 | 职责 | 不负责 |
|----|------|--------|
| **LiteLLM** | `web-search` 门面、上游适配、Key、预算、spend、归一响应 | 项目级开关、写 engagement 背景、UI、引用入库策略 |
| **tenant MCP（skfde…）** | 业务工具面：是否允许本单搜索、组 query 纪律、整理引用、写入项目背景等 | 持有云 Key、自建按人预算账本 |
| **数字员工种子** | allow/deny、手册「何时搜 / 怎引用」、approve 写工具 | 厂商 API 细节、计费公式 |
| **skagent host** | 透传工具与批准链 | 认识「博查」或「售前」业务词 |

与 ASR 对照：ASR 的「会议流水线」≈ 此处「项目背景补全」——都在 tenant/员工侧；平台只供给可计量的检索调用。

---

## 3. 实现硬建议（已拍 · 2026-12-02）

| # | 议题 | 硬建议 | 为什么 |
|---|------|--------|--------|
| **H1** | 逻辑名 | 对外固定 **`web-search`**；上游映射可换（首发 bocha） | 调用方与种子不绑厂商；换 Tavily 等不改员工契约 |
| **H2** | 交互 | **同步请求/响应** 为第一契约（单次检索秒级）；不做 ASR 式长任务 | 搜索非长音频；简化实现与 UX |
| **H3** | 套餐 / 发放 | **不进全员缺省 tier0**；**不对所有用户默认开放**；仅持有 web-search 专用 VK 者可调 | 按次计费，防 Playground 与闲聊刷量 |
| **H4** | 计量 | **每次成功检索计 1 次**（或按上游计费单元归一后入账）；上游 4xx/5xx / 鉴权失败 **不计** | 对齐「成功才耗用量」；与 Bocha 按次价易对账 |
| **H5** | 调用面 | 员工经 **MCP → LiteLLM**（或 tenant 服务代持 VK 调网关）；进程内 Key；agent 不碰 `BOCHA_*` | 凭证纪律与 ASR H8 一致 |
| **H6** | 业务开关 | **项目级 / 场景级开关在 tenant**（如售前 engagement）；关则 MCP 拒调，不打到网关 | 敏感单可关；平台不解析 engagement |
| **H7** | Query 纪律 | 手册+工具约束：**禁止**把用户上传正文、内部需求原文拼进搜索词；只用客户公开名/公开线索 | 降泄露面；与售前共识一致 |
| **H8** | 写入 | 搜索结果 **不自动盖**业务真源；写入项目背景等须走既有 **必批写工具** | 人审引用；防幻觉静默入库 |
| **H9** | 存储 | litellm **不**长期存网页正文；只留计量元数据（key/模型/次数/耗时/状态）；内容由调用方自持 | 网关不是内容库 |
| **H10** | 内置模型搜索 | 平台主路径 **不用** Claude/OpenAI 内置 web_search；需要时仅作后置实验 | 统一预算与跨模型供给 |

**路由形态（落实 H1/H2）**：**已选**独立同步路由 `POST /v1/web-search`（另挂 `/web-search`）；**对外逻辑名不得含 bocha**。响应含：`results[]`（title、url、snippet、summary/site/published_at 若有）+ `usage.queries` + `cost`；`provider` 仅在 `debug_provider=true` 时返回。

---

## 4. 上游：首发博查（可换）

### 4.1 选型（已拍）

| 维度 | 结论 |
|------|------|
| **首发** | [博查 Bocha](https://open.bochaai.com/) Web Search API |
| **为什么** | 国内直连稳、中文网页（医院/新闻/招标）适合售前客户背景；面向 AI 的结构化摘要；有按次价 |
| **备用（后置）** | Tavily 等海外 Agent 搜索；经同一逻辑名切换 |
| **非目标** | Google CSE 直连（国内可达性差）、自建全网爬虫 |

### 4.2 协议要点（博查 · 实现参考）

| 项 | 规格 |
|----|------|
| 文档 | [快速开始](https://docs.bocha.cn/guides/quickstart) · [Web Search](https://docs.bocha.cn/api/web-search) |
| Endpoint | `POST https://api.bocha.cn/v1/web-search`（以实现与官方最新域名为准） |
| 鉴权 | `Authorization: Bearer {BOCHA_API_KEY}` |
| 常用体 | `query`（必填）· `count` · `freshness` · `summary` |
| 结果 | `webPages.value[]`：name / url / summary·snippet / siteName / datePublished… |

官方 MCP（`BochaAI/bocha-search-mcp` / SSE）**仅适合本机试用**；生产 **不得**让浏览器或员工桌面直持 Bocha Key——须经本共识门面。

### 4.3 为何不能「只配 model_list 完事」

须在 sklitellm 增加 **搜索上游 provider + 路由/适配 + 成功计次 spend**，并注册逻辑名 `web-search`。Key 已在 env **不等于** 经网关可用（同 ASR 教训）。

---

## 5. 凭证与配置

### 5.1 上游 Key

| 项 | 规格 |
|----|------|
| 变量名 | `BOCHA_API_KEY`（首发；日后可增 `TAVILY_API_KEY` 等） |
| 生产 | `/etc/litellm/litellm.env`（权限纪律同 ASR） |
| 本机 | `litellm/.env`（勿提交） |
| config | `os.environ/BOCHA_API_KEY`，禁止明文进 git |
| 格式 | **必须** `KEY=value`（`=` 两侧无空格） |
| 运维 | fill-secrets · env.example · [web-search-ops.md](./web-search-ops.md) |

### 5.2 业务侧 Key（已拍 · 与 ASR 同构）

skstudio 凭证 API → Virtual Key → 只打 `https://skportal.shukun.net/litellm`。  
`web-search` **不**进全员缺省套餐（H3），**也不**因登录工作台就自动人人可用。

| 裁决 | 说明 |
| ---- | ---- |
| **每人一把 web-search 专用 VK** | **独立于**日常 `tier0`；**懒创建**（首次按 purpose 取凭证时建）；策略 **`web_search`**（skstudio），purpose **`web-search`** |
| **不对全员缺省开放** | 无该 purpose VK / 未授权岗 → 调网关被拒；Playground 与闲聊路径默认不可搜 |
| **白名单** | Key.`models` 仅含逻辑名 **`web-search`**（可按岗再加固定便宜 chat，**不**回灌进 tier0） |
| **月预算** | 对内 **¥10 ≈ 278 次**（÷¥0.036）；网关 **`max_budget=1.40`（USD）/ `budget_duration=30d`** |
| **调用面** | 数字员工 / tenant MCP（或业务服务代持 VK）；浏览器永不持 Key |
| **闸** | Key.`models` + 调用纪律；**不认** bot_id |
| **tenant 开关** | 另加项目/场景开关（H6）；双闸：无额度或业务关 → 都不可搜 |
| **禁止** | 把 `web-search` 写进全员缺省 models；用共享长期服务 Key 洗额度 |

单价口径：博查目录价 ¥0.036/次 → 网关 `$0.005`/次；¥10 ÷ 0.036 ≈ 278；`$1.40` ÷ 0.005 = 280（略留余量）。对标 ASR：`meeting_asr` / `meeting-asr`。运维：[web-search-ops.md](./web-search-ops.md)。

---

## 6. 计量

| 项 | 口径 |
|----|------|
| 维度 | **成功检索次数**（H4）；若上游按「资源包次数」计费，网关按次与之对齐 |
| 入账时机 | 上游返回成功且网关向调用方交付结果后 |
| **按人** | 每人 web-search VK / `user_id` Usage（该 Key 的 spend） |
| **按服务** | Usage / SpendLogs 按逻辑名 **`web-search`** 汇总 = 联网检索整体花费 |
| 展示 | LiteLLM Admin：用户维 + 模型（逻辑名）维双可见 |
| 失败 | 上游错误、超时、鉴权失败、业务未调用成功 → **不计次** |
| 预算 | 每人 web-search VK：`$1.40` / 30d（对内 ¥10≈278 次）；超限 429；与 tier0 隔离；禁止轮换洗额度 |
| 持久化 | 以 SpendLogs / 现有计量体系为准；不必存搜索正文 |

---

## 7. 正确应用示例（给后续接入方）

> 本节是 **怎么用** 的样板。平台只卖可计量检索；业务语义一律在 tenant / 员工侧。对标 ASR：网关提供 `asr-file`，会议流水线在 skfde / 小T。

### 7.1 对 / 错

| | 正确 | 错误 |
|--|------|------|
| Key | skstudio **每人** `purpose=web-search` VK（懒创建） | 把 `BOCHA_API_KEY` 放进 MCP / bot 种子 / 浏览器；或共用一把长期 Key |
| 套餐 | 独立 VK，`models: ["web-search"]` | 写进全员 **tier0**，默认人人可搜 |
| 调用 | tenant **MCP（或业务服务）** 持 VK → `POST /v1/web-search` | agent / 桌面直连博查；或用官方 Bocha MCP 上生产 |
| 逻辑名 | 请求 `model: "web-search"` | 写死 `bocha` / 厂商域名当契约 |
| 业务闸 | MCP 先查项目/场景开关，关则短拒 | 网关解析 engagement / bot_id |
| 写入 | 搜索结果草稿 + **必批**写工具 | 静默盖项目背景真源 |

### 7.2 调用链（skfde 售前 · 示意）

```
数字员工（小坤）
  → skfde MCP 工具（如「搜客户公开信息」）
       ① 读 engagement：Web search 开关？关 → 直接拒，不计费
       ② 组 query：只用公开客户名/公开线索（禁止粘贴上传正文）
       ③ 取 VK：skstudio credentials?purpose=web-search（懒创建）
       ④ POST https://skportal.shukun.net/litellm/v1/web-search
       ⑤ 整理 title/url/摘要 → 带引用草稿
       ⑥ 若写入项目背景 → 既有必批写工具（人审）
  → LiteLLM（鉴权 · 白名单 · 计次 · 调博查）
```

其它 tenant（营销等）同构：**换 MCP 工具名与写入目标，不换网关契约**。

### 7.3 网关请求 / 响应（契约示例）

```bash
# 服务端持「该用户」的 web-search VK（勿用 Master / tier0）
curl -sS -X POST "https://skportal.shukun.net/litellm/v1/web-search" \
  -H "Authorization: Bearer $WEB_SEARCH_VK" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "web-search",
    "query": "北京大学第三医院",
    "count": 5,
    "summary": true
  }'
```

成功响应形状（字段以实现为准，逻辑名与列表语义稳定）：

```json
{
  "object": "web_search",
  "model": "web-search",
  "query": "北京大学第三医院",
  "results": [
    {
      "title": "…",
      "url": "https://…",
      "snippet": "…",
      "summary": "…",
      "site": "…",
      "published_at": "…"
    }
  ],
  "usage": { "queries": 1 },
  "cost": { "total_cost": 0.005 }
}
```

MCP 工具对外可把 `results` 收成「带引用的短摘要」；**不要**把 `provider` / 博查细节写进员工话术（调试才开 `debug_provider`）。

### 7.4 凭证（目标态 · 对标会议 ASR）

| 步骤 | 做法 |
|------|------|
| 懒创建 | `GET /api/v1/llm/credentials?purpose=web-search`（工作台 JWT）→ 策略 `web_search` |
| 服务代持 | `GET .../service/web-search-credentials?sub=`（对标 meeting）；**只**发 web-search Key |
| 手工救急 | 见 [web-search-ops.md](./web-search-ops.md)；生产真源仍是懒创建 |

### 7.5 场景边界（售前等）

| 场景 | 平台（web-search） | 员工 / tenant |
|------|-------------------|---------------|
| 小坤补「客户背景」 | 执行检索、扣预算 | 项目级开关；组公开 query；带引用草稿；`update_presales_brief` 必批写入 |
| 小M 查公开行业新闻 | 同上 | 手册约束；是否允许写材料库由营销工具面决定 |
| 关闭某敏感售前单搜索 | 无感知 | engagement 开关 → MCP 直接拒 |

售前字段与 UI 口径仍以 [`skfde-售前共识.md`](../../skfde/docs/skfde-售前共识.md) 为准；本档不重复业务字段表。运维白名单与冒烟：[web-search-ops.md](./web-search-ops.md)。

---

## 8. 落地状态与缺口

### 8.1 已完成

| 项 | 证据 |
|----|------|
| 能力进 LiteLLM 的定位与分工 | §0–§2 |
| 硬建议 H1–H10 | §3 |
| 首发上游博查、逻辑名 `web-search` | §4 |
| Bocha 客户端 + 归一 | `litellm/llms/bocha/web_search/` |
| 同步路由 + models 白名单 | `litellm/proxy/web_search_endpoints/` → `POST /v1/web-search` |
| 成功计次 spend | `spend.py` / `cost.py`；价格 `web-search` · `bocha/web-search` |
| config / env.example / fill-secrets / ops | `deploy/skportal/config.yaml` · [web-search-ops.md](./web-search-ops.md) |
| 生产挂载补丁 | `deploy/skportal/patch-web-search-into-site-packages.sh`（`publish.sh` 已串） |
| 单元测试 | `tests/unit/proxy/web_search/`（5 绿） |
| 业务侧博查 API Key | 已写入生产 `/etc/litellm/litellm.env` |
| 经网关冒烟 | PASS：`models:[web-search]` VK → 3 条结果含 title/url/snippet/summary/site/published_at，`cost=0.005` |

### 8.2 未做（实现缺口）

| 项 | 说明 |
|----|------|
| Usage Admin 按 `web-search` 人眼复核 | 冒烟已入 spend；Admin UI 抽查可后置 |
| skstudio `web_search` 策略 + `purpose=web-search` 懒创建 | **已落地**：`llm_web_search.py` + `service/web-search-credentials` |
| skfde MCP 调网关 + 项目级开关 | 售前/小坤实现批 |

### 8.3 本阶段不做

- 自建搜索引擎 / 全网爬虫；  
- 以模型内置 web_search 替代本门面；  
- litellm 内长期存网页正文或「搜索会话库」；  
- host 侧特判某个 bot 的搜索策略；  
- 把博查注册进上游 LiteLLM `SearchProviders` 枚举（本期用独立路由，与 asr-file 同构）。

---

## 9. 验收清单（经网关后）

1. Virtual Key **无** `BOCHA_*` 仍能调通 `web-search`；  
2. 请求使用逻辑名 **`web-search`**；响应含可用的 title/url/摘要列表；  
3. 非法 / 超预算 Key 被拒；全员缺省 tier0 **不能**调；  
4. 成功调用 Usage 可见 `web-search` 计次 spend；失败不计；  
5. 换环境变量指向的上游实现时，调用方契约（逻辑名）不变；  
6. 员工路径：MCP → 网关；进程与仓库中无博查 Key；  
7. 业务关开关时，不产生成功计次（MCP 拒或等价短拒）。

---

## 10. 修订记录

| 版本 | 日期 | 说明 |
|------|------|------|
| **v0.2.4** | 2026-12-02 | skstudio `web_search` 懒创建 + `service/web-search-credentials` 落地；skfde MCP 挂载交叉 |
| v0.2.3 | 2026-12-02 | §7 正确应用示例：对/错表、MCP→网关调用链、请求/响应契约、凭证对标 ASR |
| v0.2.2 | 2026-12-02 | §5.2 / H3 钉死：每人独立 web-search VK、懒创建、purpose=`web-search` / 策略=`web_search`、不对全员缺省开放；ops 同步 |
| v0.2.1 | 2026-12-02 | §5.2 / §6 月预算已拍：对内 ¥10≈278 次；网关 `max_budget=1.40` / 30d；ops 同步 |
| v0.2.0 | 2026-12-02 | 平台实现：`POST /v1/web-search`、Bocha 客户端、spend、config/补丁/ops/fill-secrets；单测绿；skportal 发版+VK 冒烟 PASS |
| v0.1.0 | 2026-12-02 | 初版：web-search 进 LiteLLM；与 ASR 同构分工；逻辑名不绑 bocha；首发博查；H1–H10；预算数字待拍 |
