# web-search 运维备忘（每人独立 Virtual Key）

依据：[litellm-web-search服务共识.md](./litellm-web-search服务共识.md) H3 / §5.2 / §6 / **§7 正确应用示例**；  
填密：[skportal-litellm-fill-secrets.md](./skportal-litellm-fill-secrets.md)

业务侧怎么包 MCP、对/错接法、响应形状：**先读共识 §7**，本页只做运维白名单与冒烟。

## 原则

- **全员缺省套餐（tier0）不要加 `web-search`**；**不对所有用户默认开放**。
- **每人一把** web-search 专用 VK；与日常 `tier0` **分开**；目标态由 skstudio 策略 **`web_search`** 按 purpose **`web-search`** **懒创建**（对标 `meeting_asr`）。
- **月预算**：对内 **¥10 ≈ 278 次**；网关 **`max_budget=1.40`（USD）/ `budget_duration=30d`**。
- **白名单**：`models: ["web-search"]`（可按岗再加固定便宜 chat，**不**回灌 tier0）。
- **按人账** + Usage 按模型 `web-search` 汇总；浏览器永不持 `BOCHA_*`。

## 凭证 API（目标态 · 已落地）

| 调用方 | 方式 |
|--------|------|
| 用户本人 | `GET /api/v1/llm/credentials?purpose=web-search`（工作台 JWT；懒创建） |
| 服务代持 | `GET /api/v1/llm/service/web-search-credentials?sub=`（或 `uid=`）；**只**发 web-search Key |

生产发放以懒创建为准；下方手工 Key 仅救急冒烟，勿依赖共享长期 Key。

## 手工建 Key（Master · 仅冒烟/救急）

```bash
curl -sS -X POST "https://skportal.shukun.net/litellm/key/generate" \
  -H "Authorization: Bearer $LITELLM_MASTER_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "key_alias": "web-search:<uid>",
    "models": ["web-search"],
    "max_budget": 1.40,
    "budget_duration": "30d",
    "metadata": {
      "purpose": "web-search",
      "skstudio_policy": "web_search",
      "product_budget_cny": 10,
      "approx_queries": 278
    }
  }'
```

## 冒烟

```bash
curl -sS -X POST "https://skportal.shukun.net/litellm/v1/web-search" \
  -H "Authorization: Bearer $WEB_SEARCH_VK" \
  -H "Content-Type: application/json" \
  -d '{"model":"web-search","query":"北京大学第三医院","count":3,"summary":true}'
```

期望：`object=web_search`，`results[]` 含 title/url/snippet（及 summary/site/published_at 若有）；Usage 可见 `web-search` spend。

| 查什么 | 怎么查 |
|--------|--------|
| 某人搜了多少 | 该用户 web-search Key 的 spend |
| web-search 整体花了多少 | Usage 按模型 `web-search` |

失败不计次：上游 4xx/5xx / 鉴权失败 → 502，无成功 spend。  
无白名单 / tier0 Key → 403。

## 上游 Key

生产 `/etc/litellm/litellm.env` 须含 `BOCHA_API_KEY=...`（无空格）。可选 `BOCHA_API_BASE=https://api.bocha.cn`。

## 部署

PyPI 安装后执行：

```bash
deploy/skportal/patch-asr-into-site-packages.sh /opt/litellm
deploy/skportal/patch-web-search-into-site-packages.sh /opt/litellm
```

`publish.sh` 已串入。systemd `WorkingDirectory` 须为 `deploy/skportal`。
