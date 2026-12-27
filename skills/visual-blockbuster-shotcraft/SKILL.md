---
name: visual-blockbuster-shotcraft
description: >-
  鞋服高溢价商业大片视觉生成 Skill。借鉴 Vincentwei1021/video-shotcraft（Apache-2.0，10 大类 124 张镜头卡与 R/Q/S 审美判例）映画级节奏语法，强制淘汰柏油路/人行道/咖啡馆门口等廉价随手拍场景，固化 4 套实拍极难复刻的高视觉冲击商业大片配方（暗黑亚克力镜面水花爆破、悬浮零重力解构棚拍、暴雨霓虹赛博暗光冲击、高压水珠微距面料压测），含光影/运镜/节拍/Flow 英文提示词模板与物理防畸变约束。
metadata:
  version: 1.0.0
  sources:
    - Vincentwei1021/video-shotcraft (Apache-2.0)
    - ai-shoe-storyboard/skills/video-replica-1to1-skill
---

# 高溢价商业大片视觉生成 Skill（Visual Blockbuster Shotcraft）

本 Skill 专治“AI 生成鞋服图片/视频看上去像马路边随便拍的、商家不愿掏钱买单、千川投流滑走率高”的质感短板。核心理念：**既然用 AI，就要做出传统实拍棚租、高速摄影、悬吊道具与灯光团队花费数千元甚至上万元才拍得出的震撼商业大片，瞬间拉高千川 CTR 与品牌溢价感**。

---

## 一、硬性视觉红线：永久淘汰廉价随手拍场景

> **老板一票否决项（开工前硬校验）**：商家买单的核心心理是“这质感我自己拿手机拍不出来”。任何一眼像楼下随手拍的背景都会直接毁掉客单价与点击率。

| 禁用廉价背景（严禁出现在正向提示词与成片视觉中） | 为什么致命（商业与算法双杀） | 替代策略 |
| :--- | :--- | :--- |
| **普通柏油路 / 城市人行道 / 街边水泥路沿** | 和商家自己穿去楼下拿手机拍的买家秀毫无视觉区隔，千川池子划走率高，老板认为“只值十块钱” | 升级为**高反光黑曜石亚克力镜面台**或**湿润深黑玄武岩霓虹反光舞台** |
| **木质咖啡馆门口 / 杂乱办公走廊 / 居家地板** | 无法体现服饰精纺面料的高级垂感与鞋履工业设计结构，显廉价甚至显假 | 升级为**深邃炭灰无影棚悬浮解构空间**或**极简实验室微距测压台** |
| **无约束纯白底旋转特效 / 廉价泛光贴纸** | 一眼识别为“抽卡工具劣质输出”，触发平台纯 AI 低质拦截，鞋面与走线变形 | 严守 `video-shotcraft` 单主角完整动作弧 + 正拍结构锁死 + 物理光学反馈 |

---

## 二、吸收 `video-shotcraft` 124 张卡架构的镜头语法与审美准则

本 Skill 将 `Vincentwei1021/video-shotcraft`（10 大类 **124 张镜头配方卡**，`gallery/api/library.json`）中的平面与交互动态语法，降维翻译为鞋服商业大片的分镜、运镜、节奏与声音控制规范：

### 1. 精选可复用电影级镜头语法映射（均取自实测 `library.json`）
| 原仓库类别 | 借鉴卡名（真实卡片） | 原型核心机制 | 在鞋服商业大片中的实战映射 |
| :--- | :--- | :--- | :--- |
| **opening (11)** | `spotlight-hero-card`、`magician-card-flourish` | 暗场单束钨丝体积光扫亮主体，弧线推进悬浮定格 | 镜 1 开场：全黑暗场一束冷白轮廓光破暗而出，瞬间点亮鞋身 Swoosh/领口高定走线 |
| **camera (10)** | `crash-zoom-punch`、`space-camera-moves` (`exploded-view`)、`tension-camera-moves` (`bullet-time`)、`graze-face-tour` | 急推撞停（6–11f）、3D 爆炸分解、子弹时间环绕、贴面低飞掠过表面 | **配对 4 大商业大片主运镜**：急推砸水花、零重力 3D 解构、暴雨定格环绕、微距贴面扫过织物纹理 |
| **rhythm (8)** | `beat-cut-moves`、`speed-ramp-freeze`、`panel-grid-moves` | 三连闪硬切特写、变速流转定格圈注、漫画三格劈屏定格 | **镜 4/镜 5 细节举证**：慢动作落地弯折处触发 `speed-ramp-freeze`（定格 1.2s）红圈放大网眼与齿纹 |
| **data (5)** | `before-after-slider-scrub` | 先快甩后慢扫的前后对比分割杆，杆过处新版“显影” | **镜 4 左右打假对比**：左“廉价模糊废片 ❌” vs 右“影棚商业大片 ✅”，分割线扫过显影 |
| **effects (15)** | `fui-hud-moves` (`reticle-lock-on`)、`light-play-moves` | 四角对焦准星咬合锁定目标、单点扫光落定 | **镜 3 锚点工作台演示**：红色/青色 L 形准星锁定鞋楦轮廓与面料织纹，禁止群发廉价全屏闪光 |

### 2. 必须逐片自检的审美判例红线（转化自 `references/aesthetic-rules.md` & `sound-design.md`）
1. **R1/R3 · 主体动作弧与静止呼吸**：开场或高潮物理动作弧给足时间（不低于 2.5–3s），关键对比定格或大字信息落位后**保持至少 0.8–1.0s 稳态可读呼吸**，拒绝流水账匀速幻灯片。
2. **Q3/Q5 · 单主角与稳相机铁律**：一个镜头只聚焦**一只主鞋或一件主装**的单一动作弧（聚光 → 冲击/形变 → 细节展现）。商业大片镜头禁止乱加廉价手持剧烈抖动，只用高速滑轨、轨道环绕或物理慢门升格质感。
3. **Q7 · 物件特写四件套**：侧斜低机位 + 立体体积纵深 + 轨道 `orbit` 环绕 + **反差深色高质感材质背景**（拉丝钛金属 / 黑曜石亚克力 / 深炭无影棚）。
4. **Q11 · 手机小窗可读性与安全区**：按 `1080×1920` 竖屏基准，主钩子花字字高 **`>= 56px`（推荐 `60px` 档）**、辅标字 **`>= 32px`**、对比框描边 **`4px–8px`**，所有文字必须死守 `720×1200` 安全区（顶留 `220px`、底留 `500px`、左右各 `180px`）。
5. **S1/S4 · 电影系声画句式**：采用 **`riser（能量铺垫）→ impact（水花/落地重击）→ sparkle（细节定格余韵）`** 与机械开关/镜头切换 `whoosh`；**严禁使用嘈杂 BGM 盖住口播**（保留干爽人声 + 低频脉冲底噪 `-24dB` 以下），严禁游戏提示音音色。

---

## 三、4 套高溢价商业大片配方库（含 Flow 提示词模板）

> **通用替换约定**：使用前将 `[PRODUCT_ANCHOR_EN]` 替换为工作台识别或确认的具体结构锚点（例如鞋类：`Nike Pegasus 41 low-top road running shoe in Summit White, Wolf Grey, and Black, preserving dual-layer engineered mesh pores, translucent TPU toe overlay, crisp matte-black Swoosh, flat white woven laces, sculpted ReactX foam midsole, and black Waffle rubber outsole`；服装：`tailored matte charcoal wool-blend blazer with crisp notched lapel double stitching, matte horn buttons, and structured shoulder pad seams`）。

---

### 配方 1：暗黑亚克力镜面水花爆破（Obsidian Mirror Splash）

- **动销与 CTR 狙击定位**：专打**抖音前 3 秒截指钩子**与**运动鞋/户外鞋防滑抓地力卖点**。黑底高反光镜面 + 飞溅水花在信息流里的视觉反差极强，实拍需要专业高速摄影棚（1000fps + 闪光灯定格），商家一眼即觉“高成本大片”。
- **参考运镜与节拍（`crash-zoom-punch` + `speed-ramp-freeze`）**：
  - `0.0s–0.8s`：低机位贴近黑镜面快速推近（`fast low-angle dolly-in`），鞋底向镜面俯冲砸下；
  - `0.8s–2.2s`：触水瞬间进入 **1000fps 极慢动作定格**，晶莹透明水花呈冠状向四周放射炸开，镜面映出完整鞋身倒影；
  - `2.2s–3.5s`：镜头沿 20° 弧线微微环绕，锁定前掌网眼透气孔与大底防滑齿纹无变形。
- **灯光与摄影参数**：纯黑高反光亚克力镜面台（`glossy black obsidian acrylic mirror plinth`），顶部冷白硬光勾勒鞋身轮廓（`crisp cool-white rim light`），侧后方冰蓝/琥珀微弱轮廓补光，85mm f/2.8 商业广告棚拍。
- **Flow 英文提示词模板（9:16 视频 / 首图通用）**：
  ```text
  9:16 vertical ultra-high-speed commercial studio product shot, 1000fps slow-motion impact. [PRODUCT_ANCHOR_EN] forcefully landing onto a glossy pure-black obsidian acrylic mirror stage covered by a thin film of crystal-clear water. At the exact millisecond of sole contact, a dramatic crown of translucent liquid water droplets and micro-mist explodes symmetrically outward in crisp frozen-time detail, with sharp mirror reflection beneath the outsole. Dramatic dark luxury studio backdrop (#07090D), crisp cool-white top rim lighting separating every mesh fiber and stitching seam from the darkness, subtle ice-blue edge accent light. Camera executes a smooth low-angle dolly-in followed by a slight 20-degree orbital sweep, razor-sharp 85mm commercial lens focus on forefoot mesh texture and rubber tread lugs, zero distortion, no text, no watermark.
  ```
- **质感防畸变负向约束（Negative Hint）**：
  `blurry mesh, melted rubber outsole, warped logo, deformed shoe shape, plastic specular skin, muddy water, ordinary outdoor pavement, messy street clutter, amateur daylight snapshot, floating text, watermark`

---

### 配方 2：悬浮零重力解构棚拍（Zero-Gravity Exploded Studio）

- **动销与 CTR 狙击定位**：专打**小红书 3:4 首图种草（高赞藏比）**与**复古老爹鞋/多层拼片鞋/立裁西装的中段结构拆解**。用“失重悬浮 + 体积光束”把普通白底图或挂拍图变成大牌发布会级别主视觉，完美展现多层材质、透气孔与精密走线。
- **参考运镜与节拍（`space-camera-moves` / `spotlight-hero-card`）**：
  - `0.0s–1.2s`：深炭灰暗棚中一束斜射体积聚光灯（`volumetric tungsten spotlight`）点亮 25° 倾斜悬浮的主角鞋/服装；
  - `1.2s–3.5s`：相机以柔和弧度 `3D orbit` 绕主角缓缓横移 35°，配合极其克制的微尘光斑飘浮，展现立体鞋楦与服装肩线/领口自然悬垂。
- **灯光与摄影参数**：深炭灰至午夜黑无影棚渐变底（`#0B0E14` to `#1B2230`），单一主聚光 + 柔光箱侧漫射确保材质呈真实哑光/织物本色（严禁出现廉价油亮塑料高光），50mm/85mm 中焦段商业静物质感。
- **Flow 英文提示词模板（支持 3:4 小红书首图 & 9:16 竖屏视频）**：
  ```text
  [ASPECT_RATIO] luxury editorial studio product photography in zero-gravity suspension. [PRODUCT_ANCHOR_EN] floating gracefully at a dynamic 25-degree tilt in mid-air inside a minimalist deep charcoal-slate cyclorama studio (#0B0E14). A refined volumetric beam of soft warm-white spotlight cuts diagonally from top-left, illuminating every authentic fabric weave, breathable mesh pore, double-stitched seam, and sculpted midsole bevel with high-end tactile depth. Subtle floating light dust motes in the light cone, soft natural matte surface shading without artificial plastic gloss. Smooth slow orbital camera drift revealing true 3D silhouette and structural precision, shot on medium-format commercial studio camera, crisp edge-to-edge sharpness, zero text or watermark.
  ```
- **质感防畸变负向约束（Negative Hint）**：
  `flat catalog cutout, harsh shiny plastic sheen, stiff cardboard cloth texture, melted seams, warped eyelets, asymmetrical sole, cheap neon glow spam, flat concrete curb, casual street floor, watermark`

---

### 配方 3：暴雨霓虹 / 赛博暗光高速冲击（Neon Storm Kinetic Impact）

- **动销与 CTR 狙击定位**：专打**千川跑量测款起量期**、**夜跑反光条跑鞋 / 机能风男装外套 / 冲锋衣**。用电影级置景的湿润深黑玄武岩舞台 + 高速斜向雨丝 + 虚化霓虹光轨拉满动态张力，彻底告别白天干巴巴的路边拍摄。
- **参考运镜与节拍（`tension-camera-moves` / `beat-cut-moves`）**：
  - `0.0s–1.5s`：超低机位贴地高速追焦跟拍，深黑湿润石板地面倒映青蓝与琥珀/品红双色赛博光斑，背景呈强烈纵向动态模糊（`kinetic motion blur`）；
  - `1.5s–3.5s`：主体蹬地发力瞬间触发瞬时速度突变（`bullet-time speed ramp`），斜落雨丝在空气中如银针定格，反光条与网面鞋头被冷光清晰锐利锁死。
- **灯光与摄影参数**：人工搭建的电影暗光湿润玄武岩舞台（`wet dark basalt studio floor`，**明确区别于日常街拍柏油马路**），高对比青蓝（Cyan `#0EA5E9`）与暖琥珀（Amber `#F59E0B`）双色逆向轮廓光，35mm 低机位广角贴近营造强透视张力。
- **Flow 英文提示词模板（9:16 动态大片视频）**：
  ```text
  9:16 vertical high-impact cinematic commercial action shot inside a rain-swept dark studio soundstage. Close-up ultra-low-angle tracking shot of [PRODUCT_ANCHOR_EN] in dynamic forward motion across a wet matte-black basalt studio floor reflecting crisp dual-tone cyan and warm amber rim lights. Diagonal fine silver rain streaks slice through the frame under dramatic dark-room backlighting, while high-speed camera motion creates sleek directional light-trail bokeh in the deep background. At the push-off climax, subtle slow-motion speed-ramp freezes the splashing rainwater beads and highlights the exact authentic mesh weave, reflective heel accents, and outsole traction lugs with razor-sharp clarity. Zero plastic texture, high-contrast film color grading, no text or watermark.
  ```
- **质感防畸变负向约束（Negative Hint）**：
  `ordinary daylight street, dry casual sidewalk, messy shopfronts, smeared shoe upper, distorted logo, warped ankle, low-res rain noise, washed-out gray background, text overlay, watermark`

---

### 配方 4：高压水珠 / 微距面料物理压测（Macro Hydrophobic & Fiber Stress Lab）

- **动销与 CTR 狙击定位**：专打**女装挂拍西装/风衣防塑料感保真**、**防泼水户外鞋/透气网面微距实测**、以及**降低商家 40%–65% 货不对板退货率**的核心信任锚点。用实验室微距物理交互证明“材质、走线、垂感与功能”经得起 4K 放大镜审视。
- **参考运镜与节拍（`graze-face-tour` + `before-after-slider-scrub`）**：
  - `0.0s–1.8s`：100mm 微距镜头贴着鞋面网眼或西装驳领走线低飞掠过，45° 硬侧光把每一根精纺纤维绒毛、包边压胶、双车缝线拍成清晰立体“微距地貌”；
  - `1.8s–3.5s`：高压细水柱或脉冲微风轻拂表面——水珠在疏水表面形成饱满圆润的液滴滚落不渗水，或哑光西装袖管随风产生真实柔和自然垂坠折痕（零化纤反光）。
- **灯光与摄影参数**：高定极简浅钛灰 / 深岩灰实验室测试台（`minimalist architectural dark-titanium test bench`），100mm f/4 商业微距定焦镜头，45° 强侧硬光塑形材质肌理。
- **Flow 英文提示词模板（提供面料/鞋面微距双参数适配）**：
  ```text
  [ASPECT_RATIO] extreme 100mm macro commercial laboratory film showcasing material authenticity and physical durability. Ultra-close grazing camera glide skimming across the surface of [PRODUCT_ANCHOR_EN] inside a sleek minimalist dark-titanium lighting studio. Crisp 45-degree directional key light reveals every microscopic woven fiber, neat double-needle stitching thread, breathable knit pore, and natural matte fabric drape with zero synthetic shine. Crystal-clear micro water droplets gently bead up and roll across the textured surface in ultra-crisp slow motion (or subtle controlled airflow creates authentic natural cloth fold ripples), proving real craftsmanship without airbrushed plastic smoothing. Shallow commercial macro depth of field, surgical sharpness on target texture zone, zero text or watermark.
  ```
- **质感防畸变负向约束（Negative Hint）**：
  `over-smoothed airbrushed fabric, glossy vinyl plastic sheen, melted weave texture, stiff flat surface, blurry macro focus, garbled thread lines, messy home table, casual street background, watermark`

---

## 四、大片工程落地与双平台混剪交付自检单

每次生成商业大片素材准备进入成品合成或上传工作台 `ReviewQueue` 时，必须逐项勾选以下 5 条防翻车检查：
1. **廉价场景清零检查**：正向提示词与画面中彻底排除柏油路、人行道、水泥路沿、咖啡馆门口与杂乱街道。
2. **结构保真检查（放大 200% 看边缘）**：对比客户正面高清实拍底图，确认鞋头网眼孔隙、大底齿纹、品牌标识轮廓或服装领口肩线/纽扣数量严格一致，无 AI 融化或错位。
3. **对外双重保密与中文实操展示（红线）**：公域成片与图文**严禁露出任何内部建站系统，且严禁在标题/大字/口播/截图角落出现上游工具与模型名称入口（如 `Flow`、`Google Flow`、`Omni` 等）**；需要体现“实操过程”时，一律使用 **已抹除工具名与账号信息的纯中文提示词实拍截图/推拉动态画面**，最后统一引导 **「想要同款教程私信我」**，锁死私信流量池！
4. **节拍满画幅与安全区**：采用 **10–14.5 秒（`<15s`）爆款复刻节奏**，以满屏 9:16 商业大片为绝对主角，严禁套用上下巨幅黑框加多行小字的 PPT 模版；所有大字严格落在安全区（顶留 `220px`、底留 `440px`），配重低音节拍电子伴奏与转场冲击音效。
5. **大牌演示脱敏提醒**：凡使用知名品牌款型作为公域技术演示时，文案与置顶评论必须明确标明“工作流技术教学演示，商用投放请用自有实拍底图”。
6. **桌面结果视频强制投递规则**：每次视频制作完成后，**必须自动复制到用户桌面 `<USER_HOME>/Desktop\AI发文\<YYYY-MM-DD>\`（当天日期目录）**，且该桌面日期文件夹内**只放最终可发的结果视频（`.mp4`）**，不放多余图片、脚本或说明文档。
7. **全篇连贯真声配音硬规范**：全部教学与解说视频默认一律采用本地离线克隆的**主理人真人声线**（禁止回退微软机械 TTS，消除 AI 感与背词感）。配音必须按**整篇单一连续气口一气呵成全篇覆盖**，适当降缓说话语速（`0.94–0.97`）并保留句尾自然拖音与情绪起伏，**严禁按分镜切片、严禁中间出现 `0.3–0.5` 秒断层空白停顿**；句间空隙通过音频预处理严格控制在 `<=0.22s`，叠加 `3200Hz` 清晰咬字 EQ，确保全篇浑然一体、吐字清晰饱满。
