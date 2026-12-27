# 账号矩阵工作台 · Account Matrix Studio

一套面向鞋服与电商团队的 **商业短视频自动做片、画面验货、防重排期与多平台矩阵定时发布** 一体化工作台。

> **零门槛直接体验**：双击打开 [`demo/index.html`](./demo/index.html)（或开启 GitHub Pages 访问根目录），无需安装后端与环境即可完整体验 4 大频道交互、影院暗黑 / 暖白极简双主题切换与离线样片预览。

## 全链路闭环架构

```mermaid
flowchart LR
  A["1. 产品真鞋图库<br/>多配色轮换选品"] --> B["2. 多账号出片通道池<br/>拥堵自动切号与冷却"]
  B --> C["3. 商业大片与爆款换款<br/>4套高溢价拍法 + 画面逐帧验货"]
  C --> D["4. 每日 09:00 制片 / 17:00 错峰定时<br/>90天防撞去重日历"]
```

## 极简 4 频道界面预览（给人看的商业软件体验）

| 频道 | 核心价值 |
| :--- | :--- |
| **今日作品** | 左右同屏对比「原参考爆款 vs 换款真鞋成品」，同屏预览 `3:4` 与 `4:3` 商业封面大图 |
| **选款出片** | 三步极简工坊：挑一双鞋 → 挑一种高溢价大片拍法 → 一键按 5 步流线生成本组矩阵片 |
| **自动排期** | 每日 `09:00` 做片 → 自动验货 → `17:15` 发抖音 / `17:30` 发小红书，自动避开近 90 天拍过的创意 |
| **矩阵账号** | 抖音、小红书、B 站/视频号与 4 条出片通道绿灯状态一目了然，一键扫码恢复 |

### 实机界面截图

![今日作品 · 暗黑默认](./docs/screenshots/01-today-works-dark-1440.png)

![选款出片 · 三步工坊](./docs/screenshots/02-create-studio-dark-1440.png)

![自动排期 · 防重日历](./docs/screenshots/03-auto-schedule-dark-1440.png)

![矩阵账号 · 绿灯体检](./docs/screenshots/04-matrix-accounts-dark-1440.png)

## 目录结构

- `demo/`：纯静态高保真交互演示站（双击 `demo/index.html` 直接打开）
- `apps/account-matrix-studio/`：统一工作台前端、后端与每日定时防重调度器
- `packages/gflow-account-pool/`：多账号出片通道池引擎（仅附 `accounts.example.json` 脱敏示例配置）
- `skills/`：脱敏后的商业大片视觉配方、爆款换款脚本与转化风控方法论
- `docs/screenshots/`：脱敏界面实拍截图

## 本地运行指南

1. 仅预览界面与交互：直接用浏览器打开 `demo/index.html`。
2. 完整运行本地工作台：
   - 准备 Python 3.11+ 环境并安装 `starlette uvicorn httpx pillow edge-tts numpy soundfile playwright`；
   - 将 `ffmpeg.exe` 放入 `apps/account-matrix-studio/bin/`；
   - 复制 `packages/gflow-account-pool/config/accounts.example.json` 为 `accounts.local.json` 并按需填入自己的通道配置；
   - 在 `apps/account-matrix-studio/` 运行 `python -m hub.server --host 127.0.0.1 --port 8796`。

## 隐私与安全声明

本仓库仅包含脱敏后的代码架构、示例配置与演示样片，不含任何真实账号 Cookie、本地数据库、密钥、个人手机号或真实 IP。
