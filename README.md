# Spectroid 汉化 + 液态玻璃 UI 补丁

> Spectroid（音频频谱分析仪）的中文汉化与界面美化工具 / 补丁。
> 纯 Python 实现，零第三方依赖，完全离线可用。

![status](https://img.shields.io/badge/版本-1.1.2-33D9FF) ![lang](https://img.shields.io/badge/语言-中文-FFC94D) ![py](https://img.shields.io/badge/Python-3.x-9D8CFF) [![ci](https://github.com/xsfnb/spectroid-hanhua/actions/workflows/ci.yml/badge.svg)](https://github.com/xsfnb/spectroid-hanhua/actions/workflows/ci.yml)

---

## ⚠️ 重要声明（请务必阅读）

**本仓库不包含任何 APK 文件，也不是 Spectroid 的官方版本。**

- Spectroid 是 **intoorbit（Carl Reinke）开发的闭源商业应用**，版权归原作者所有，官方版本发布于 [Google Play](https://play.google.com/store/apps/details?id=org.intoorbit.spectrum)。
- 本仓库提供的是**汉化补丁与构建工具**：你自行从合法渠道（Google Play / APKMirror）获取原版 APK，然后用本工具生成汉化美化版。
- 生成的 APK 仅限**个人学习与研究使用**，请勿用于商业分发；请在合理使用范围内遵守原作者的权利。
- 若原开发者要求，本仓库将立即删除。

---

## 📱 实机效果

<img src="docs/screenshots/device-spectrum.jpg" width="380" alt="Spectroid 汉化版实机截图">

小米 14 Pro / 澎湃 OS 4（Android 16）实机运行：频谱为电光青、峰值保持为紫、标记为琥珀，
设置页全部中文，启动图标为深蓝玻璃底 + 青色频谱柱。

## ✨ 功能

- **全量汉化**：83 处界面文案中文化（设置、音频来源、窗函数、频谱、测试信号等），法语等其他语言不受影响
- **液态玻璃 UI**：
  - 深蓝黑窗口底色（#FF0E141E），替代原版纯黑
  - 霓虹频谱：电光青 `#33D9FF` + 紫色峰值保持 `#9D8CFF` + 琥珀标记 `#FFC94D`
  - 设置界面玻璃染色、SeekBar 行半透明
  - 全新启动图标（深蓝玻璃底 + 青色频谱柱，5 个密度）
- **零资源新增**：只"改值"（颜色/字符串/图标内容），不新增任何资源条目，最大兼容性（澎湃 OS 4 / Android 16 实机验证）
- **工程上干净**：未改动的文件在 APK 中逐字节保留，重新打包结构对齐 aapt2 规范
- **签名规范**：v1(JAR) + v2(APK Signature Scheme v2) 双签名，满足 Android 11+ 对 targetSdk 30+ 应用的强制要求

## 📦 快速开始

### 1. 获取原版

从以下任一渠道下载 Spectroid 1.1.2 的 APK（`org.intoorbit.spectrum`）：
- [Google Play](https://play.google.com/store/apps/details?id=org.intoorbit.spectrum)
- [APKMirror](https://www.apkmirror.com/apk/intoorbit/spectroid/)

### 2. 生成汉化版

Windows 用户直接双击 **`一键汉化.cmd`**，把原版 APK 拖进窗口即可（需要已安装 Python 3）：

```bash
# 或者命令行，效果相同，无需安装任何第三方库
python build.py 原版.apk 输出.apk
```

### 3. 安装

生成的 APK **已经带好自签名，可以直接安装**（首次需要先卸载官方版，因为签名不同）：

1. **先卸载**手机上已安装的官方 Spectroid（签名不同会冲突）
2. 直接点击生成的 APK 安装即可

> **不要**再用 MT 管理器之类的工具给输出 APK 重签一遍：重签会换掉签名，之后就无法覆盖升级了。

首次构建时会在 `.signing/spectroid-hanhua.pem` 生成一把 RSA-2048 密钥（已加入 `.gitignore`），之后每次构建都复用它，所以**同一台机器上重新构建的 APK 签名一致，可以直接覆盖安装、保留设置和测量数据**。

- 想自定义密钥：`python build.py 原版.apk 输出.apk --key 我的密钥.pem`
- 想强制换一把新密钥：加 `--new-key`（换密钥后必须卸载重装）
- 只做 v1 签名（排查用）：加 `--no-v2`
- 删掉 `.signing/` 或在另一台机器上构建，签名会变，同样需要先卸载旧版

> 为什么仓库里不直接放一个 APK？应用本体是闭源商业软件，仓库只提供工具；分发整包属于再分发原应用，既违约也有下架风险。

## ✅ 自检

构建完可以自己验证签名，纯标准库、不依赖 apksigner：

```bash
python tools/verify_apk.py 输出.apk
```

输出示例：

```
  v2: PASS  sig=0x0103(ok) digest(ok) eocd(ok)
  v1: PASS  39 个条目
结果: PASS
```

它会检查 v2 签名块结构、签名、内容摘要（含 EOCD 偏移改写）以及 v1 的 MANIFEST/CERT.SF 摘要。

## 📁 项目结构

```
.
├── 一键汉化.cmd          # Windows 双击即用（把原版 APK 拖进窗口）
├── build.py             # 构建脚本（汉化 + 美化 + 重打包 + 签名）
├── translations.json    # 汉化对照表（资源名 → 中文）
├── tools/
│   ├── arsc_parser.py   # resources.arsc 解析器（纯 Python）
│   ├── arsc_edit.py     # resources.arsc 序列化/编辑器（对齐 aapt2 规范）
│   ├── binxml.py        # 二进制 XML 解码/编码器（4 字节块对齐）
│   ├── signing.py       # APK v1/v2 签名 + 外科手术式 zip 重建（纯 Python）
│   ├── verify_apk.py    # v1/v2 签名自检（CI 里也跑这个）
│   └── gen_icons.py     # 启动图标生成（RGBA PNG）
├── tests/test_signing.py # 单元测试：签名规范、可重复构建、防篡改
├── docs/screenshots/    # 实机截图
└── .github/workflows/ci.yml
```

首次构建后会多出 `.signing/spectroid-hanhua.pem`（签名密钥，已 `.gitignore`，别删也别提交）。

## 🛠 技术原理

| 模块 | 说明 |
|---|---|
| **汉化** | 解析 `resources.arsc` 的字符串池，把 83 条中文追加进池子，将 string 类型(default 配置)对应条目重定向到中文索引；法语等其它配置不受影响 |
| **美化** | 主题袋(style bag)内联颜色值改写（windowBackground → 深蓝黑）；主布局给 `SpectrumView` 注入 11 个自定义颜色属性；启动图标用纯 Python 手写 PNG 生成器重绘 |
| **重打包** | 外科手术式：未改动的文件（含压缩流）从原 APK 逐字节复制，只替换改动的条目；所有块 4 字节对齐（aapt2 规范），`resources.arsc` 对齐存储 |
| **签名** | 纯 Python 实现 v1(JAR, SHA1withRSA) + v2(APK Signature Scheme v2) 双签名：v2 覆盖 Signing Block 之前的全部字节（含 META-INF），内容摘要按 1 MB 分块（`0xa5`/`0x5a` 前缀），EOCD 的 CD 偏移按规范改写为 Block 起点；RSA-2048 密钥首次构建时生成并持久化，序列号由公钥派生，保证同一密钥多次构建得到同一张证书、可覆盖升级 |

全程零外部依赖：不依赖 Java / apktool / aapt / apksigner / 网络。

## ❓ 常见问题

**Q: 安装提示"解析失败 / 无法解析安装包 / 未包含任何证书"？**
- 先卸载旧版 Spectroid（签名冲突）
- 确认手机 Android 版本 ≥ 4.0（原版最低 API 14）
- 确认 APK 结构完整：`python tools/verify_apk.py 输出.apk`
- 不要直接覆盖安装到官方版上，签名不同必须先卸载

**Q: 更新汉化版后设置/数据没了？**
- 说明这次构建的签名和上次不一致（换了机器、删了 `.signing/`、或用了 `--new-key`）。保留 `.signing/spectroid-hanhua.pem` 并在同一台机器上构建，就可以直接覆盖升级

**Q: 打开后秒闪退？**
- 已在小米 14 Pro / 澎湃 OS 4（Android 16）实测正常；若闪退，请确认 APK 结构完整性（`python tools/verify_apk.py 输出.apk`），或提供闪退详情

**Q: 能否在其它 Android 版本运行？**
- 原版最低支持 Android 4.0（API 14）；本补丁只改资源，兼容范围与原版一致

**Q: 签名密钥丢失了怎么办？**
- 重新构建会生成新密钥，产物能装但需要先卸载旧版（设置会丢）。密钥只在本地 `.signing/` 里，不会上传，注意自行备份

## 📄 许可

- 本仓库的**工具代码**（`build.py`、`tools/`、`tests/`）采用 [MIT License](LICENSE)
- **汉化文本**与生成产物仅限个人学习使用，Spectroid 版权归原作者所有

## 🙏 致谢

- Carl Reinke（intoorbit）— Spectroid 原作者
- APKMirror — 原版 APK 分发渠道
- [@ExLei](https://github.com/ExLei) — 定位并报告了 v2 签名块不合规导致安装失败的问题
