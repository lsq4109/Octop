# 品牌配置（Web + 客户端一键换肤）

这套配置让同一个 Octop 源码在一次 Action 运行里打包出**多套不同名称、不同 logo 的品牌**，Web 端和桌面客户端同时生效，各自发布到独立 Release。

所有替换由 [`apply_brand.py`](./apply_brand.py) 完成：按固定文件名覆盖 logo/图标，并对产品名、appId、产物名前缀、主题色做**带断言的精确替换**（上游代码一变就报错，不会静默产出一个半吊子品牌包）。

## 目录结构

```
branding/
  brands.json              # 品牌清单：名称、包名、前缀、主题色、资产目录
  apply_brand.py           # 替换脚本（CI 调用，也可本地调用）
  brand-a/assets/          # 品牌 A 的全套图片
  brand-b/assets/          # 品牌 B 的全套图片
```

## 已有两套示例品牌

| id | 显示名 | 产物前缀 | Release tag 示例 |
|----|--------|----------|------------------|
| `brand-a` | 星海 | `StarSea` | `StarSea-v1.0.3b12` |
| `brand-b` | 云舟 | `CloudBoat` | `CloudBoat-v1.0.3b12` |

示例名和 logo 只是占位，**请换成你自己的**。

## 改成你自己的品牌（3 步）

### 1. 编辑 `brands.json`

每个品牌一个条目，字段说明：

| 字段 | 说明 | 示例 |
|------|------|------|
| `id` | 品牌唯一标识（目录名、脚本参数） | `brand-a` |
| `display_name` | 显示名称：浏览器标题、PWA 名、安装包产品名、错误页文案 | `星海` |
| `short_name` | PWA 短名 | `星海` |
| `description` | PWA 描述 | `星海 AI 助手 — ...` |
| `artifact_prefix` | **必须唯一且为 ASCII**：产物文件名前缀、Release tag 前缀、自更新/解压契约名 | `StarSea` |
| `app_id` | Electron appId | `com.example.starsea` |
| `package_name` | Linux deb/rpm 包名与可执行文件名 | `starsea` |
| `executable_name` | Linux 可执行文件名 | `starsea` |
| `author` | 维护者 / 安装包作者 | `StarSea Team` |
| `homepage` | 应用主页 | `https://example.com/starsea` |
| `assets` | 该品牌图片目录 | `branding/brand-a/assets` |
| `theme.light` / `theme.dark` | Web 明暗主题色（PWA 状态栏） | `#ffffff` / `#1a1c28` |
| `theme.manifest_background` / `theme.manifest_theme` | PWA manifest 颜色 | `#0f1117` / `#ffffff` |

> 增删品牌：复制一个条目改字段即可。workflow 会自动读取清单，**无需改 yml**。
> `artifact_prefix` 必须全局唯一，不同品牌的产物靠它隔离，不能重复。

### 2. 替换图片

把你的 logo 放进 `branding/<id>/assets/`，**保持文件名不变**（脚本按这些固定名覆盖）：

| 文件 | 用途 | 规格（参考原图） |
|------|------|------------------|
| `logo_horizontal_dark.png` | 浅色主题下的横版 logo | 753×289 |
| `logo_horizontal_white.png` | 深色主题下的横版 logo | 753×289 |
| `logo_mark.svg` | 侧栏折叠时的图标 | SVG |
| `octop-mark.svg` | 客户端错误页图标 | SVG |
| `favico.svg` | 浏览器 favicon | SVG |
| `logo_vertical_dark.svg` / `logo_vertical_white.svg` | 竖版 logo | SVG |
| `pwa-192.png` / `pwa-512.png` | PWA 图标 | 192×192 / 512×512 |
| `apple-touch-icon.png` | iOS 图标 | 180×180 |
| `icon.png` | 客户端 Linux / 通用图标 | 512×512 |
| `icon.ico` | Windows 图标 | ICO（原图 256 容器，含多尺寸） |
| `icon.icns` | macOS 图标 | ICNS |
| `dmg-background.png` / `@2x.png` / `.jpeg` | macOS DMG 背景 | 600×400 / 1200×800 |

生成多尺寸 `icon.ico` / `icon.icns`：macOS 可用 `iconutil` 或 `magick`/`convert` 从 512×512 PNG 生成。

### 3. 运行 Action

仓库 → Actions → **Build Branded Web & Desktop Artifacts** → Run workflow：

- `platforms`：要打的桌面平台，默认 3 个主流平台，填 `all` 打全部 6 个。
- `upload_release`：默认 `true`，每套品牌发布到各自 Release；`false` 则只产出 Actions artifacts。

运行一次会构建清单里**所有品牌**（默认两套）。每套品牌独立构建、独立产物、独立 Release tag，互不覆盖。

## 本地验证

```bash
# 应用某个品牌（原地修改源码，用于本地预览/调试）
python3 branding/apply_brand.py apply brand-a

# 校验是否已正确应用
python3 branding/apply_brand.py check brand-a

# 还原到上游原始文件
git checkout -- dashboard desktop
```

`apply` 会写入 `BRAND_*` 环境变量到 `--env-file`（CI 里是 `$GITHUB_ENV`），便于下游步骤读取。

## 覆盖范围（脚本会替换的内容）

- **Web**：`index.html` 的 title / apple title / boot 脚本主题色、`manifest.json` 的名称与颜色、`ThemeContext.tsx` 主题色、各布局与页面的 logo alt 文案；`dashboard/public/` 下全部 logo/favicon/PWA 图片。
- **客户端**：`electron-builder.config.ts` 的 productName / appId / artifactName 前缀 / maintainer / 包名、`package.json` 的 author / homepage、splash/error 页文案、`_common.sh` 与 `runtime-extractor.ts` 的产物名前缀；`desktop/src/resources/` 与 `desktop/src/renderer/src/assets/` 下全部图标。
- **刻意不改**：Python 包名 `octop`、CLI 命令、内部模块路径、CSS 类名、localStorage key、API key（这些是代码标识，改了会破坏运行）。

> 注意：macOS 安装包未签名/未公证，属正常现象。
