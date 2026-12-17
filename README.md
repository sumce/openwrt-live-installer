# OpenWrt Live Installer

[![Build ISO](https://github.com/sumce/openwrt-live-installer/actions/workflows/build.yml/badge.svg)](https://github.com/sumce/openwrt-live-installer/actions/workflows/build.yml)
[Release downloads](https://github.com/sumce/openwrt-live-installer/releases) · [English](README.en.md)

![Fullscreen graphical installer running inside QEMU](docs/screenshots/installer-gui.png)

**独立、开源、非官方的 OpenWrt x86-64 Live 安装器。**

面向 x86-64 PC、软路由及 VMware ESXi 等虚拟机的独立 OpenWrt 安装器。基于 Alpine Linux Live RAM 系统，默认不修改 OpenWrt 固件；可选择预置首次启动的 LAN 配置。镜像中不包含预装 OpenWrt；联网下载官方固件，或读取本地已有镜像。

## 下载

在 [Releases](https://github.com/sumce/openwrt-live-installer/releases) 选择所需版本的 ISO（推荐 Latest 正式发行版），并下载 SHA256SUMS 与对应的软件包来源清单。

| 版本 | 镜像文件 | 适用场景 |
| --- | --- | --- |
| GUI 完整版 | `OpenWrt-Live-Installer-GUI-x86_64.iso` | 全屏多语言图形安装器 + 英文终端；物理机操作更直观 |
| CLI 精简版 | `OpenWrt-Live-Installer-CLI-x86_64.iso` | 无图形桌面、Tk、Mesa/LLVM、图形字体；软路由与 ESXi 推荐 |

两个版本共享发行版/快照查询、联网配置、离线镜像、安全选盘和读回校验。都支持 BIOS、UEFI 和有线网络；完整 Linux 模块与剩余硬件固件保留。考虑到两版均不提供 Wi-Fi 配网功能，Intel Wi-Fi 固件目录从 initramfs 中排除；GUI 版保留 Noto Sans CJK、排除未使用的 Noto Serif CJK 字体。

## 如何使用

1. 从可信来源获取 ISO，先将其 SHA-256 与同目录 `SHA256SUMS` 核对。
2. 物理机：用支持原始镜像方式的工具（例如 Rufus DD 模式）写入空白 U 盘。写 U 盘本身会覆盖 U 盘原有内容。ESXi：创建虚拟机并将 ISO 挂载至虚拟光驱，再启动。
3. 启动支持传统 BIOS 或 64 位 UEFI。由于使用未签名的 GRUB，需要关闭 Secure Boot。推荐 4 GiB RAM；系统在内存运行，内存不足时可能启动失败。图形安装器建议 800×600 或以上屏幕分辨率。
4. GUI 版从启动菜单选择 GUI 或终端；CLI 版直接进入英文终端安装器，不提供图形模式。
5. 选择网卡并配置 DHCP 或手动 IPv4、子网掩码/前缀、网关与 DNS（仅输入 IP 时默认 /24）（DHCP 由服务器提供）。
6. 选择官方发行版或 snapshot，再选择 Ext4/SquashFS、BIOS/UEFI 对应的 x86/64 combined 镜像。快照版可能没有预装 LuCI。当前只支持有线网卡，不能配置 Wi-Fi、PPPoE 或 VLAN。
7. 镜像下载完成、校验压缩文件 SHA-256、解压并通过分区检查后，选择目标磁盘。**写入会清除目标磁盘上的所有数据。不要选含重要数据的磁盘。**
8. 输入完整确认文字（例如 `ERASE /dev/sda`）后才写磁盘；写入结果会逐字节读取并校验 SHA-256。成功后移除 Live 介质，再重启。首次启动 OpenWrt 请在隔离网络中配置，避免其默认 DHCP 服务影响现有局域网。


### 安装体验

- 安装后 OpenWrt 的 LAN 配置与 Live 网络配置独立。官方镜像校验完成后，可选 LAN 管理 IPv4、子网掩码、DHCPv4 开关、上级网关和 DNS；默认跳过，保留固件默认设置（通常 192.168.1.1）。WAN 网卡绑定及 IPv6 保持固件默认。已有 DHCP 服务器时请关闭 DHCPv4，并注意 IPv6 RA 仍可能启用。
- GUI 全屏安装向导，支持简体中文、English、日本語、한국어；800×600 及以上可滚动页面，切换语言保留输入。系统原始诊断仍可能是英文。
- 网络地址支持普通 IPv4、CIDR 以及单独的点分十进制子网掩码或前缀；仅填写 IPv4 默认 /24。内置官方 HTTPS 连通性测试。
- 可选官方源、官方 CDN、中科大（USTC）、南京大学（NJU）镜像源，GUI 支持小样本测速并选中本次最快源，显示下载速度、大小、百分比和取消下载。所有镜像内容仍与官方 HTTPS SHA-256 清单核对。镜像站可能没有快照或同步滞后；失败时可切换官方源。此功能不改变安装后 OpenWrt 的软件包源。
- 官方发行版及快照版的已校验 **Ext4** combined 镜像可保持默认、输入自定义整数 GiB 或使用全部可用空间。容量上限取决于目标磁盘、MBR/GPT 和 Ext4 格式（例如 MBR 使用 512 字节逻辑扇区时无法覆盖超过 2 TiB 的磁盘）。引导分区、分区起始位置和 ID 不变。先写入并读回验证准备好的镜像，然后在目标磁盘上更新并读回分区表，离线检查及扩展 Ext4 文件系统，避免写入整个大容量临时镜像。SquashFS 恢复型镜像及所有本地还原严格保持原始分区布局，不提供扩容选项。

可选 LAN 配置采用 OpenWrt x86 首次启动配置恢复机制：在校验官方镜像后，仅在临时副本的引导分区加入小型配置归档，重新计算写入镜像的 SHA-256。Ext4 与 SquashFS 的根文件系统和分区表均不因此修改；本地还原不支持预置 LAN 配置。

## 恢复与离线安装

- SquashFS combined 镜像提供 OpenWrt 的只读根文件系统与可写 overlay；根据具体版本，支持恢复出厂配置和 failsafe 机制。例如，正常配置损坏后可通过 OpenWrt 官方恢复出厂流程重置 overlay。它不是第二套独立恢复操作系统，无法保证恢复损坏的磁盘、引导器或硬件。
- Ext4 combined 镜像适合需要可直接读写根文件系统的场景，不提供同样的只读根恢复机制。
- 本地镜像入口可以只读挂载 FAT/exFAT/NTFS/Ext2/Ext3/Ext4 分区，选择完整磁盘 `.img` 或 `.img.gz` 进行离线安装或覆盖恢复，原始镜像上限 1 GiB。可输入可信 SHA-256 校验。
- 安装器不自动迁移/备份旧 OpenWrt 配置，不做无损恢复，离线镜像不自动扩容根分区。建议另行备份配置和数据。不会写入 USB、可移动、只读、正在使用、已挂载、ISO 文件系统或具有活动映射的磁盘；可以把 USB 用作只读镜像来源。
- 终端可打开 root shell 做检查，也可按 Ctrl+Alt+F2 切换到备用控制台。Live 系统没有启动 SSH 或远程图形服务。

## 构建

在 x86-64 Linux 上，使用 Python 3、curl、tar、sha256sum、chroot。Debian/Ubuntu 推荐在专用构建机以 root 权限运行：

```bash
sudo bash build.sh gui  # 完整版，输出 build/gui/
sudo bash build.sh cli  # 精简版，输出 build/cli/
```

构建将下载并检查指定 Alpine minirootfs 哈希，通过 Alpine APK 软件包签名验证安装组件，组合 Linux LTS 内核、RAM Live 用户空间与 GRUB 混合 ISO。软件包版本随 v3.25 仓库更新；ISO 内含安装器源代码和 APK 软件包版本清单。原生系统构建使用正常 TLS 校验。无需创建 loop 设备或挂载宿主磁盘。构建产物按版本分别位于 build/gui/ 与 build/cli/；运行测试：

```bash
python3 -m unittest discover -s tests -v
```

## 来源与限制

- https://downloads.openwrt.org/
- https://firmware-selector.openwrt.org/
- https://alpinelinux.org/
- https://gitlab.alpinelinux.org/alpine/aports

本项目的安装器源码是新编写的独立工具。Alpine、Linux、GRUB、Python、X.Org 等第三方软件保留其许可。各 APK 包源码构建记录见 Alpine aports，ISO 内的 package-manifest.txt 列出使用的软件包版本。下载清单使用官方 HTTPS 与 SHA-256；并未独立验证 OpenWrt 的发布签名。物理机型号、电源管理、显示器、具体网卡和 ESXi 版本仍需实机验证。


## 开源许可证与发布

本项目原创安装器代码采用 [MIT](LICENSE) 许可证；ISO 内的第三方软件遵循其各自许可证，详见 [THIRD_PARTY.md](THIRD_PARTY.md)。CI 输出的 APK 软件包版本及来源修订信息随构建发布。

CI 针对 pull request 运行单元测试，main 分支变更以矩阵并行构建 GUI 和 CLI ISO。两个版本均须通过 QEMU BIOS/UEFI 启动、版本身份、图形依赖及终端菜单自检，才会一起发布。当 VERSION 对应的版本尚未发布时，成功的 main 构建会发布新版本。普通版本号（如 0.3.2）作为正式发行版发布；带 -alpha.N、-beta.N、-rc.N 后缀的版本作为预发行版发布。已有版本的 ISO 和校验文件不会覆盖。

[初始 QEMU 验证记录](TESTS.md)；尚无真实物理机或 ESXi 硬件认证。
