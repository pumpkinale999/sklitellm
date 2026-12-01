# asr-file 运维备忘（每人会议 Virtual Key）

依据：[litellm-asr服务共识.md](./litellm-asr服务共识.md) H4 / §5.2 / §6；  
个体：[skfde-小T-数字员工.md](../../skfde/docs/skfde-小T-数字员工.md) §9.1 / §11.10（**H1–H9**）。

## 原则（2026-12-01 已拍）

- **全员缺省套餐（tier0）不要加 `asr-file`**。
- **每人一把会议专用 VK**，**懒创建**（首次开会/整理）；skstudio 保管与轮换。
- **月预算**：对内 **¥9 ≈ 30 小时** asr-file；网关 **`max_budget=1.20`（USD）/ `budget_duration=30d`**。  
  - 换算：现网约 **$0.04/时**（≈¥0.288/时）→ 30h = **$1.20**。  
  - **禁止**把人民币 `9` 填进 `max_budget`（LiteLLM 只认 USD）。
- **白名单**：`asr-file` + 会议成稿固定便宜 chat（与 ASR **同预算桶**）。
- **按人账** + **按 `asr-file` 总账**；浏览器永不持 Key。
- **已取消**共享服务级 `MEETING_LITELLM_KEY`（skfde 不再读此 env）；只发/只用每人会议 VK。

## 运行时领取（目标态 · 已落地）

| 调用方 | 方式 |
| ------ | ---- |
| 用户本人 | `GET /api/v1/llm/credentials?purpose=meeting-asr`（工作台 JWT；懒创建） |
| skfde 后台 | `GET /api/v1/llm/service/meeting-credentials?sub=` 或 `uid=`（`Authorization: Bearer $SKSTUDIO_INTERNAL_SERVICE_TOKEN`；**只**发会议 Key，禁止代取 tier0） |

skfde 环境：`SKSTUDIO_INTERNAL_SERVICE_TOKEN` 与 skstudio 同值。

## 创建某人的会议 Key（Admin / API · 应急手工）

目标态由 skstudio `meeting_asr` 策略懒创建。手工：

```bash
curl -sS -X POST "https://skportal.shukun.net/litellm/key/generate" \
  -H "Authorization: Bearer $LITELLM_MASTER_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "key_alias": "meeting-asr:<uid>",
    "user_id": "<litellm_or_skstudio_user_id>",
    "models": ["asr-file"],
    "max_budget": 1.20,
    "budget_duration": "30d",
    "metadata": {"purpose": "meeting-asr", "skstudio_policy": "meeting", "product_budget_cny": 9, "approx_hours": 30}
  }'
```

（成稿 chat 模型 id 按小T §11.6 固定名追加进 `models`，勿用 `*`。）

## 调用（服务端持用户会议 Key）

```bash
curl -sS -X POST "https://skportal.shukun.net/litellm/v1/audio/asr/file" \
  -H "Authorization: Bearer $USER_MEETING_ASR_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"asr-file","file_url":"https://dashscope.oss-cn-beijing.aliyuncs.com/audios/welcome.mp3"}'

curl -sS "https://skportal.shukun.net/litellm/v1/audio/asr/file/tasks/<id>" \
  -H "Authorization: Bearer $USER_MEETING_ASR_KEY"
```

## 计量怎么看

| 问题 | 去哪看 |
| ---- | ------ |
| 某人会议（含转写）花了多少 | 该用户会议 Key / user Usage（桶上限 $1.20/30d） |
| asr-file 整体花了多少 | Usage 按模型 `asr-file` |

## 环境（上游）

生产 `/etc/litellm/litellm.env` 须含 `DASHSCOPE_API_KEY=...`（无空格）。见 [skportal-litellm-fill-secrets.md](./skportal-litellm-fill-secrets.md)。

## 部署补丁（skportal）

PyPI 安装后执行 `deploy/skportal/patch-asr-into-site-packages.sh /opt/litellm`。systemd `WorkingDirectory` 须为 `deploy/skportal`。

## 冒烟

2026-11-30：VK + 样例 URL → `SUCCEEDED` + spend。  
2026-12-01：生产记账真源 = **按人会议 VK（$1.20/30d）**；共享 Key 不得当长期真源。
