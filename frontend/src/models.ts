// Data shared by the API client and Vue components. Timestamps from SQLite are UTC.
export type TextPolicy = { max_file_mb: number; encoding: string; auto_detect: boolean }
export type PdfPolicy = {
  timeout_seconds: number
  recycle_mb: number
  max_memory_mb: number
  max_documents: number
  max_file_mb: number
}
export type LocalAgent = {
  name: string
  default: boolean
  version: string
  text_extractor_version: string
  diagnostics: { active: boolean; expires_at: number | null }
  pdf_versions: { pymupdf: string | null; mupdf: string | null }
  pdf_policy: PdfPolicy
  text_policy: TextPolicy
}
export type ScanInfo = {
  state: string
  error: string | null
  created_at: string
  started_at: string | null
  completed_at: string | null
  files_seen: number | null
  files_processed: number | null
  progress_phase: string | null
  duration_seconds: number | null
}
export type SourceSummary = {
  total: number
  text: number
  metadata: number
  unsupported_encoding: number
  encoding_uncertain: number
  text_detected: number
  too_large: number
  pdf_no_text: number
  pdf_encrypted: number
  pdf_invalid: number
  pdf_error: number
  pdf_timeout: number
  pdf_memory_limit: number
  pdf_limit: number
  other: number
  latest: ScanInfo | null
  last_success: string | null
}
export type Source = {
  pending_scan?: { job_id: number; directories: string[]; prepared_at: string; approved: boolean } | null
  text_policy_override?: TextPolicy | null
  pdf_policy_override?: PdfPolicy | null
  id: number
  name: string
  path: string
  extensions: string
  published: number
  summary?: SourceSummary | null
}
export type Job = ScanInfo & { id: number; source_id: number; name: string; scan_mode: string | null }
export type Retired = {
  id: number
  name: string | null
  path: string | null
  state: string | null
  error: string | null
}
export type Cleanup = { id: number; source_id: number; state: string; error: string | null }
export type Hit = {
  source: string
  path: string
  name: string
  extension: string
  excerpt_parts: { text: string; marked: boolean }[]
  token: string
}
export type Folder = { name: string; path: string }
export type Capabilities = {
  engine: string
  engine_id: string
  version: string
  revision: string | null
  schema_version: number | null
  text: boolean
  semantic: boolean
  notification: boolean
  delegation: boolean
  remote_agents: boolean
  extractors: string[]
  other_files?: string
}
export type Inventory = {
  path: string
  status: 'running' | 'done' | 'partial' | 'cancelled' | 'failed'
  files: number
  bytes: number
  errors: number
  skipped_links: number
  types: { extension: string; count: number; bytes: number }[]
}
