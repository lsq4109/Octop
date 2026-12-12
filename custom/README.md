# 自定义品牌（custom brands）

一次 GitHub Actions 运行，把 `custom/` 下的**每个品牌**打包成独立的 Web 端 + 桌面客户端，并发布到各自的 Release。品牌完全由文件夹自动发现，**不需要改 workflow**。

## 目录结构

```
custom/
├── generate_assets.py          # 从四张源图派生全套图片（CI 自动运行）
├── README.md                   # 本文件
├── mczl/                       # 品牌文件夹，名字 = 品牌名（网站/客户端名称）
│   ├── source/                 # ← 你只需维护这 4 张源图
│   │   ├── 浅色-横版.png          浅色主题横版 logo（深色图案，用于浅色背景）
│   │   ├── 浅色-竖版.png          浅色主题竖版/方形 logo
│   │   ├── 深色-横版.png          深色主题横版 logo（浅色图案，用于深色背景）
│   │   └── 深色-竖版.png          深色主题竖版/方形 logo
│   ├── brand.json              # 可选：覆盖显示名/前缀/主题色等
│   └── assets/                 # 自动生成，勿手改（20 张）
└── ybk/
    └── ...（同上）
```

## 新增一个品牌

1. 建目录 `custom/<品牌名>/source/`（**文件夹名即品牌名**，如 `mczl`）。
2. 放入四张源图（**文件名必须完全一致**）：
   - `浅色-横版.png` / `深色-横版.png`：横版 logo，分别用于浅色 / 深色主题。
   - `浅色-竖版.png` / `深色-竖版.png`：竖版/方形 logo，作为 icon / 占位图 / loading 的主图。
   - 命名中的「浅色/深色」指**使用它的背景主题**：浅色版是深色图案、深色版是浅色图案。
   - 深色版若带纯黑不透明背景，脚本会自动抠成透明（保留白色图案与原色部分）；透明底图原样使用。
3. （可选）建 `brand.json` 覆盖默认项，见下表。
4. 本地可先预览生成结果：
   ```bash
   python3 -m pip install Pillow
   python3 custom/generate_assets.py <品牌名>
   ```
5. push 后手动运行 Actions「Build Branded Web & Desktop Artifacts」即可。
   CI 会**自动重新生成 assets**，无需把 `assets/` 里的图提交上去。

## brand.json（可选）

不写也能工作：显示名 = 文件夹名，前缀 = 文件夹名大写，包名 / appId / 主题色取默认值。
需要定制时新建 `custom/<品牌名>/brand.json`：

```json
{
  "display_name": "蜜城之恋",
  "short_name": "MCZL",
  "description": "蜜城之恋 — 更聪明的自托管智能助理",
  "artifact_prefix": "MCZL",
  "app_id": "com.mczl.app",
  "package_name": "mczl",
  "executable_name": "mczl",
  "author": "MCZL Team",
  "homepage": "https://mczl.example.com",
  "theme": {
    "light": "#ffffff",
    "dark": "#1a1c28",
    "manifest_background": "#0f1117",
    "manifest_theme": "#ffffff"
  }
}
```

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `display_name` | 文件夹名 | 网站标题、PWA 名称、客户端产品名 |
| `short_name` | `display_name` | PWA 短名称 |
| `description` | 自动拼接 | PWA 描述 |
| `artifact_prefix` | 文件夹名大写 | 产物/Release 前缀，必须全局唯一 |
| `app_id` | `com.<小写名>.app` | Electron appId |
| `package_name` / `executable_name` | 小写名 | Linux 包名 / 可执行文件名 |
| `author` | `<前缀> Team` | 安装包维护者 |
| `homepage` | `https://<小写名>.example.com` | 桌面包主页 |
| `theme.light/dark` | `#ffffff` / `#1a1c28` | 亮/暗主题浏览器主题色 |
| `theme.manifest_*` | PWA 背景/主题色 | PWA manifest 配色 |

## 自动生成的图片（每品牌 20 张）

`generate_assets.py` 从四张源图派生，全部落在 `assets/`：

| 类别 | 文件 | 用途 |
| --- | --- | --- |
| 横版 logo | `logo_horizontal_dark.png` / `_white.png` | 分别由 `浅色-横版` / `深色-横版` 生成；亮色主题用 dark，暗色主题用 white（boot 启动页、loading） |
| 竖版 logo | `logo_vertical_dark.svg` / `_white.svg` | 分别由 `浅色-竖版` / `深色-竖版` 生成（兼容旧引用） |
| 图标标 | `logo_mark.svg` / `octop-mark.svg` / `favico.svg` | 侧栏收起图标、客户端错误页、浏览器 favicon |
| App icon | `apple-touch-icon.png`（180）、`pwa-192.png`、`pwa-512.png`、`icon.png`（512）、`icon.ico`、`icon.icns` | iOS 桌面、PWA、桌面客户端（各平台） |
| 占位图 | `octop-mascot-empty.png`、`octop-mascot-tasks.png`、`octop-mascot-peek.webp` | 空状态、任务占位、新手引导 |
| Loading | `octop-mascot-type.webp` | 24 帧呼吸动画，聊天思考/连接中 |
| DMG 背景 | `dmg-background.png` / `@2x.png` / `.jpeg` | macOS 安装包背景 |

> 黑白适配说明：所有 logo 都生成 dark / white 两版，源码按当前主题自动切换；
> 图标统一走圆角遮罩，在深浅背景上都清晰。生成器确定性输出——同样源图必得同样产物。

## 产物与 Release

- 每个品牌、每个平台各自独立，`artifact_prefix` 隔离，互不覆盖。
- Release tag = `<artifact_prefix>-v<version>`（如 `MCZL-v1.0.3b12`），Release 名 = `显示名 版本`。
- 运行工作流时输入 `platforms`（默认 3 个主流平台，填 `all` 打全部 6 个）与 `upload_release`（默认 `true`）。
- 若 `upload_release=false`，产物只作为 Actions artifacts 保存 14 天，不写 Release。
