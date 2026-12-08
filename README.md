# 京东云 AX1800 Pro · ImmortalWrt + NSS + Honk

## 为什么做这个固件

我想把 AX1800 Pro（RE-SS-01）用作长期运行的有线路由。我的需求很直接：常规转发能用 Qualcomm NSS 加速，指定流量仍由 Honk 按规则决定直连、阻断或代理。我希望保留 ImmortalWrt 的软件包、LuCI 和网络配置习惯，把维护成本控制在这台设备真正需要的改动上。

最初用 LiBwrt 验证了这台设备上的 NSS 和 eMMC 启动。这个项目以 ImmortalWrt 正式版为底座，从 LiBwrt 移植 IPQ60xx 的 NSS/ECM 补丁、设备树和驱动适配，并为 Honk 保留内核 BTF。RE-SS-01 的板级支持来自 OpenWrt，上游的校准数据提取逻辑继续从设备读取各自的 ART 数据。 [LiBwrt NSS 基线](https://github.com/LiBwrt/LibWrt/commit/54a6920bd4ac42310290de5c7fa39c590bdfdd48) · [OpenWrt RE-SS-01 支持](https://github.com/openwrt/openwrt/commit/16422510b52af3f14d126923968d34373ef6c7b7)

```mermaid
flowchart LR
    A[ImmortalWrt 正式版] --> D[RE-SS-01 专用固件]
    B[OpenWrt 板级与无线支持] --> D
    C[LiBwrt NSS 与 ECM 适配] --> D
    D --> E[Honk 规则与内核 BTF]
    D --> F[LuCI 与 NSS 状态]
    D --> G[双频 Wi-Fi，默认关闭]
```

## 实机验证

已有一版 ImmortalWrt 25.12.2 在 RE-SS-01 上完成刷写和持久启动验证。相同的 LAN 到 WAN IPv4 测试中，Honk 设为 **Direct** 时成功下载 16 MiB，ECM 记录到一条 NSS 加速连接。设为 **Block** 时下载为零，NSS 加速计数没有增加。防火墙的 nftables 软件和硬件流量卸载均关闭。这些结果覆盖了已测试的直连和阻断规则，实际代理节点、IPv6 转发和无线链路有各自的验收项。

## 这次补齐的功能

| 功能 | 实现 |
| --- | --- |
| 2.4 GHz / 5 GHz | 使用同一内核构建的 ath11k AHB 模块、IPQ6018 固件、RE-SS-01 板级数据和 WPA 软件。首次启动保持无线关闭，可在 LuCI 中按需开启。 |
| NSS 状态 | 猫点饭主题可显示 NSS 启用状态及 IPv4、IPv6 的实时 ECM 连接数，便于区分哪些连接实际进入硬件加速。主题改动随补丁一起维护。 |
| Honk 和 Lucky | 保留 Honk 的官方 APK 源，内置 Lucky 3.8.1 和 LuCI 管理页。Lucky 保持默认关闭。 |
| Lucky 低内存显示 | R3 校验内置 Lucky 的摘要后直接读取版本和构建日期。后台设置缓存按程序和配置的内容摘要跨重启复用。开机有足够内存才预热，缓存缺失时页面仍显示服务状态。 |
| ZRAM 交换空间 | R2 开机启用 128 MiB 的 LZO 压缩交换空间，使用内存存放压缩页面。可通过 `system.@system[0].zram_size_mb` 调整容量。 |
| KMS 和 UPnP | 内置 vlmcsd 和 nftables 版 miniupnpd，均有 LuCI 管理页及简体中文翻译。两个服务默认关闭。 |
| 固件更新检测 | LuCI 单独显示 ImmortalWrt 上游稳定版和本项目的 GitHub 发布版。R4 按基础版本和项目修订号判断是否有更新，只有项目发布较新版时才提供新版发布说明链接。 |

```mermaid
flowchart LR
    A[ImmortalWrt 官方更新信息] --> B[GitHub Actions 检测正式版]
    B --> C[应用板级、NSS 与主题补丁]
    C --> D[构建与检查固件产物]
    D --> E[GitHub Releases 候选版]
    A --> F[LuCI 固件更新检测]
    E --> F
```

## 支持范围

目标为 **JDCloud RE-SS-01**，平台 `qualcommax/ipq60xx`。更新检测提供版本和候选发布页。已经运行 R2 的设备可在 LuCI 的「系统 → 备份与升级」上传本项目的 sysupgrade 镜像。固件会在校验和写入阶段核对 eMMC 布局及 BOOTCONFIG，并逐项校验写入结果。支持已验证的 12 MiB 主内核 `0:HLOS` 和 2 GiB `rootfs` 布局，两者是唯一写入目标。U-Boot、GPT、BOOTCONFIG、ART 和备用内核保留。由 R1 首次进入 R2 仍使用受保护的维护镜像。

## 构建与源码

构建入口为 `scripts/build.sh`。它检出 ImmortalWrt 的正式版本，读取对应的官方 `feeds.buildinfo`，并应用仓库内的设备、NSS、Wi-Fi、主题和更新检测配置。首次验证基线为 `v25.12.2` / `4fc16f2985a358bd43bb522e43f05395fcbd6ed5`。

构建 25.12.2 R2 时使用 `AX1800_REVISION=2 bash scripts/build.sh 25.12.2 <Linux构建目录>`。

构建 25.12.2 R4 时使用 `AX1800_REVISION=4 bash scripts/build.sh 25.12.2 <Linux构建目录> MechanE/ax1800-pro-firmware`。

GitHub Actions 读取 ImmortalWrt 官方服务发布的稳定版，构建成功后生成 GitHub 候选发布。上游改动若导致补丁或构建检查失败，该次构建会停止。源代码补丁保存原项目的授权，第三方组件按各自许可证分发。见 [来源与许可证](docs/SOURCES.md)。
