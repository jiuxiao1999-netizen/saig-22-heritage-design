# 墨以 · 老街文创图案设计助手

SAIG #22 · T04 文化创意与内容 · 江岸区墨以文化 · v1.1.1

选择一条街和一套颜色，比较三个设计方向。选中图案即可预览明信片、帆布袋和冰箱贴，核对出血线和尺寸，下载对应印刷稿。历史方案和素材表保存在本机 SQLite。预置九张精选图，无需联网。实时模式会向配置的图像服务发送主题、风貌说明或选定图案，勿输入敏感信息。

## 在线生图

服务器通过受保护的环境变量注入 `GEMINI_API_KEY`，设置 `DEMO_FALLBACK=0`。网关地址由 `GEMINI_BASE_URL` 指定，默认使用 `https://gapi.wcy0926lzy.com`。模型由 `GEMINI_IMAGE_MODEL` 指定，默认使用 `gemini-nano-banana-3`。点击生成会并行请求三张，进入实物效果时每个图案与产品组合首次请求一张，缓存保存在项目数据目录。外部请求超时 45 秒，网络异常、5xx 或空图时延迟 1.5 秒重试一次，按客户端 IP 每分钟 30 次、全站滚动 24 小时 300 次。失败时保留本地预览。AI 实物效果是模拟照片，印刷文件独立生成，300 DPI 输出包含重采样。

## 本机启动

准备 Python 3.12、uv 及中文字体。macOS 使用系统中文字体。Linux 可安装 `fonts-noto-cjk`，并确认 `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc` 可读。命令均在解压后的项目根目录执行。

已有 Python 和 uv 离线缓存时，运行 `sh scripts/start.sh`。第一次使用且缓存为空时，先在可联网的准备环境完成依赖安装。

```sh
uv venv backend/.venv --python python3.12
uv pip install --python backend/.venv/bin/python -r requirements.txt
sh scripts/start.sh
```

打开 `http://127.0.0.1:8762`，确认右上角为“离线精选引擎”或“Nano Banana 3 · 实时生图就绪”。用 Ctrl+C 停止。启动脚本默认设置 `DEMO_FALLBACK=1`。断开外网可以演示，本地后端仍需运行。默认数据库为 `data/heritage.sqlite3`，重启后保留。切换数据目录用 `HERITAGE_DATA_DIR`。请保留旧目录，勿将现场数据混入交付包。

## 使用路径

1. 在文创工坊选黎黄陂路、巴公房子或江汉关。手机轻触“创作参数”展开。自定义主题可填“咸安坊”，选色盘、写风貌说明后生成。
2. 对比版画建筑线描、几何纹样拼贴、现代色块插画。点图选中方案，在“印前打样”切换产品。用“显示辅助线”检查出血和留白，切回纯净稿或查看实物效果。下载的打样 PNG 不含辅助线。
3. 每个方案的 ZIP 含三份 PDF、三张 PNG 和 CSV、Markdown、PDF 三种素材表。图案 SVG（AI 作品内嵌栅格图） 也可按 `GET /api/v1/patterns/{pattern_id}/artwork.svg` 获取。素材来源表可补登出处并查看最近的合规审计。
4. 历史方案库按项目重开工坊或素材表。深色偏好只保存在当前浏览器。预置街区依据公开史料提炼，自定义主题依关键词组合街景意象，商用前须由设计师核对原貌与权属。

|产品|成品 mm|单边出血 mm|含出血 mm|安全区 mm|300 DPI px|
|---|---|---|---|---|---|
|明信片|148 × 100|3|154 × 106|5|1819 × 1252|
|帆布袋|320 × 360|5|330 × 370|15|3898 × 4370|
|冰箱贴|70 × 50|3|76 × 56|4|898 × 661|

红色外框为出血边，青线为成品边，安全区从成品边向内量到绿虚线。PDF 的 MediaBox 留有印刷标记空间，BleedBox 和 TrimBox 分别对应含出血与成品尺寸。PDF 嵌入 300 DPI RGB 图案，另绘矢量裁切标、套准标及色标。印厂需根据设备与介质确认色彩配置、材质与工艺。实物图为屏幕模拟。

## 技术与云端部署

前端为 HTML、CSS、原生 ES 模块和内联 SVG，后端为 FastAPI、Uvicorn、SQLite、Pillow 与 resvg_py。浏览器通过同源 `/api/v1` 通信。项目、图案、产品规格、素材、审计分表保存，导出文件按需生成。

- Linux 主机按本机步骤准备解释器、字体和依赖。使用独立低权限账户，在项目根目录启动 `HERITAGE_DATA_DIR=/var/lib/heritage PORT=8762 sh scripts/start.sh`，先给该账户准备可写的持久化数据目录。
- 由进程管理器托管单实例，反向代理将 HTTPS 站点根路径转发到 `127.0.0.1:8762`。保留查询参数、文件下载头，长耗时 ZIP 请求预留充足超时。若独立托管静态资源，将 `frontend/` 设为站点根目录，反代 `/api/v1/`。
- 用 `GET /api/v1/health` 查看 `db_ready` 和项目数。在网关限制访问、写请求频率和下载并发。当前项目为共享演示库，未提供账户隔离。请只录入公开演示内容，备份 SQLite 后再升级。

## 验收与打包

另开终端，使用独立的空白演练目录启动服务，保留原演示数据。

```sh
backend/.venv/bin/python -m pytest -q tests
HERITAGE_DATA_DIR=./data-e2e PORT=8763 sh scripts/start.sh
```

验收需要 Node.js 22+、playwright-core 和可用的 Chromium 或 Chrome。脚本自动查找本项目与同级项目已安装的 playwright-core，可通过 `CHROME_BIN` 指定浏览器。无缓存时可预先在项目根目录运行 `npm install --no-save --package-lock=false playwright-core` 并安装浏览器。

```sh
node scripts/e2e_verify.mjs
node scripts/build_pdf.mjs
sh scripts/package_release.sh
```

默认验收地址为 `http://127.0.0.1:8763`。可用 `E2E_URL` 指定已获准写入的测试站点，例如 `https://craft.wcy0926lzy.com`。验收会在目标库新增项目、素材和拦截审计，使用虚构演示内容。六张基础图默认写入 `deliverables/screenshots/`。打包前确保生成了一页 A4 说明、六张基础截图和三张实物截图。脚本只收明确列出的源码、测试、文档和交付物，扫描个人路径与常见凭据特征，复查 ZIP 清单和校验和。输出为 `deliverables/SAIG_22_HeritageDesign_v1.1.1.zip`。现场讲稿见 `docs/DEMO_SCRIPT_5MIN.md`。

## 素材与 AI 协作

精选图和在线图案由 Google Gemini Nano Banana 3 生成，离线自定义图案由本地程序绘制。以下武汉市政府及商务局公开页面仅为史实参考，未复制网页照片。地址摘自 `backend/seed_data.py`，供离线读者自行查阅。

- 黎黄陂路　`https://sw.wuhan.gov.cn/xwdt/mtbd/202210/t20221004_2052136.shtml`
- 巴公房子　`https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml`
- 江汉关　`https://3g.wuhan.gov.cn/sy/kwh/202401/t20240122_2347703.shtml`

运行时没有加载开源生成模型或模型权重，无对应模型引用。开放源代码组件官方参考包括 `https://github.com/linebender/resvg`、`https://pypi.org/project/resvg-py/`、`https://python-pillow.org/`、`https://fastapi.tiangolo.com/`、`https://playwright.dev/`。页面、脚本和交付 PDF 不加载这些站点。

按开发工作量粗估，AI 辅助约 85%（绘图与后端约 45%、交互与交付约 30%、自动验收约 10%），人工约 15%（命题、取舍和验收判断）。占比为任务拆分估算，未经工时统计。程序生成图案保留可见 AI 胶囊及 PNG 文本元数据、PDF Info。登记与生成请求执行关键词和许可证规则检查，拦截记录可追溯。登记资料的真实性与实物打样效果需人工确认。
