export interface AppItem {
  id: string;
  name: string;
  publisher: string;
  version: string;
  install_location: string;
  uninstall_string: string;
  quiet_uninstall_string: string;
  icon: string;
  estimated_size_kb: number;
  reg_path: string;
}

export interface ProcInfo {
  pid: number;
  name: string;
  exe: string;
}

export interface PreviewItem {
  name: string;
  has_official: boolean;
  official_uninstallers?: string[];
  install_roots: string[];
  data_dirs: string[];
  processes: ProcInfo[];
  services: string[];
  launch_plists?: string[];
  reg_path: string;
  will_delete: string[];
  blocked: string[];
  manual_checks?: string[];
  has_psutil: boolean;
}

export interface UninstallOptions {
  official: boolean;
  clean: boolean;
  backup: boolean;
  force_only: boolean;
}

export interface DiskCleanupCategory {
  id: string;
  label: string;
  description: string;
  risk: "低" | "中" | "高" | string;
  size_bytes: number;
  item_count: number;
  paths: string[];
  blocked: string[];
  truncated: boolean;
}

export type DiskCleanupPreview = DiskCleanupCategory;

export interface DiskCleanupSummary {
  id?: string;
  label?: string;
  freed_bytes?: number;
  deleted_count?: number;
  failed_count?: number;
  failed?: Array<{ path: string; error: string }>;
  blocked?: string[];
  error?: string;
}

export interface LargeFileRoot {
  key: string;
  label: string;
  path: string;
}

export interface LargeFileItem {
  path: string;
  name: string;
  dir: string;
  size_bytes: number;
  type: string;
  ext: string;
  modified_ts: number;
  modified: string;
}

export interface LargeFileTypeStat {
  type: string;
  count: number;
  size_bytes: number;
}

export interface LargeFileScanResult {
  roots: string[];
  blocked_roots: Array<{ path: string; reason: string }>;
  files: LargeFileItem[];
  type_stats: LargeFileTypeStat[];
  scanned_files: number;
  scanned_bytes: number;
  min_size_bytes: number;
  top_n: number;
  errors: Array<{ path: string; error: string }>;
}

export interface LargeFilePreview {
  files: LargeFileItem[];
  blocked: Array<{ path: string; reason: string }>;
  total_bytes: number;
  truncated: boolean;
}
