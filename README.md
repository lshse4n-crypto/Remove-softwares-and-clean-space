# 胖墩消消乐

一个动物森友会风格的 **Windows 顽固软件强力卸载器**（原项目代号 animalstrongpunch）。先尝试官方卸载，残留再用强力模式（结束进程、删除服务、强删目录、清理注册表）彻底清除。内置**预览、注册表备份、受保护路径拦截**，尽量避免误删系统组件。

> 免费、非商业、个人分发工具。仅供学习与个人使用。

## 截图思路（界面布局）

- 顶部：原创动森风 logo + 标题 + 「打开日志 / 备份目录」
- 工具条：搜索框、`扫描`、`卸载所选`、`仅强力清理`
- 开关：先尝试官方卸载 / 卸载后清理残留 / 删除前备份注册表（默认全开）
- 主体：左侧已安装程序列表（可搜索、多选），右侧实时日志
- 卸载前弹窗显示**预览清单**（将杀进程 / 删服务 / 删目录 / 删注册表 / 被拦截的受保护路径）

## 技术栈

- 前端：React + TypeScript + Vite + [animal-island-ui](https://github.com/guokaigdg/animal-island-ui)（动森风格组件库，MIT）
- 桌面外壳：[pywebview](https://pywebview.flowrl.com/)（Python 主进程，内嵌系统 WebView2 渲染界面）
- 后端内核：Python 标准库 `winreg` + `subprocess`（`taskkill`/`sc`/`robocopy`/`takeown`/`icacls`），进程/服务探测用 `psutil`

## 目录结构

```
animalstrongpunch/
├─ backend/
│  ├─ main.py            入口：UAC 提权 + 创建 pywebview 窗口
│  ├─ api.py             JS API 桥（scan/preview/uninstall/open_log/open_backups）
│  ├─ app.manifest       requireAdministrator 清单
│  ├─ requirements.txt
│  └─ core/
│     ├─ scanner.py      读卸载注册表枚举已安装程序
│     ├─ detect.py       探测安装根目录 / 数据目录 / 进程 / 服务
│     ├─ safety.py       受保护路径黑名单 + 注册表备份
│     └─ remover.py      官方卸载 + 强力清理
├─ frontend/             React + Vite + animal-island-ui
│  └─ src/
│     ├─ App.tsx, api.ts, types.ts
│     ├─ assets/logoPixel.ts  界面内嵌 logo（打包前由 trim_logo 从 app-logo 同步）
│     └─ components/     AppList / LogPanel / ConfirmModal
├─ build.ps1             一键构建单文件 exe
└─ run-dev.ps1           开发模式（Vite + pywebview 热更新）
```

## 运行前置

- Windows 10 / 11
- 管理员权限（强删/删服务/删注册表所需；exe 自带清单会自动弹 UAC）
- WebView2 运行时（Win11 与较新 Win10 自带；旧机器可装一次：微软官网 “Evergreen Bootstrapper”）
- 开发需 Node.js 18+ 与 Python 3.10+

## 开发模式

```powershell
cd frontend; npm install; cd ..
cd backend; python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; cd ..
./run-dev.ps1
```

也可以只跑前端预览界面（无后端、使用示例数据）：

```powershell
cd frontend
npm install
npm run dev   # 浏览器打开 http://localhost:5273
```

## 打包成 exe

```powershell
./build.ps1
# 产物：backend\dist\AnimalStrongPunch.exe（双击即弹 UAC，单文件，可拷给别人）
# 想要中文文件名，打包后可把 exe 改名为「胖墩消消乐.exe」（窗口标题已是中文「胖墩消消乐」）。
```

> 说明：打包脚本 `build.ps1` / `run-dev.ps1` 刻意只用英文（ASCII），
> 避免 Windows PowerShell 5.1 在中文系统(GBK)下把 UTF-8 脚本里的中文读成乱码而报错。
> 程序界面与窗口标题仍是中文（在 `main.py` 里，Python 按 UTF-8 读取，不受影响）。

自定义程序图标：把图片放到 `backend\app-logo.png`。`build.ps1` 会先运行 `backend\trim_logo.py` 去掉近白边并同步写入 `frontend\src\assets\logoPixel.ts`（界面内嵌图），再用 Pillow 生成多尺寸 `backend\app.ico` 嵌入 exe。也可直接放现成的 `app.ico`（仍会优先用作 exe 图标）。

## 安全设计

- **先官方后强删**：默认先调官方卸载程序，残留才强力清理（可在开关里关掉「先尝试官方卸载」）。
- **受保护路径拦截**：`C:\Windows`、`C:\Program Files`、各盘根、用户主目录等一律拒删；路径层级过浅也拒删。
- **删前备份**：删注册表前用 `reg export` 备份分支到 `%LOCALAPPDATA%\PangdunXiaoxiaole\backups`。
- **预览（dry-run）**：卸载弹窗会先展示将要删除的全部目标，确认后才执行。
- **重启续删（RunOnce）**：驱动等被占用一次删不掉时，自动把残留目录登记到 `%LOCALAPPDATA%\PangdunXiaoxiaole\pending_cleanup.json`，并在 `HKCU\...\RunOnce` 注册；**下次开机自动以管理员身份续删一遍**，删干净后清空待办。下次打开本程序也会自动检测并续删。

## 顽固软件「专项规则表」

通用流程（杀进程 → 删服务 → robocopy 强删目录 → 清注册表）能覆盖大多数软件。对自带**自保护 / 守护进程 / 隐藏服务**的顽固软件，用 `backend/core/rules.py` 的一张配置表做增强，新增一类软件只需加一条，无需改其它代码：

```python
{
  "id": "corplink",
  "match": {"name": ["飞连", "corplink"], "publisher": ["volcengine"], "install": ["corplink"]},
  "processes": ["CorpLink.exe", "corplink-service.exe", ...],  # 兜底 taskkill
  "services":  ["com.volcengine.corplink.service", ...],        # 精确名 sc delete
  "selfprotect": [r"current\CloseSelfProtectForUninstall.exe"], # 删文件前先解锁自保护
  "data_dirs": [r"%ProgramData%\CorpLink", r"%LOCALAPPDATA%\corplink-ow"],
  "extra_reg": [r"HKLM\SOFTWARE\CorpLink"],
}
```

### 不重新打包也能扩规则

内置规则编进 EXE 保底；同时支持一个**可选的外置叠加层**：

- 路径：`%LOCALAPPDATA%\PangdunXiaoxiaole\rules.json`（不存在就只用内置规则，普通用户零感知，发给别人依旧是单文件 EXE）。
- 加载顺序：**外置规则在前（可覆盖内置）→ 内置规则保底在后**。
- **一键「记住为规则」**：界面里勾选 1 个程序，点「记住为规则」，程序会把探测到的进程名 / 服务名 / 数据目录（路径自动折叠成 `%ProgramData%` 等通用形式）写进 `rules.json`，以后遇到同款自动增强——**无需重新打包**。
- 顶栏「规则文件」按钮可直接打开 `rules.json` 手动编辑。

## 风险提示

- 目录删除**没有回收站级别的撤销**，请看清预览再确认。
- 强力清理是按“安装目录 + 名称匹配的数据目录”进行的，匹配为保守策略；极个别软件可能仍有零散残留。
- 本工具会修改系统（删除文件/服务/注册表），请仅对你确认要卸载的软件使用。使用风险自负。

## 飞连 / CorpLink 特别说明

- 若 `C:\Program Files\CorpLink` 因驱动或进程占用**一次删不干净**，旧版会先删掉「控制面板卸载项」注册表，导致**再次扫描列表里看不到飞连**，但文件夹还在。
- 当前版本：**只有安装目录等全部删成功后才删卸载注册表**；并会扫描各盘 `Program Files\CorpLink`，若目录仍在，会列出 **「飞连（残留：文件夹仍在，控制面板项可能已消失）」**，可再次强删。
- 强删前会尝试运行 `CloseSelfProtectForUninstall.exe`，并多轮结束飞连相关进程、删服务后等待再删目录。
- 若仍失败：**先重启**，再扫描，对残留项再执行「仅强力清理」或完整卸载。

## 参考：开源强力卸载器是怎么做的

调研了两个主流开源项目，本工具的设计与之对齐：

- **Bulk Crap Uninstaller（BCUninstaller，Apache-2.0，~1.9w star）**
  - 核心理念：**永远先用软件自带的卸载器**，避免"无脑删文件"破坏右键菜单/服务注册——本工具默认「先官方后强删」即此思路。
  - 卸载后跑 **残留扫描**：扫注册表（HKLM/HKCU 32/64 位）、文件系统（安装目录、AppData、ProgramData）、启动项（服务/计划任务/Run 键/启动文件夹）、快捷方式。
  - 每条残留给**置信度评级**（Very good / Good / Questionable），只对高置信度的自动删，低置信度需人工确认。
  - 提供 **Force uninstall**：卸载器损坏/不存在时，靠"追踪文件+注册表+快捷方式"强删——对应本工具的「仅强力清理」。
- **DeepPurge（开源）**
  - **删除操作走回收站**（可恢复），并在批量卸载前**自动创建系统还原点**。
  - **删注册表前先 `.reg` 导出备份**——本工具已实现（备份到 `backups` 目录）。
  - 集中式 **SafetyGuard** 拦截对 `Windows / Program Files / System32 / 受保护注册表` 的破坏性调用——对应本工具的 `safety.py` 受保护路径黑名单。
  - **安装前/后快照 diff**（Revo 招牌功能的开源实现）：记录安装器改了哪些文件/注册表，卸载时按清单精确删，而非靠名字猜。

可继续借鉴、尚未实现的点：① 残留**置信度评级**；② 删除走**回收站/系统还原点**而非永久删；③ 安装**前后快照**做精确残留追踪。

## 许可与合规

- 本项目代码可自由用于个人/非商业用途。
- UI 组件库 `animal-island-ui` 为 MIT，但其作者声明“仅限非商业使用”；本工具为免费、非商业、个人分发，符合该限定。请勿用于商业产品或付费分发。
- logo 与品牌为**原创**，仅参考其设计风格（配色/圆角），未使用其任何素材。
