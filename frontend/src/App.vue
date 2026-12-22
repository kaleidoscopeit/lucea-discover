<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import PdfPolicyForm from './PdfPolicyForm.vue'
import TextPolicyForm from './TextPolicyForm.vue'
import DocumentExplorer from './DocumentExplorer.vue'
import SearchControls from './SearchControls.vue'
import { formatSize, displayPath } from './format'
import LanguageSelector from './LanguageSelector.vue'
import { useI18n } from 'vue-i18n'
import { apiError } from './i18n'
import { onSessionExpired, requestJson, resetSessionRequests } from './session'
import SourceScan from './SourceScan.vue'
import ActivityPanel from './ActivityPanel.vue'
import AgentPanel from './AgentPanel.vue'
import EnginePanel from './EnginePanel.vue'
import { emptyFilters, extensions, toggleExtension } from './filters'
import type {
  TextPolicy,
  PdfPolicy,
  LocalAgent,
  Source,
  Job,
  Retired,
  Cleanup,
  Hit,
  Folder,
  Capabilities,
  Inventory
} from './models'
const { t, locale } = useI18n()
const guiVersion = __LUCEA_GUI_VERSION__
const authenticated = ref(false),
  initialized = ref(true),
  csrf = ref(''),
  username = ref(''),
  password = ref('')
const sources = ref<Source[]>([]),
  jobs = ref<Job[]>([]),
  cleanups = ref<Cleanup[]>([]),
  retired = ref<Retired[]>([]),
  hits = ref<Hit[]>([]),
  unavailable = ref<{ name: string; reason: string }[]>([])
const active = ref<'overview' | 'search' | 'sources' | 'activity' | 'engine' | 'agents' | 'documents'>(
    'overview'
  ),
  query = ref(''),
  searched = ref(false),
  busy = ref(false),
  error = ref(''),
  notice = ref('')
const dialog = ref<'source' | 'browse' | 'remove' | 'retired-cleanup' | 'preview' | 'agent' | null>(null),
  editId = ref<number | null>(null),
  removeId = ref<number | null>(null)
const selectedSource = ref<Source | null>(null)
function openDocuments(source: Source) {
  selectedSource.value = source
  active.value = 'documents'
}
const capabilities = ref<Capabilities | null>(null)
const localAgent = ref<LocalAgent | null>(null)
const agentDraft = ref<PdfPolicy>(),
  sourcePolicy = ref<PdfPolicy>(),
  customPolicy = ref(false)
const textDraft = ref<TextPolicy>(),
  sourceTextPolicy = ref<TextPolicy>(),
  customTextPolicy = ref(false)
const preview = ref<Hit | null>(null),
  purgeOnRemove = ref(false)
const searchFilters = ref(emptyFilters()),
  appliedSearchFilters = ref(emptyFilters()),
  appliedQuery = ref('')
const form = ref({ name: '', path: '.', extensions: '' }),
  folders = ref<Folder[]>([]),
  folderPath = ref('.'),
  parent = ref<string | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined
let pollingEnabled = false
let inventoryTimer: ReturnType<typeof setTimeout> | undefined
const inventory = ref<Inventory | null>(null),
  inventoryBusy = ref(false)
const sizeLabel = (n: number) => formatSize(n, locale.value)
const inventoryVisible = computed(() => inventory.value && (form.value.path || '.') === inventory.value.path)
const selectedExtensions = computed(() => extensions(form.value.extensions))
function toggleExt(ext: string) {
  form.value.extensions = toggleExtension(form.value.extensions, ext)
}

async function updateInventory(action?: 'start' | 'cancel') {
  if (inventoryTimer) clearTimeout(inventoryTimer)
  inventoryBusy.value = true
  try {
    const path = '/api/inventory' + (action ? '/' + action : '')
    inventory.value = await api<Inventory>(
      path,
      action === 'start' ? { path: form.value.path || '.' } : action ? {} : undefined
    )
    if (inventory.value.status === 'running') inventoryTimer = setTimeout(() => updateInventory(), 1000)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    inventoryBusy.value = false
  }
}
function chooseFolder() {
  form.value.path = folderPath.value
  dialog.value = 'source'
}
async function api<T>(path: string, data?: object): Promise<T> {
  return requestJson<T>(path, {
    method: data ? 'POST' : 'GET',
    headers: data ? { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf.value } : {},
    body: data ? JSON.stringify(data) : undefined
  })
}
async function refresh() {
  if (!authenticated.value) return
  try {
    // Capabilities stay constant for this session. Poll only mutable state.
    capabilities.value ??= await api<Capabilities>('/api/capabilities')
    const [result, agent] = await Promise.all([
      api<{ sources: Source[]; jobs: Job[]; cleanups: Cleanup[]; retired: Retired[] }>('/api/sources'),
      api<LocalAgent>('/api/local-agent')
    ])
    sources.value = result.sources
    jobs.value = result.jobs
    cleanups.value = result.cleanups
    retired.value = result.retired
    localAgent.value = agent
  } catch (e) {
    error.value = (e as Error).message
  }
}
// Clear session-bound links and drafts before another administrator can sign in.
function clearSession() {
  resetSessionRequests()
  authenticated.value = false
  initialized.value = true
  csrf.value = ''
  username.value = ''
  password.value = ''
  sources.value = []
  jobs.value = []
  cleanups.value = []
  retired.value = []
  hits.value = []
  unavailable.value = []
  selectedSource.value = null
  active.value = 'overview'
  query.value = ''
  searched.value = false
  appliedQuery.value = ''
  searchFilters.value = emptyFilters()
  appliedSearchFilters.value = { ...searchFilters.value }
  capabilities.value = null
  localAgent.value = null
  agentDraft.value = sourcePolicy.value = undefined
  textDraft.value = sourceTextPolicy.value = undefined
  preview.value = null
  dialog.value = null
  form.value = { name: '', path: '.', extensions: '' }
  folders.value = []
  folderPath.value = '.'
  parent.value = null
  editId.value = null
  removeId.value = null
  inventory.value = null
  inventoryBusy.value = false
  customPolicy.value = false
  customTextPolicy.value = false
  purgeOnRemove.value = false
  busy.value = false
  error.value = ''
  notice.value = ''
  if (timer) clearTimeout(timer)
  if (inventoryTimer) clearTimeout(inventoryTimer)
}
async function login() {
  busy.value = true
  error.value = ''
  try {
    const r = await api<{ csrf: string }>('/api/login', {
      username: username.value,
      password: password.value
    })
    csrf.value = r.csrf
    authenticated.value = true
    initialized.value = true
    password.value = ''
    await refresh()
    schedulePoll()
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
async function logout() {
  try {
    await api('/api/logout', {})
    clearSession()
  } catch (e) {
    if (authenticated.value) error.value = (e as Error).message
  }
}
function dateOffset(value: string, nextDay = false) {
  if (!value) return 0
  const [year, month, day] = value.split('-').map(Number)
  if (year === undefined || month === undefined || day === undefined) return 0
  return new Date(year, month - 1, day + (nextDay ? 1 : 0)).getTimezoneOffset()
}
async function doSearch() {
  if (!query.value.trim()) return
  busy.value = true
  searched.value = true
  active.value = 'search'
  hits.value = []
  unavailable.value = []
  appliedQuery.value = ''
  error.value = ''
  try {
    const params = new URLSearchParams({
      q: query.value,
      ...searchFilters.value,
      offset_from: String(dateOffset(searchFilters.value.date_from)),
      offset_to: String(dateOffset(searchFilters.value.date_to, true))
    })
    const r = await api<{ hits: Hit[]; unavailable: { name: string; reason: string }[] }>(
      '/api/search?' + params
    )
    hits.value = r.hits
    unavailable.value = r.unavailable
    appliedQuery.value = query.value
    appliedSearchFilters.value = { ...searchFilters.value }
    searched.value = true
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
function openSource(source?: Source) {
  if (!localAgent.value) return
  editId.value = source?.id ?? null
  form.value = { name: source?.name ?? '', path: source?.path ?? '.', extensions: source?.extensions ?? '' }
  // Edit copies so cancelling the modal leaves inherited defaults unchanged.
  customPolicy.value = !!source?.pdf_policy_override
  customTextPolicy.value = !!source?.text_policy_override
  sourcePolicy.value = { ...(source?.pdf_policy_override ?? localAgent.value.pdf_policy) }
  sourceTextPolicy.value = { ...(source?.text_policy_override ?? localAgent.value.text_policy) }
  dialog.value = 'source'
}
function configureAgent() {
  if (!localAgent.value) return
  agentDraft.value = { ...localAgent.value.pdf_policy }
  textDraft.value = { ...localAgent.value.text_policy }
  dialog.value = 'agent'
}
async function submit(path: string, data: object, message = '') {
  busy.value = true
  error.value = ''
  try {
    await api(path, data)
    if (message) {
      notice.value = message
      dialog.value = null
    }
    await refresh()
    schedulePoll()
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
function saveAgent() {
  return submit(
    '/api/local-agent/policies',
    { pdf_policy: agentDraft.value, text_policy: textDraft.value },
    t('dynamic.local_agent_configuration_saved_will_be_applied_to_futu')
  )
}
function setDiagnostics(enabled: boolean) {
  return submit('/api/diagnostics', { enabled })
}
async function browse(path: string) {
  try {
    const r = await api<{ path: string; parent: string | null; folders: Folder[] }>('/api/browse', { path })
    folderPath.value = r.path
    parent.value = r.parent
    folders.value = r.folders
    dialog.value = 'browse'
  } catch (e) {
    error.value = (e as Error).message
  }
}
function save() {
  const { name, path, extensions } = form.value
  const editing = editId.value !== null
  return submit(
    editing ? '/api/update' : '/api/sources',
    {
      name,
      extensions,
      ...(editing ? { id: editId.value } : { path }),
      pdf_policy: customPolicy.value ? sourcePolicy.value : null,
      text_policy: customTextPolicy.value ? sourceTextPolicy.value : null
    },
    t(editing ? 'dynamic.updated_source' : 'dynamic.source_added')
  )
}
function scan(id: number) {
  return submit('/api/scan', { id }, t('dynamic.scan_added_to_queue'))
}
function approveScan(source: Source) {
  if (!source.pending_scan || !window.confirm(t('ui.approve_scan_confirm'))) return
  return submit('/api/approve-scan', { id: source.id, job_id: source.pending_scan.job_id })
}
function confirmRemoval(id: number, retired = false) {
  removeId.value = id
  purgeOnRemove.value = false
  dialog.value = retired ? 'retired-cleanup' : 'remove'
}

function remove() {
  return submit(
    '/api/remove',
    { id: removeId.value, purge: purgeOnRemove.value },
    t(purgeOnRemove.value ? 'dynamic.source_removed_cleanup_queued' : 'dynamic.source_removed')
  )
}
function cleanupRetired() {
  return submit('/api/cleanup-retired', { id: removeId.value }, t('dynamic.deleting_trailing_indexes'))
}

// History contains only the latest 20 jobs. Count active work on the sources themselves.
const activeJobs = computed(
  () =>
    sources.value.filter((source) =>
      source.pending_scan
        ? source.pending_scan.approved
        : ['queued', 'running'].includes(source.summary?.latest?.state ?? '')
    ).length
)
const sourceState = (s: Source) => {
  if (s.pending_scan) return s.pending_scan.approved ? t('ui.approval_publishing') : t('ui.approval_waiting')
  const state = s.summary?.latest?.state
  if (state === 'queued') return t('dynamic.queued')
  if (state === 'running') return t('dynamic.scanning')
  if (state === 'failed') return t('dynamic.scan_failed')
  return s.published ? t('dynamic.indexed') : t('dynamic.to_be_scanned')
}
const sourceStateClass = (s: Source) => {
  const state = s.summary?.latest?.state
  return state === 'failed'
    ? 'failed'
    : state === 'queued' || state === 'running'
      ? 'running'
      : s.published
        ? 'done'
        : ''
}
const previewKind = computed(() => {
  const e = preview.value?.extension.toLowerCase() ?? ''
  if (e === 'pdf') return 'pdf'
  if (['txt', 'log', 'md', 'csv'].includes(e)) return 'text'
  if (['png', 'jpg', 'jpeg', 'gif', 'webp'].includes(e)) return 'image'
  return 'unsupported'
})
function openPreview(hit: Hit) {
  preview.value = hit
  dialog.value = 'preview'
}
function schedulePoll() {
  if (!pollingEnabled) return
  if (timer) clearTimeout(timer)
  const active =
    authenticated.value &&
    document.visibilityState === 'visible' &&
    (activeJobs.value > 0 || cleanups.value.some((c) => c.state === 'queued' || c.state === 'running'))
  timer = setTimeout(poll, active ? 5000 : 30000)
}
async function poll() {
  if (document.visibilityState === 'visible' && authenticated.value) await refresh()
  schedulePoll()
}
function onVisibilityChange() {
  if (document.visibilityState === 'visible' && authenticated.value) void refresh().finally(schedulePoll)
  else schedulePoll()
}
onMounted(async () => {
  pollingEnabled = true
  onSessionExpired(clearSession)
  document.addEventListener('visibilitychange', onVisibilityChange)
  try {
    const s = await api<{ authenticated: boolean; initialized: boolean; csrf: string | null }>('/api/session')
    authenticated.value = s.authenticated
    initialized.value = s.initialized
    csrf.value = s.csrf || ''
    await refresh()
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    schedulePoll()
  }
})
onUnmounted(() => {
  onSessionExpired(null)
  resetSessionRequests()
  pollingEnabled = false
  document.removeEventListener('visibilitychange', onVisibilityChange)
  if (timer) clearTimeout(timer)
  if (inventoryTimer) clearTimeout(inventoryTimer)
})
</script>
<template>
  <div v-if="!authenticated" class="auth-shell">
    <section class="auth-card">
      <div class="brand brand-dark">
        <span class="brand-mark">
          <b>L</b>
          <i></i>
        </span>
        <span>
          lucea
          <small>DISCOVER</small>
        </span>
      </div>
      <div class="eyebrow">{{ t('login.eyebrow') }}</div>
      <h1>{{ t('login.title') }}</h1>
      <p>{{ t('login.description') }}</p>
      <form @submit.prevent="login">
        <label>
          {{ t('login.username') }}
          <input v-model="username" autocomplete="username" required />
        </label>
        <label>
          {{ t('login.password') }}
          <input
            v-model="password"
            type="password"
            :autocomplete="initialized ? 'current-password' : 'new-password'"
            minlength="12"
            required
          />
        </label>
        <button class="primary wide" :disabled="busy">
          {{ t(initialized ? 'login.signIn' : 'login.createAdmin') }}
          <span>→</span>
        </button>
      </form>
      <p v-if="error" class="alert error">{{ error }}</p>
      <LanguageSelector />
    </section>
    <aside class="auth-art">
      <div class="art-orbit orbit-one"></div>
      <div class="art-orbit orbit-two"></div>
      <div class="art-sun"></div>
      <div class="art-copy">
        <p>{{ t('login.artHeading') }}</p>
      </div>
    </aside>
  </div>
  <div v-else class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <span class="brand-mark">
          <b>L</b>
          <i></i>
        </span>
        <span>
          lucea
          <small>DISCOVER</small>
        </span>
      </div>
      <nav>
        <button :class="{ selected: active === 'overview' }" @click="active = 'overview'">
          <span class="nav-icon">◫</span>
          {{ $t('ui.overview') }}
        </button>
        <button :class="{ selected: active === 'search' }" @click="active = 'search'">
          <span class="nav-icon">⌕</span>
          {{ $t('ui.search') }}
        </button>
        <button
          :class="{ selected: active === 'sources' || active === 'documents' }"
          @click="active = 'sources'"
        >
          <span class="nav-icon">▱</span>
          {{ $t('ui.sources') }}
          <em>{{ sources.length }}</em>
        </button>
        <button :class="{ selected: active === 'activity' }" @click="active = 'activity'">
          <span class="nav-icon">◷</span>
          {{ $t('ui.activities') }}
          <em v-if="activeJobs">{{ activeJobs }}</em>
        </button>
        <button :class="{ selected: active === 'engine' }" @click="active = 'engine'">
          <span class="nav-icon">⚙</span>
          Engine
        </button>
        <button v-if="localAgent" :class="{ selected: active === 'agents' }" @click="active = 'agents'">
          <span class="nav-icon">◇</span>
          {{ $t('ui.agents') }}
        </button>
      </nav>
      <div class="sidebar-version" :title="$t('ui.gui_version')">
        <span>{{ $t('ui.gui_version') }}</span>
        <b>{{ guiVersion }}</b>
      </div>
    </aside>
    <div class="workspace">
      <header class="topbar">
        <div>
          <strong>
            {{
              active === 'overview'
                ? $t('dynamic.overview')
                : active === 'search'
                  ? $t('dynamic.search')
                  : active === 'sources'
                    ? $t('dynamic.sources')
                    : active === 'documents'
                      ? $t('dynamic.documents')
                      : active === 'engine'
                        ? 'Engine'
                        : active === 'agents'
                          ? $t('dynamic.agents')
                          : $t('dynamic.activities')
            }}
          </strong>
        </div>
        <div class="top-right">
          <details class="user-menu" @keydown.esc="($event.currentTarget as HTMLDetailsElement).open = false">
            <summary class="avatar" :aria-label="$t('ui.user_settings')" :title="$t('ui.user_settings')">
              <span class="user-icon" aria-hidden="true"></span>
            </summary>
            <div class="user-menu-panel">
              <LanguageSelector />
              <button class="user-menu-logout" @click="logout">
                {{ $t('ui.sign_out') }}
              </button>
            </div>
          </details>
        </div>
      </header>
      <main>
        <div v-if="error" class="alert error" role="alert">
          {{ error }}
          <button @click="error = ''">×</button>
        </div>
        <div v-if="notice" class="alert success">
          {{ notice }}
          <button @click="notice = ''">×</button>
        </div>
        <Transition name="page" mode="out-in">
          <div :key="active">
            <template v-if="active === 'overview' || active === 'search'">
              <div v-if="active === 'overview'" class="intro">
                <div>
                  <div class="eyebrow">
                    <span></span>
                    {{ $t('ui.welcome_to_lucea') }}
                  </div>
                  <h1>
                    {{ $t('ui.everything_in_its_place') }}
                    <span class="accent">.</span>
                  </h1>
                  <p>{{ $t('ui.your_archive_is_easier_to_explore_one_search_at_a_time') }}</p>
                </div>
              </div>
              <section class="search-hero" :class="{ 'search-compact': active === 'search' }">
                <div v-if="active === 'overview'" class="hero-copy">
                  <h2>{{ $t('ui.what_are_you_looking_for') }}</h2>
                  <p>{{ $t('ui.search_your_source_documents_by_words') }}</p>
                </div>
                <form class="search-form" @submit.prevent="doSearch">
                  <span class="search-icon">⌕</span>
                  <input
                    v-model="query"
                    :aria-label="$t('ui.search_documents')"
                    :placeholder="$t('ui.try_searching_for_a_word')"
                    maxlength="200"
                  />
                  <button :disabled="busy">
                    {{ $t('ui.search_2') }}
                    <span>↗</span>
                  </button>
                </form>
                <SearchControls v-if="localAgent" v-model="searchFilters" :sources="sources" />

                <div v-if="active === 'overview'" class="hero-circles"></div>
              </section>
              <section v-if="active === 'search' && searched" class="panel results">
                <div class="section-heading">
                  <div>
                    <span class="eyebrow muted">{{ $t('ui.text_search') }}</span>
                    <h2>
                      {{ $t('ui.results') }}
                      <span class="count">{{ hits.length }}</span>
                    </h2>
                    <p v-if="appliedQuery" class="results-context">
                      {{ $t('ui.for') }}{{ appliedQuery }}»
                      <template
                        v-if="
                          appliedSearchFilters.source ||
                          appliedSearchFilters.folder ||
                          appliedSearchFilters.extensions ||
                          appliedSearchFilters.date_from ||
                          appliedSearchFilters.date_to
                        "
                      >
                        {{ $t('ui.filters_applied') }}
                      </template>
                    </p>
                  </div>
                  <button class="text-button" @click="active = 'overview'">
                    {{ $t('ui.back_to_overview') }}
                  </button>
                </div>
                <p v-if="unavailable.length" class="alert warning">
                  {{ $t('ui.source_status') }}
                  {{ unavailable.map((item) => `${item.name} (${t(`status.${item.reason}`)})`).join(', ') }}
                </p>
                <div v-if="busy" class="empty">{{ $t('ui.search_in_progress') }}</div>
                <div v-else-if="!hits.length && !error" class="empty">{{ $t('ui.no_results_found') }}</div>
                <div v-for="(hit, i) in hits" :key="i" class="result-row">
                  <span class="file-icon">▤</span>
                  <div class="result-content">
                    <b>{{ hit.name }}{{ hit.extension ? '.' + hit.extension : '' }}</b>
                    <small>{{ hit.source }} · {{ displayPath(hit.path) }}</small>
                    <p v-if="hit.excerpt_parts.length" class="excerpt">
                      <template v-for="(part, index) in hit.excerpt_parts" :key="index">
                        <mark v-if="part.marked">{{ part.text }}</mark>
                        <template v-else>{{ part.text }}</template>
                      </template>
                    </p>
                  </div>
                  <div class="result-actions">
                    <button @click="openPreview(hit)">{{ $t('ui.preview') }}</button>
                    <a :href="`/api/file?token=${encodeURIComponent(hit.token)}`">{{ $t('ui.download') }}</a>
                  </div>
                </div>
              </section>
              <template v-if="active === 'overview'">
                <div class="section-heading section-gap">
                  <div>
                    <h2>{{ $t('ui.overview') }}</h2>
                  </div>
                </div>
                <div class="summary-grid">
                  <button class="summary-card" @click="active = 'sources'">
                    <div class="card-top">
                      <span class="round-icon ochre">▱</span>
                      <span class="card-arrow">↗</span>
                    </div>
                    <strong>{{ sources.length }}</strong>
                    <b>{{ $t('ui.sources') }}</b>
                    <small>{{ $t('ui.folders_added_to_your_archive') }}</small>
                  </button>
                  <button class="summary-card" @click="active = 'activity'">
                    <div class="card-top">
                      <span class="round-icon sage">◷</span>
                      <span class="card-arrow">↗</span>
                    </div>
                    <strong>{{ activeJobs }}</strong>
                    <b>{{ $t('ui.activities_in_progress') }}</b>
                    <small>{{ $t('ui.scans_queued_or_in_process') }}</small>
                  </button>
                  <div class="summary-card">
                    <div class="card-top">
                      <span class="round-icon clay">✳</span>
                      <span class="soon">{{ $t('ui.coming_soon') }}</span>
                    </div>
                    <strong class="card-dash">—</strong>
                    <b>{{ $t('ui.semantic_search') }}</b>
                    <small>{{ $t('ui.find_content_by_meaning') }}</small>
                  </div>
                </div>
                <section class="panel section-gap">
                  <div class="section-heading">
                    <div>
                      <h2>{{ $t('ui.your_sources') }}</h2>
                    </div>
                    <button class="outline" @click="active = 'sources'">
                      {{ $t('ui.manage_sources') }}
                      <span>↗</span>
                    </button>
                  </div>
                  <div v-if="!sources.length" class="empty">
                    {{ $t('ui.no_sources_added_start_by_choosing_a_folder') }}
                  </div>
                  <div v-for="s in sources.slice(0, 4)" :key="s.id" class="source-row">
                    <span class="folder-icon">▱</span>
                    <div class="source-title">
                      <b>{{ s.name }}</b>
                      <small>{{ displayPath(s.path) }}</small>
                    </div>
                    <span class="pill">{{ s.extensions || $t('dynamic.all_extensions') }}</span>
                    <button class="text-button" @click="active = 'sources'">{{ $t('ui.open') }}</button>
                  </div>
                </section>
              </template>
              <section v-if="active === 'search' && !searched" class="panel results">
                <div class="empty">{{ $t('ui.enter_a_word_to_start_the_search') }}</div>
              </section>
            </template>
            <template v-if="active === 'sources'">
              <div class="page-title">
                <div>
                  <div class="eyebrow">
                    <span></span>
                    {{ $t('ui.your_archive_2') }}
                  </div>
                  <h1>
                    {{ $t('ui.sources') }}
                    <span class="accent">.</span>
                  </h1>
                  <p>{{ $t('ui.choose_the_folders_to_make_searchable') }}</p>
                </div>
                <button class="primary" @click="openSource()" :disabled="!localAgent">
                  {{ $t('ui.add_source') }}
                </button>
              </div>
              <section class="panel">
                <div class="section-heading">
                  <div>
                    <span class="eyebrow muted">{{ $t('ui.configured_folders') }}</span>
                    <h2>
                      {{ $t('ui.your_sources') }}
                      <span class="count">{{ sources.length }}</span>
                    </h2>
                  </div>
                </div>
                <div v-if="!sources.length" class="empty">{{ $t('ui.no_sources_added') }}</div>
                <article v-for="s in sources" :key="s.id" class="source-card">
                  <div class="source-card-head">
                    <span class="folder-icon">▱</span>
                    <div class="source-title">
                      <b>{{ s.name }}</b>
                      <small>{{ displayPath(s.path) }}</small>
                    </div>
                    <span class="pill" :class="sourceStateClass(s)">{{ sourceState(s) }}</span>
                  </div>
                  <div v-if="s.summary && s.published" class="source-stats">
                    <div>
                      <strong>{{ s.summary.total.toLocaleString(locale) }}</strong>
                      <span>{{ $t('ui.indexed_files') }}</span>
                    </div>
                    <div>
                      <strong>{{ s.summary.text.toLocaleString(locale) }}</strong>
                      <span>{{ $t('ui.searchable_content') }}</span>
                    </div>
                    <div>
                      <strong>{{ (s.summary.total - s.summary.text).toLocaleString(locale) }}</strong>
                      <span>{{ $t('ui.name_only') }}</span>
                    </div>
                  </div>
                  <SourceScan :source="s" :busy="busy" @approve="approveScan(s)" />
                  <div class="row-actions source-actions">
                    <button
                      :disabled="
                        ['queued', 'running'].includes(s.summary?.latest?.state || '') && !s.pending_scan
                      "
                      @click="scan(s.id)"
                    >
                      {{ $t('ui.scan') }}
                    </button>
                    <button v-if="localAgent" @click="openDocuments(s)">
                      {{ $t('ui.explore_documents') }}
                    </button>
                    <button @click="openSource(s)">{{ $t('ui.edit') }}</button>
                    <button @click="confirmRemoval(s.id)" :aria-label="$t('ui.remove_source')">×</button>
                  </div>
                </article>
              </section>
              <section v-if="retired.length" class="panel section-gap">
                <div class="section-heading">
                  <div>
                    <span class="eyebrow muted">{{ $t('ui.storage') }}</span>
                    <h2>
                      {{ $t('ui.indexes_of_removed_sources') }}
                      <span class="count">{{ retired.length }}</span>
                    </h2>
                  </div>
                </div>
                <p>{{ $t('ui.these_indexes_remained_on_disk_after_the_sources_were_r') }}</p>
                <div v-for="r in retired" :key="r.id" class="source-row">
                  <span class="folder-icon">▱</span>
                  <div class="source-title">
                    <b>{{ r.name || $t('status.source', { id: r.id }) }}</b>
                    <small>
                      {{
                        r.path
                          ? displayPath(r.path)
                          : $t('dynamic.name_and_path_not_available_for_this_previously_removed')
                      }}
                    </small>
                    <small v-if="r.error">{{ apiError({ error_code: r.error }) }}</small>
                  </div>
                  <button
                    class="outline"
                    :disabled="r.state === 'queued' || r.state === 'running'"
                    @click="confirmRemoval(r.id, true)"
                  >
                    {{
                      r.state === 'queued' || r.state === 'running'
                        ? $t('dynamic.cleaning_in_progress')
                        : $t('dynamic.delete_indexes')
                    }}
                  </button>
                </div>
              </section>
              <div class="info-note">
                <span>✳</span>
                <div>
                  <b>{{ $t('ui.semantic_search_is_coming') }}</b>
                  <br />
                  {{ $t('ui.for_now_you_can_search_for_words_in_your_source_files') }}
                </div>
              </div>
            </template>
            <DocumentExplorer
              v-if="active === 'documents' && selectedSource"
              :source="selectedSource"
              @back="active = 'sources'"
            />
            <AgentPanel
              v-if="active === 'agents'"
              :local-agent="localAgent"
              :busy="busy"
              @configure="configureAgent"
              @diagnostics="setDiagnostics"
            />
            <EnginePanel v-if="active === 'engine'" :capabilities="capabilities" />
            <ActivityPanel
              v-if="active === 'activity'"
              :jobs="jobs"
              :cleanups="cleanups"
              @refresh="refresh"
            />
          </div>
        </Transition>
        <footer>
          <span>{{ $t('ui.lucea_search') }}</span>
        </footer>
      </main>
    </div>
  </div>
  <div v-if="dialog" class="overlay" @click.self="dialog = null">
    <section class="modal" role="dialog" aria-modal="true">
      <div v-if="error" class="alert error" role="alert">
        {{ error }}
        <button @click="error = ''">×</button>
      </div>
      <template v-if="dialog === 'source'">
        <div class="modal-head">
          <div>
            <span class="eyebrow muted">{{ $t('ui.your_archive_2') }}</span>
            <h2>{{ editId ? $t('dynamic.edit_source') : $t('dynamic.new_source') }}</h2>
          </div>
          <button class="close" @click="dialog = null">×</button>
        </div>
        <p>{{ $t('ui.define_a_folder_and_the_files_you_want_to_make_searchab') }}</p>
        <details class="context-guide">
          <summary>{{ $t('ui.how_sources_work') }}</summary>
          <p>{{ $t('ui.lucea_reads_files_from_the_selected_folder_and_maintains') }}</p>
        </details>
        <form @submit.prevent="save">
          <label>
            {{ $t('ui.source_name') }}
            <input
              v-model="form.name"
              :placeholder="$t('ui.e_g_household_documents')"
              maxlength="120"
              required
            />
          </label>
          <label>
            {{ $t('ui.folder') }}
            <div class="path-field">
              <input v-model="form.path" :readonly="!!editId" :placeholder="$t('ui.select_a_folder')" />
              <button v-if="!editId" type="button" @click="browse(form.path)">{{ $t('ui.browse') }}</button>
            </div>
          </label>
          <div class="inventory">
            <div class="inventory-head">
              <div>
                <b>{{ $t('ui.contents_of_the_folder') }}</b>
                <small>{{ $t('ui.count_includes_subfolders_excluding_compressed_archives') }}</small>
              </div>
              <button
                v-if="inventory?.status !== 'running'"
                class="outline"
                type="button"
                :disabled="inventoryBusy"
                @click="updateInventory('start')"
              >
                {{ $t('ui.analyze') }}
              </button>
              <button v-else class="outline" type="button" @click="updateInventory('cancel')">
                {{ $t('ui.stop') }}
              </button>
            </div>
            <p v-if="inventory?.status === 'running' && !inventoryVisible" class="inventory-note">
              {{ $t('ui.another_folder_is_being_scanned') }}
            </p>
            <template v-if="inventoryVisible && inventory">
              <p class="inventory-summary">
                <b>{{ inventory.files.toLocaleString(locale) }}</b>
                {{ $t('ui.files') }}
                {{ sizeLabel(inventory.bytes) }}
                <span v-if="inventory.status === 'running'">{{ $t('ui.analysis_in_progress') }}</span>
                <span v-else-if="inventory.status === 'cancelled'">
                  {{ $t('ui.analysis_interrupted_partial_data') }}
                </span>
                <span v-else-if="inventory.status === 'partial'">{{ $t('ui.partial_analysis') }}</span>
                <span v-else-if="inventory.status === 'failed'">{{ $t('ui.analysis_failed') }}</span>
              </p>
              <p v-if="inventory.errors || inventory.skipped_links" class="inventory-note">
                {{ inventory.errors }} {{ $t('ui.elements_not_readable') }} {{ inventory.skipped_links }}
                {{ $t('ui.symbolic_links_ignored') }}
              </p>
              <div v-if="inventory.types.length" class="inventory-list">
                <div v-for="item in inventory.types" :key="item.extension" class="inventory-row">
                  <label>
                    <input
                      v-if="item.extension && /^[a-z0-9][a-z0-9_+-]{0,19}$/.test(item.extension)"
                      type="checkbox"
                      :checked="selectedExtensions.includes(item.extension)"
                      @change="toggleExt(item.extension)"
                    />
                    <span>{{ item.extension ? '.' + item.extension : $t('dynamic.without_extension') }}</span>
                  </label>
                  <span>{{ item.count.toLocaleString(locale) }} · {{ sizeLabel(item.bytes) }}</span>
                </div>
              </div>
              <small v-if="inventory.types.length" class="inventory-note">
                {{ $t('ui.select_the_desired_extensions_if_you_don_t_select_anyth') }}
              </small>
            </template>
          </div>
          <label>
            {{ $t('ui.extensions') }}
            <span class="optional">{{ $t('ui.optional') }}</span>
            <input v-model="form.extensions" placeholder="pdf, txt, docx" />
            <small>{{ $t('ui.leave_blank_to_include_all_extensions') }}</small>
          </label>
          <section v-if="localAgent" class="pdf-policy-section">
            <h3>{{ $t('ui.pdf_extraction_mupdf') }}</h3>
            <p>
              {{ $t('ui.agent') }}
              <b>{{ $t('ui.local_agent_2') }}</b>
              {{ $t('ui.changes_apply_from_the_next_scan') }}
            </p>
            <label class="policy-toggle">
              <input type="checkbox" v-model="customPolicy" />
              {{ $t('ui.customize_for_this_source') }}
            </label>
            <p v-if="!customPolicy" class="small-muted">
              {{ $t('ui.local_agent_values_pdf_up_to') }} {{ localAgent.pdf_policy.max_file_mb }}
              {{ $t('ui.mib') }} {{ localAgent.pdf_policy.timeout_seconds }} {{ $t('ui.s_recycling') }}
              {{ localAgent.pdf_policy.recycle_mb || $t('dynamic.deactivated') }} {{ $t('ui.mib_limit') }}
              {{ localAgent.pdf_policy.max_memory_mb || $t('dynamic.deactivated') }} {{ $t('ui.mib') }}
              {{ localAgent.pdf_policy.max_documents }} {{ $t('ui.pdf_per_process') }}
            </p>
            <PdfPolicyForm v-if="customPolicy && sourcePolicy" v-model="sourcePolicy" />
          </section>
          <section v-if="localAgent" class="pdf-policy-section">
            <h3>{{ $t('ui.extraction_of_text_files') }}</h3>
            <p>
              {{ $t('ui.agent') }}
              <b>{{ $t('ui.local_agent_2') }}</b>
              {{ $t('ui.txt_markdown_csv_log_json_xml_and_html_as_text') }}
            </p>
            <label class="policy-toggle">
              <input type="checkbox" v-model="customTextPolicy" />
              {{ $t('ui.customize_for_this_source') }}
            </label>
            <p v-if="!customTextPolicy" class="small-muted">
              {{ $t('ui.local_agent_values_up_to') }} {{ localAgent.text_policy.max_file_mb }}
              {{ $t('ui.mib') }} {{ localAgent.text_policy.encoding }} {{ $t('ui.detection_on_failure') }}
              {{ localAgent.text_policy.auto_detect ? $t('dynamic.active') : $t('dynamic.deactivated') }}.
            </p>
            <TextPolicyForm v-if="customTextPolicy && sourceTextPolicy" v-model="sourceTextPolicy" />
          </section>
          <div class="modal-actions">
            <button type="button" class="outline" @click="dialog = null">{{ $t('ui.cancel') }}</button>
            <button class="primary" :disabled="busy">
              {{ editId ? $t('dynamic.save_changes') : $t('dynamic.add_source') }} →
            </button>
          </div>
        </form>
      </template>
      <template v-else-if="dialog === 'agent' && agentDraft && textDraft">
        <div class="modal-head">
          <div>
            <span class="eyebrow muted">{{ $t('ui.indexing_agent') }}</span>
            <h2>{{ $t('ui.local_extractors') }}</h2>
          </div>
          <button class="close" @click="dialog = null">×</button>
        </div>
        <p>{{ $t('ui.default_values_for_sources_that_use_the_local_agent_the') }}</p>
        <details class="context-guide">
          <summary>{{ $t('ui.how_these_settings_apply') }}</summary>
          <p>{{ $t('ui.sources_inherit_these_values_unless_they_have_custom_se') }}</p>
        </details>
        <form @submit.prevent="saveAgent">
          <h3>{{ $t('ui.pdf_mupdf') }}</h3>
          <PdfPolicyForm v-model="agentDraft" />
          <h3>{{ $t('ui.text_files') }}</h3>
          <p>{{ $t('ui.txt_markdown_csv_log_json_xml_and_html_as_text_2') }}</p>
          <TextPolicyForm v-model="textDraft" />
          <div class="modal-actions">
            <button type="button" class="outline" @click="dialog = null">{{ $t('ui.cancel') }}</button>
            <button class="primary" :disabled="busy">{{ $t('ui.save') }}</button>
          </div>
        </form>
      </template>
      <template v-else-if="dialog === 'browse'">
        <div class="modal-head">
          <div>
            <span class="eyebrow muted">{{ $t('ui.explore') }}</span>
            <h2>{{ $t('ui.choose_a_folder') }}</h2>
          </div>
          <button class="close" @click="dialog = 'source'">×</button>
        </div>
        <p class="browser-path">{{ displayPath(folderPath) }}</p>
        <div class="folder-list">
          <button v-if="parent !== null" @click="browse(parent)">{{ $t('ui.parent_folder') }}</button>
          <button v-for="f in folders" :key="f.path" @click="browse(f.path)">
            ▱ &nbsp; {{ f.name }}
            <span>›</span>
          </button>
          <p v-if="!folders.length" class="empty">{{ $t('ui.no_subfolders') }}</p>
        </div>
        <div class="modal-actions">
          <button class="outline" @click="dialog = 'source'">{{ $t('ui.back') }}</button>
          <button class="primary" @click="chooseFolder">{{ $t('ui.select_folder') }}</button>
        </div>
      </template>
      <template v-else-if="dialog === 'preview' && preview">
        <div class="modal-head">
          <div>
            <span class="eyebrow muted">{{ $t('ui.preview_2') }}</span>
            <h2>{{ preview.name }}{{ preview.extension ? '.' + preview.extension : '' }}</h2>
          </div>
          <button class="close" :aria-label="$t('ui.close_preview')" @click="dialog = null">×</button>
        </div>
        <p>{{ preview.source }} · {{ displayPath(preview.path) }}</p>
        <div v-if="previewKind === 'image'" class="preview-image">
          <img :src="`/api/file?token=${encodeURIComponent(preview.token)}&view=1`" :alt="preview.name" />
        </div>
        <iframe
          v-else-if="['pdf', 'text'].includes(previewKind)"
          class="preview-frame"
          :src="`/api/file?token=${encodeURIComponent(preview.token)}&view=1`"
          :title="`${$t('ui.preview_2')} ${preview.name}`"
        ></iframe>
        <div v-else class="empty">{{ $t('ui.preview_not_available_for_this_format_you_can_download') }}</div>
        <div class="modal-actions">
          <a
            class="outline link-button"
            :href="`/api/file?token=${encodeURIComponent(preview.token)}&view=1`"
            target="_blank"
            rel="noopener"
          >
            {{ $t('ui.open_in_a_tab') }}
          </a>
          <a class="primary link-button" :href="`/api/file?token=${encodeURIComponent(preview.token)}`">
            {{ $t('ui.download') }}
          </a>
        </div>
      </template>
      <template v-else-if="dialog === 'retired-cleanup'">
        <div class="modal-head">
          <h2>{{ $t('ui.delete_indexes') }}</h2>
          <button class="close" @click="dialog = null">×</button>
        </div>
        <p>{{ $t('ui.all_indexes_of_the_removed_source_will_be_deleted_the_o') }}</p>
        <div class="modal-actions">
          <button class="outline" @click="dialog = null">{{ $t('ui.cancel') }}</button>
          <button class="danger" @click="cleanupRetired">{{ $t('ui.delete_indexes_2') }}</button>
        </div>
      </template>
      <template v-else>
        <div class="modal-head">
          <h2>{{ $t('ui.remove_source_2') }}</h2>
          <button class="close" @click="dialog = null">×</button>
        </div>
        <p>{{ $t('ui.the_source_and_its_history_will_be_removed_the_original') }}</p>
        <label class="purge-choice">
          <input v-model="purgeOnRemove" type="checkbox" />
          {{ $t('ui.also_delete_all_indexes_of_this_source') }}
        </label>
        <p v-if="purgeOnRemove">{{ $t('ui.the_indexes_will_be_dropped_by_the_worker_searching_for') }}</p>
        <div class="modal-actions">
          <button class="outline" @click="dialog = null">{{ $t('ui.cancel') }}</button>
          <button class="danger" @click="remove">{{ $t('ui.remove_source') }}</button>
        </div>
      </template>
    </section>
  </div>
</template>
