<p align="center"><img src="custom_components/musicpower/brand/icon.png" width="92" alt="MusicPower"></p>

# MusicPower for Home Assistant

在 Home Assistant 里调节 MusicPower 桌面功放的音量、选择输入、控制 OLED 屏幕和状态指示灯。控制命令和状态查询都在局域网内完成。

[![在 Home Assistant Marketplace 中打开](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=ddgsdde&repository=ha-musicpower&category=integration)
[![添加 MusicPower 集成](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=musicpower)

## 安装

需要 MusicPower ESP32-S3 固件 **v0.1.63 或更新版本**。安装前请将音箱和 Home Assistant 连接到同一局域网。

1. 打开 [Marketplace 安装页](https://my.home-assistant.io/redirect/marketplace_repository/?owner=ddgsdde&repository=ha-musicpower&category=integration)，按提示添加并安装。如果首次添加自定义仓库，按提示连接 GitHub。
2. 也可在 **设置 → Marketplace → 通过链接添加** 中粘贴 `https://github.com/ddgsdde/ha-musicpower`，类型选“集成”。使用 HACS 的旧版本用户可以点 [添加到 HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=ddgsdde&repository=ha-musicpower&category=integration)。
3. 按页面提示重启或重新加载。进入 **设置 → 设备与服务**，确认自动发现的 MusicPower。没有出现时，点 [手动添加](https://my.home-assistant.io/redirect/config_flow_start/?domain=musicpower)，填写功放的局域网 IPv4 地址。
4. **默认无密码**，确认设备即可连接。若 Web 管理页已设密码，只需输入同一个密码。改密后按 Home Assistant 的提示重新验证。设备恢复出厂后会清除密码和网络配置，重新配网后即可免密连接。若仍显示验证提示，留空提交即可。

也可下载 [最新版本](https://github.com/ddgsdde/ha-musicpower/releases/latest) 的源码包，将其中的 `custom_components/musicpower` 文件夹复制到 Home Assistant 的 `config/custom_components/` 下并重启。

## 功能

| 实体 | 使用方式 |
| --- | --- |
| 媒体播放器 | 滑动调音量、逐档增减、静音、待机或唤醒。可选择 Auto、AirPlay、USB DAC 或 R-Music。 |
| OLED 屏幕 | 开关和调节亮度。关闭后，旋钮操作仍可短暂亮屏。 |
| 状态指示灯 | 开关和调节亮度。颜色随功放状态变化，沿用 Web 配色。 |
| 恢复屏幕和指示灯自动控制 | 一键恢复设备本身的定时、亮度和自动息屏策略。 |
| 状态与诊断 | 当前输入、音量档位、保护上限、采样率、指示灯状态、夜间时段、自动待机及手动灯光控制状态。 |

- 音量滑块对应 0 至 60 档。设备设定的保护上限始终有效。待机控制不会关闭网络，曲目播放和暂停由音源管理。
- 灯光设置仅临时生效，恢复自动控制或重启设备后回到 Web 配置。夜间时段仍会熄灯息屏，故障告警和本地操作提示保留。亮度调节不会反复写入闪存。
- 同一台设备的实体共享一次状态刷新，间隔约 5 秒。通过 Home Assistant 操作后会主动回读。

## 连接与隐私

发现服务为 `_musicpower._tcp.local.`，本地接口使用 TCP 80。若不同网段之间无法转发 mDNS，请使用手动添加。设备 IP 改变时，可通过重新发现或“重新配置”更新地址。

设备沿用 Web 管理页的 HTTP Basic 验证。请在可信局域网使用，不要将管理端口暴露到公网。Home Assistant 会在本机保存已设置的密码。集成在读到同一设备已取消密码后会移除保存的密码。安装与更新使用 GitHub，日常控制无需云端服务。

## English

Install from [Home Assistant Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=ddgsdde&repository=ha-musicpower&category=integration), or add this repository as an **Integration** in Marketplace or HACS. Use firmware v0.1.63 or later. Confirm the discovered amplifier under **Settings → Devices & services**, or enter its LAN IPv4 address. Only devices with Web authentication enabled ask for a password. Controls include volume, mute, standby, source selection, OLED and indicator brightness. The firmware retains volume limits, quiet hours and safety warnings.

[MIT](LICENSE) · 本仓库仅包含 Home Assistant 集成，设备固件和硬件设计沿用各自许可。
