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

declare global {
  // pywebview 注入的桥接 API 类型声明
  interface PyWebviewApi {
    scan(): Promise<{ ok: boolean; apps: AppItem[] }>;
    preview(ids: string[]): Promise<{ ok: boolean; previews: PreviewItem[] }>;
    uninstall(
      ids: string[],
      options: UninstallOptions
    ): Promise<{ ok: boolean; started?: number; error?: string }>;
    scan_disk?(): Promise<{ ok: boolean; categories: DiskCleanupCategory[] }>;
    preview_disk?(ids: string[]): Promise<{ ok: boolean; previews: DiskCleanupPreview[] }>;
    clean_disk?(ids: string[]): Promise<{ ok: boolean; started?: number; error?: string }>;
    large_file_roots?(): Promise<{ ok: boolean; roots: { common: LargeFileRoot[]; drives: LargeFileRoot[] } }>;
    scan_large_files?(options: {
      roots: string[];
      min_size_bytes: number;
      top_n: number;
    }): Promise<{ ok: boolean; result?: LargeFileScanResult; error?: string }>;
    preview_large_files?(paths: string[]): Promise<{ ok: boolean; preview: LargeFilePreview }>;
    delete_large_files?(paths: string[], mode: "recycle" | "permanent"): Promise<{ ok: boolean; started?: number; error?: string }>;
    open_file_location?(path: string): Promise<{ ok: boolean; path?: string; error?: string }>;
    open_log(): Promise<{ ok: boolean; path: string }>;
    open_backups(): Promise<{ ok: boolean; path: string }>;
    has_pending(): Promise<{ ok: boolean; pending: boolean }>;
    run_pending_cleanup(): Promise<{ ok: boolean; pending?: boolean; started?: boolean; error?: string }>;
    learn_rule(appId: string): Promise<{
      ok: boolean;
      error?: string;
      path?: string;
      profile?: { id: string; label: string };
      counts?: { processes: number; services: number; data_dirs: number };
    }>;
    open_rules(): Promise<{ ok: boolean; path: string }>;
  }

  interface Window {
    pywebview?: { api: PyWebviewApi };
    __onLog?: (line: string) => void;
    __onDone?: (payload: { summary: unknown[]; disk_done?: boolean; large_done?: boolean }) => void;
  }
}

// animal-island-ui 自带类型；这里仅为副作用样式导入提供模块声明
declare module "animal-island-ui/style";

export {};
