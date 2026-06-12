import type {
  AppItem,
  DiskCleanupCategory,
  DiskCleanupPreview,
  LargeFilePreview,
  LargeFileRoot,
  LargeFileScanResult,
  UninstallOptions,
  PreviewItem,
} from "./types";

// 等待 pywebview 注入完成（首次加载时 window.pywebview 可能稍晚就绪）
function waitForApi(timeoutMs = 4000): Promise<PyWebviewApi | null> {
  return new Promise((resolve) => {
    if (window.pywebview?.api) {
      resolve(window.pywebview.api);
      return;
    }
    const start = Date.now();
    const timer = setInterval(() => {
      if (window.pywebview?.api) {
        clearInterval(timer);
        resolve(window.pywebview.api);
      } else if (Date.now() - start > timeoutMs) {
        clearInterval(timer);
        resolve(null);
      }
    }, 100);
  });
}

// 浏览器里 npm run dev 时没有后端，给一份假数据方便调样式
const MOCK_APPS: AppItem[] = [
  {
    id: "mock|0|DemoApp",
    name: "示例顽固软件 Demo",
    publisher: "Demo Studio",
    version: "2.3.1",
    install_location: "C:\\Program Files\\DemoApp",
    uninstall_string: '"C:\\Program Files\\DemoApp\\uninstall.exe"',
    quiet_uninstall_string: "",
    icon: "",
    estimated_size_kb: 256000,
    reg_path: "HKLM\\SOFTWARE\\...\\Uninstall\\DemoApp",
  },
  {
    id: "mock|1|VpnClient",
    name: "某企业 VPN 客户端",
    publisher: "Acme Corp",
    version: "5.0.0",
    install_location: "D:\\Apps\\VpnClient",
    uninstall_string: "",
    quiet_uninstall_string: "",
    icon: "",
    estimated_size_kb: 132000,
    reg_path: "HKLM\\SOFTWARE\\...\\Uninstall\\VpnClient",
  },
];

const MOCK_DISK_CATEGORIES: DiskCleanupCategory[] = [
  {
    id: "user-temp",
    label: "用户临时文件",
    description: "清理当前用户的临时目录内容，通常可安全删除。",
    risk: "低",
    size_bytes: 438_000_000,
    item_count: 128,
    paths: ["C:\\Users\\Demo\\AppData\\Local\\Temp\\vite-cache", "C:\\Users\\Demo\\AppData\\Local\\Temp\\demo.tmp"],
    blocked: [],
    truncated: true,
  },
  {
    id: "windows-temp",
    label: "系统临时文件",
    description: "清理 Windows Temp 目录内容，正在使用的文件会自动跳过。",
    risk: "低",
    size_bytes: 126_000_000,
    item_count: 42,
    paths: ["C:\\Windows\\Temp\\setup.log", "C:\\Windows\\Temp\\cab-cache"],
    blocked: [],
    truncated: false,
  },
  {
    id: "thumbnail-cache",
    label: "缩略图缓存",
    description: "清理资源管理器缩略图数据库，之后会自动重建。",
    risk: "低",
    size_bytes: 84_000_000,
    item_count: 5,
    paths: ["C:\\Users\\Demo\\AppData\\Local\\Microsoft\\Windows\\Explorer\\thumbcache_256.db"],
    blocked: [],
    truncated: false,
  },
  {
    id: "delivery-optimization",
    label: "传递优化缓存",
    description: "清理 Windows 更新/商店下载分发缓存，可能释放较多空间。",
    risk: "中",
    size_bytes: 1_260_000_000,
    item_count: 23,
    paths: ["C:\\Windows\\ServiceProfiles\\NetworkService\\AppData\\Local\\Microsoft\\Windows\\DeliveryOptimization\\Cache\\..."],
    blocked: [],
    truncated: true,
  },
];

const MOCK_LARGE_FILES: LargeFileScanResult = {
  roots: ["C:\\Users\\Demo\\Downloads"],
  blocked_roots: [],
  scanned_files: 812,
  scanned_bytes: 18_400_000_000,
  min_size_bytes: 100_000_000,
  top_n: 100,
  errors: [],
  files: [
    {
      path: "C:\\Users\\Demo\\Downloads\\movie-archive.mkv",
      name: "movie-archive.mkv",
      dir: "C:\\Users\\Demo\\Downloads",
      size_bytes: 4_620_000_000,
      type: "视频",
      ext: ".mkv",
      modified_ts: Date.now() / 1000,
      modified: "2026-06-01 12:30",
    },
    {
      path: "C:\\Users\\Demo\\Downloads\\ubuntu.iso",
      name: "ubuntu.iso",
      dir: "C:\\Users\\Demo\\Downloads",
      size_bytes: 3_900_000_000,
      type: "镜像/虚拟磁盘",
      ext: ".iso",
      modified_ts: Date.now() / 1000,
      modified: "2026-05-20 09:10",
    },
    {
      path: "C:\\Users\\Demo\\Downloads\\installer-cache.7z",
      name: "installer-cache.7z",
      dir: "C:\\Users\\Demo\\Downloads",
      size_bytes: 860_000_000,
      type: "压缩包",
      ext: ".7z",
      modified_ts: Date.now() / 1000,
      modified: "2026-05-18 20:45",
    },
  ],
  type_stats: [
    { type: "视频", count: 1, size_bytes: 4_620_000_000 },
    { type: "镜像/虚拟磁盘", count: 1, size_bytes: 3_900_000_000 },
    { type: "压缩包", count: 1, size_bytes: 860_000_000 },
  ],
};

const MOCK_LARGE_ROOTS: { common: LargeFileRoot[]; drives: LargeFileRoot[] } = {
  common: [
    { key: "downloads", label: "下载", path: "C:\\Users\\Demo\\Downloads" },
    { key: "desktop", label: "桌面", path: "C:\\Users\\Demo\\Desktop" },
    { key: "documents", label: "文档", path: "C:\\Users\\Demo\\Documents" },
    { key: "videos", label: "视频", path: "C:\\Users\\Demo\\Videos" },
  ],
  drives: [{ key: "drive-d", label: "D: 盘", path: "D:\\" }],
};

const isMock = () => !window.pywebview?.api;

export const api = {
  async scan(): Promise<AppItem[]> {
    const a = await waitForApi();
    if (!a) return MOCK_APPS;
    const res = await a.scan();
    return res.apps || [];
  },

  async preview(ids: string[]): Promise<PreviewItem[]> {
    const a = await waitForApi();
    if (!a) {
      return ids.map((id) => ({
        name: MOCK_APPS.find((m) => m.id === id)?.name ?? id,
        has_official: true,
        install_roots: ["C:\\Program Files\\DemoApp"],
        data_dirs: ["C:\\ProgramData\\DemoApp"],
        processes: [{ pid: 1234, name: "demo.exe", exe: "C:\\Program Files\\DemoApp\\demo.exe" }],
        services: ["DemoSvc"],
        reg_path: "HKLM\\SOFTWARE\\...\\Uninstall\\DemoApp",
        will_delete: ["C:\\Program Files\\DemoApp", "C:\\ProgramData\\DemoApp"],
        blocked: [],
        has_psutil: true,
      }));
    }
    const res = await a.preview(ids);
    return res.previews || [];
  },

  async uninstall(ids: string[], options: UninstallOptions) {
    const a = await waitForApi();
    if (!a) {
      // mock：模拟日志回推
      let i = 0;
      const lines = ["===== 开始卸载: 示例 =====", "结束进程 demo.exe", "删除目录: C:\\Program Files\\DemoApp", "已删除注册表键", "全部任务结束。"];
      const t = setInterval(() => {
        window.__onLog?.(lines[i]);
        if (++i >= lines.length) {
          clearInterval(t);
          window.__onDone?.({ summary: [] });
        }
      }, 500);
      return { ok: true, started: ids.length };
    }
    return a.uninstall(ids, options);
  },

  async scanDisk(): Promise<DiskCleanupCategory[]> {
    const a = await waitForApi();
    if (!a?.scan_disk) return MOCK_DISK_CATEGORIES;
    const res = await a.scan_disk();
    return res.categories || [];
  },

  async previewDisk(ids: string[]): Promise<DiskCleanupPreview[]> {
    const a = await waitForApi();
    if (!a?.preview_disk) return MOCK_DISK_CATEGORIES.filter((c) => ids.includes(c.id));
    const res = await a.preview_disk(ids);
    return res.previews || [];
  },

  async cleanDisk(ids: string[]) {
    const a = await waitForApi();
    if (!a?.clean_disk) {
      const lines = ["===== 开始空间清理 =====", "已清理: C:\\Users\\Demo\\AppData\\Local\\Temp\\demo.tmp", "空间清理任务结束。"];
      let i = 0;
      const t = setInterval(() => {
        window.__onLog?.(lines[i]);
        if (++i >= lines.length) {
          clearInterval(t);
          window.__onDone?.({ summary: [{ label: "示例清理", freed_bytes: 438_000_000 }], disk_done: true });
        }
      }, 500);
      return { ok: true, started: ids.length };
    }
    return a.clean_disk(ids);
  },

  async largeFileRoots(): Promise<{ common: LargeFileRoot[]; drives: LargeFileRoot[] }> {
    const a = await waitForApi();
    if (!a?.large_file_roots) return MOCK_LARGE_ROOTS;
    const res = await a.large_file_roots();
    return res.roots || { common: [], drives: [] };
  },

  async scanLargeFiles(options: { roots: string[]; min_size_bytes: number; top_n: number }): Promise<LargeFileScanResult> {
    const a = await waitForApi();
    if (!a?.scan_large_files) return MOCK_LARGE_FILES;
    const res = await a.scan_large_files(options);
    if (!res.ok || !res.result) throw new Error(res.error || "扫描失败");
    return res.result;
  },

  async previewLargeFiles(paths: string[]): Promise<LargeFilePreview> {
    const a = await waitForApi();
    if (!a?.preview_large_files) {
      const files = MOCK_LARGE_FILES.files.filter((f) => paths.includes(f.path));
      return { files, blocked: [], total_bytes: files.reduce((sum, f) => sum + f.size_bytes, 0), truncated: false };
    }
    const res = await a.preview_large_files(paths);
    return res.preview;
  },

  async deleteLargeFiles(paths: string[], mode: "recycle" | "permanent") {
    const a = await waitForApi();
    if (!a?.delete_large_files) {
      const lines = ["===== 开始删除大文件 =====", "已删除大文件(recycle): C:\\Users\\Demo\\Downloads\\movie-archive.mkv", "大文件删除任务结束。"];
      let i = 0;
      const t = setInterval(() => {
        window.__onLog?.(lines[i]);
        if (++i >= lines.length) {
          clearInterval(t);
          window.__onDone?.({ summary: [{ deleted_count: paths.length }], large_done: true });
        }
      }, 500);
      return { ok: true, started: paths.length };
    }
    return a.delete_large_files(paths, mode);
  },

  async openFileLocation(path: string) {
    const a = await waitForApi();
    return a?.open_file_location?.(path);
  },

  async hasPending(): Promise<boolean> {
    const a = await waitForApi();
    if (!a?.has_pending) return false;
    const res = await a.has_pending();
    return !!res?.pending;
  },

  async runPendingCleanup() {
    const a = await waitForApi();
    return a?.run_pending_cleanup?.();
  },

  async learnRule(appId: string) {
    const a = await waitForApi();
    if (!a?.learn_rule) {
      return { ok: true, profile: { id: "demo", label: "示例" }, counts: { processes: 1, services: 1, data_dirs: 1 } };
    }
    return a.learn_rule(appId);
  },

  async openRules() {
    const a = await waitForApi();
    return a?.open_rules?.();
  },

  async openLog() {
    const a = await waitForApi();
    return a?.open_log();
  },

  async openBackups() {
    const a = await waitForApi();
    return a?.open_backups();
  },

  isMock,
};
