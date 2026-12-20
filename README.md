# Zeekr (极氪) Home Assistant 自定义插件

国内版「极氪」APP 车辆状态读取插件（只读）。通过极氪官方 APP 后台
`api-gw-toc.zeekrlife.com` 接口获取车辆状态，展示在 Home Assistant 中。

> 仅供个人学习使用。请遵守相关法律法规，账号安全自负。
> **强烈建议使用小号**：短信验证码登录会挤掉该账号在其他设备上的登录（你自己的极氪 APP 会被踢下线）。
> 请在极氪 APP 中把车辆分享给小号，再用小号登录 HA。

## 功能

- 电池电量、续航里程、总里程、车内/车外温度、胎压×4、车速、充电功率、四窗开度
- 车锁、充电中、充电枪已连接、车辆电源、胎压报警、四门/后备箱/前机盖（binary sensor）
- 一个「原始状态数据」诊断实体，用于对照真实字段名微调映射

## 安装

要求：Home Assistant（任意安装方式：HA OS / Supervised / Container / Core），建议使用最新稳定版。

### 方式一：HACS（推荐）

1. HACS → 集成 → 右上角菜单 → 自定义存储库
2. 添加 `https://github.com/chengliangluo/zeekr_homeassistant_cn`，类别选「集成」
3. 搜索「Zeekr」安装
4. 重启 Home Assistant

### 方式二：手动安装

把本仓库的 `custom_components/zeekr` 整个文件夹复制到你 HA 配置目录下的 `custom_components/` 中：

```text
<HA 配置目录>/
└── custom_components/
    └── zeekr/
```

`<HA 配置目录>` 因安装方式而异，例如：

- HA OS / Supervised：`/config`
- Container（Docker）：容器里挂载为 `/config` 的那个目录
- Core：`~/.homeassistant`

复制后重启 Home Assistant。

## 配置

1. 设置 → 设备与服务 → 添加集成 → 搜索「Zeekr」
2. 选择登录方式：
   - **手机号 + 短信验证码**：填入手机号 → 收到验证码 → 填入即可登录
     （**会挤掉该账号在其他设备上的登录，强烈建议用共享车辆的小号**）
   - **粘贴 jwtToken**：从极氪 APP 获取登录态 token 填入（获取方法见下）

### 获取 jwtToken（免 root：USB 调试 + logcat）

极氪 APP 启动时会把完整 jwtToken 明文打进 Android 日志（tag `hwj`，
格式 `urlPath===https://...?token=eyJ...`），所以不需要 root，也不需要抓包证书：

1. 手机开启「开发者选项 → USB 调试」，连接电脑并授权
2. 打开一次极氪 APP（保持已登录状态）
3. 在项目根目录运行：

   ```powershell
   powershell -File dev\grab_token.ps1
   ```

   脚本会把最新 token 写入 `dev/jwt_token.txt`；如果日志缓冲区已被刷掉，加 `-Restart` 先重启 APP 再抓
4. 把 `dev/jwt_token.txt` 的内容粘贴到集成配置里

> token 等同于账号登录态，内含手机号等个人信息，请勿外泄，也不要提交到仓库。

> Token 失效时集成会自动弹出「重新认证」，无需删除重加。

## 开发状态

已根据瀚思彼岸 aourwz 的 Node-RED 流（`flows.json`）完整实现国内版协议：

- **登录网关** `api-gw-toc.zeekrlife.com`：手机号+短信验证码登录，返回 `jwtToken`
  （`x_ca_sign` = SHA1(排序[timestamp, nonce, X_CA_SECRET]) 已用 node 参考实现比对验证）
- **新网关** `snc-tsp-api.zeekrlife.com`（7X 等新款走这里）：
  - 车辆列表 `GET /ms-app-bff/api/v3.0/veh/vehicle-list`
  - 新版授权 `POST /ms-user-auth/v1.0/auth/login` → `newAccessToken`
  - 车辆状态 `GET /ms-vehicle-status/api/v1.0/vehicle/status/latest`
    （`X-VIN` 用 AES-128-CBC 加密，`X-SIGNATURE` = HMAC-SHA256 规范化字符串）
  - 所有 snc 请求的签名 / VIN 加密均已用 node 参考实现逐一比对通过

### 传感器字段（尚未校准）

`ms-vehicle-status` 返回的字段命名网上无公开资料。首次运行后，
查看每个设备下的「原始状态数据」实体的 `payload` 属性，即可看到完整 JSON。
把实际字段名对照修改 `sensor.py` / `binary_sensor.py` 里的 `paths` 即可。

### 开发验证脚本（dev/ 目录）

- 协议依据：瀚思彼岸 aourwz 的 Node-RED 流（第三方内容，未随仓库分发）
- `ref_sign_snc.js` / `test_sign_snc.py`：snc 签名 + VIN 加密的对照验证
- `test_live.py`：用占位手机号实测登录网关（验证签名被服务端接受）
- `grab_token.ps1`：从手机 logcat 提取极氪 App 明文打印的 jwtToken（免 root，需 USB 调试）
  - 极氪 App（`com.zeekrlife.mobile`）启动时会把完整 jwtToken 打进 log，tag 为 `hwj`
  - 用法：`powershell -File dev\grab_token.ps1`，缓冲区被刷掉时加 `-Restart` 先重启 App
- 验证结论：登录网关签名通过服务端校验；snc 签名与 VIN 加密与 node 参考实现完全一致

## 目录结构

```text
custom_components/zeekr/
├── __init__.py       # 入口：创建 coordinator，加载平台
├── manifest.json     # 插件元信息
├── const.py          # 常量、接口路径
├── api.py            # API 客户端（登录/验证码/车辆列表/车辆状态）
├── coordinator.py    # 定时轮询
├── config_flow.py    # 配置界面（短信 / token 两种登录 + 重新认证）
├── sensor.py         # 传感器实体
├── binary_sensor.py  # 状态类实体
├── button.py         # 「刷新」按钮
├── services.yaml     # 服务描述
└── strings.json      # UI 文案
```

## 许可证

[MIT](LICENSE)
