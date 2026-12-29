# 部署到腾讯云开发 CloudBase（跨设备访问 + 同步）

把项目发布成网址，任何手机/电脑打开都能刷词；错题本和学习统计通过「配对码」跨设备自动同步。

> 本环境已经配好并部署完成，正常使用**不需要**再跑下面的一次性步骤，只需要「更新词库后重新部署」即可。

## 已部署地址（当前环境 `vocabulary-d6g4okqrccec5ba07`）

| 资源 | 地址 |
|---|---|
| 网页（静态托管） | https://vocabulary-d6g4okqrccec5ba07-1498137423.tcloudbaseapp.com/ |
| 同步后端（HTTP 云函数） | https://vocabulary-d6g4okqrccec5ba07-1498137423.ap-shanghai.app.tcloudbase.com/sync |

## 文件说明

| 文件/目录 | 作用 |
|---|---|
| `site_template.html` | 页面模板（含同步逻辑） |
| `deploy.py` | 构建 + 部署脚本（`python deploy.py --deploy`） |
| `deploy.bat` | 一键脚本，双击即构建并部署 |
| `deploy_config.json` | 配置：环境 ID + 同步地址 |
| `functions/sync/` | 同步后端：HTTP 云函数，读写 PostgreSQL 的 `public.sync` 表 |
| `dist/` | 构建产物（要上传的静态文件） |

> 旧的 Cloudflare 方案（`cloudflare-optional/`）不再使用，可留可删。

## 更新词库后重新部署（一键）

双击 `deploy.bat`（等价于命令行 `python deploy.py --deploy`）。它会依次：

1. 构建 `dist/index.html`（注入词表 + 同步地址）
2. `tcb fn deploy sync --httpFn --force -e <envId>` 部署 HTTP 云函数
3. `tcb hosting deploy dist -e <envId>` 上传静态站点

改完 `words.json` / `words_jc.json` 后重跑一次即可，云端同步数据不受影响。

## 多设备配对（每对设备只需做一次）

1. 第一台设备打开网址，页面**底部**点 `☁ XXXX-XXXX · …` 展开面板。
2. 点「**复制配对码**」，发到另一台设备（微信/QQ 都行）。
3. 另一台设备打开网址 → 点底部 `☁` → 输入配对码 → 「**配对**」。

配对后，错题本和学习统计会自动合并同步（并集 / 取较大值），状态显示 `已同步 ✓` 即正常。

## 架构说明（换新环境时才需要重做）

当前后端是 **CloudBase PostgreSQL + HTTP 云函数**：

- 数据存 PostgreSQL 表 `public.sync`（列 `sync_key` / `state` / `updated_at`）。
- `functions/sync/` 是 HTTP 云函数（`scf_bootstrap` 启动 Node，监听 9000），通过
  `@cloudbase/node-sdk` 的 `app.rdb({ database: 'public' })` 读写该表，凭证由环境变量
  `CLOUDBASE_APIKEY` 注入（写在 `cloudbaserc.json` 里）。
- 公开地址由网关 `WEB_SCF` 路由暴露（`.app.tcloudbase.com/sync`），不是旧的
  `.service.tcloudbase.com`（那是事件函数用的，会报 `FUNCTIONS_PARAM_INVALID`）。

一次性准备顺序（换全新环境时）：创建 PG 模式环境 → 建表 → 签发 API Key → 部署函数 →
建 `WEB_SCF` 网关路由 → 放开函数安全规则。

## 常见问题

- **页面没有同步入口 / 显示「本地打开·未启用云端同步」**：说明 `deploy_config.json` 的
  `sync_api` 为空，填上后重新 `deploy.bat`。
- **同步失败（离线？）**：核对 `sync_api` 地址是否与上面「已部署地址」一致。
- **云函数部署报错**：确认 `functions/sync/` 存在且 CLI 已登录；旧版 CLI 若报「未知命令」，
  改用 `tcb functions:deploy sync -e <envId>`。
- **国内速度**：`*.tcloudbaseapp.com` 和 `*.app.tcloudbase.com` 都是国内节点，快且稳。
- **免费额度**：云开发个人体验版对个人刷词（每天几十次同步）绰绰有余。
