<script setup lang="ts">
import { ref, computed, onMounted, nextTick } from 'vue'
import { useI18n } from 'vue-i18n'
import { requestJson } from './session'
import { formatSize, formatTimestamp } from './format'
const { t, locale } = useI18n()

import type { Source } from './models'
type Entry = {
  id: number
  path: string
  size: number
  extraction: string
  detected_encoding: string | null
  encoding_confidence: number | null
}
type Detail = Entry & {
  mtime_ns: number
  text_encoding: string | null
  encoding_method: string | null
  extractor: string | null
  text_length: number
  text_chunk: string
  text_offset: number
  text_page_size: number
  token: string
}
type List = {
  source: { name: string; published: number; index_revision: number; indexed_at: string | null }
  summary: { total: number; text: number; name_only: number; issues: number }
  documents: Entry[]
  total: number
  page: number
  page_size: number
}
type Match = { match: boolean; name_match: boolean; body_match: boolean }
const props = defineProps<{ source: Source }>()
const emit = defineEmits<{ back: [] }>()
const filters = computed(() => [
  { id: 'all', label: t('dynamic.all') },
  { id: 'text', label: t('dynamic.searchable_content') },
  { id: 'name_only', label: t('dynamic.name_only') },
  { id: 'issues', label: t('dynamic.to_be_verified') }
])
const filter = ref('all'),
  search = ref(''),
  appliedSearch = ref(''),
  list = ref<List | null>(null),
  detail = ref<Detail | null>(null),
  match = ref<Match | null>(null),
  term = ref(''),
  error = ref(''),
  listBusy = ref(false),
  detailBusy = ref(false),
  matchBusy = ref(false)
const detailPanel = ref<HTMLElement | null>(null)
// Discard late responses when the user changes page or selects another document.
let listRequest = 0,
  detailRequest = 0
const labels = computed<Record<string, string>>(() => ({
  text: t('dynamic.searchable_content'),
  text_detected: t('dynamic.searchable_content_estimated_encoding'),
  metadata: t('dynamic.name_only_format_not_supported'),
  unsupported_encoding: t('dynamic.name_only_encoding_not_supported'),
  encoding_uncertain: t('dynamic.name_only_uncertain_coding'),
  too_large: t('dynamic.name_only_size_beyond_limit'),
  pdf_no_text: t('dynamic.name_only_pdf_without_extractable_text'),
  pdf_encrypted: t('dynamic.name_only_secure_pdf'),
  pdf_invalid: t('dynamic.name_only_invalid_pdf'),
  pdf_page_limit: t('dynamic.name_only_page_limit'),
  pdf_text_limit: t('dynamic.name_only_text_limit'),
  pdf_error: t('dynamic.name_only_extraction_error'),
  pdf_timeout: t('dynamic.name_only_time_limit_exceeded'),
  pdf_memory_limit: t('dynamic.name_only_memory_limit_observed')
}))
const label = (status: string) => labels.value[status] || t('status.nameOnly', { status })
const basename = (p: string) => p.split('/').pop() || p
const directory = (p: string) => {
  const i = p.lastIndexOf('/')
  return i < 0 ? '/' : `/${p.slice(0, i)}`
}
const sizeLabel = (n: number) => formatSize(n, locale.value)
const formattedDate = (value: string) => formatTimestamp(value, locale.value)
async function get<T>(path: string): Promise<T> {
  return requestJson<T>(path, { headers: { Accept: 'application/json' } })
}
function closeDetail() {
  detailRequest++
  detail.value = null
  match.value = null
  detailBusy.value = false
}
async function load(page = 0) {
  const request = ++listRequest
  closeDetail()
  error.value = ''
  listBusy.value = true
  try {
    const p = new URLSearchParams({
      source: String(props.source.id),
      filter: filter.value,
      q: appliedSearch.value,
      page: String(page)
    })
    const result = await get<List>('/api/documents?' + p)
    if (request === listRequest) list.value = result
  } catch (e) {
    if (request === listRequest) error.value = (e as Error).message
  } finally {
    if (request === listRequest) listBusy.value = false
  }
}
function setFilter(value: string) {
  filter.value = value
  void load()
}
function submitSearch() {
  appliedSearch.value = search.value.trim()
  void load()
}
async function openDocument(id: number, offset = 0) {
  if (!list.value) return
  const request = ++detailRequest
  detailBusy.value = true
  error.value = ''
  if (!offset) {
    detail.value = null
    match.value = null
    term.value = ''
  }
  try {
    const p = new URLSearchParams({
      source: String(props.source.id),
      id: String(id),
      revision: String(list.value.source.index_revision),
      offset: String(offset)
    })
    const result = await get<Detail>('/api/document?' + p)
    if (request === detailRequest) {
      detail.value = result
      if (!offset && window.matchMedia('(max-width: 1100px)').matches) {
        await nextTick()
        detailPanel.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }
    }
  } catch (e) {
    if (request === detailRequest) error.value = (e as Error).message
  } finally {
    if (request === detailRequest) detailBusy.value = false
  }
}
async function verify() {
  if (!detail.value || !list.value) return
  const selected = detail.value.id
  const request = detailRequest
  matchBusy.value = true
  error.value = ''
  match.value = null
  try {
    const p = new URLSearchParams({
      source: String(props.source.id),
      id: String(selected),
      revision: String(list.value.source.index_revision),
      q: term.value
    })
    const result = await get<Match>('/api/document-match?' + p)
    if (request === detailRequest && detail.value?.id === selected) match.value = result
  } catch (e) {
    if (request === detailRequest) error.value = (e as Error).message
  } finally {
    matchBusy.value = false
  }
}
onMounted(() => load())
</script>
<template>
  <div class="documents-page">
    <div class="page-title documents-heading">
      <div>
        <button class="text-button documents-back" @click="emit('back')">
          {{ $t('ui.go_back_to_the_sources') }}
        </button>
        <div class="eyebrow">
          <span></span>
          {{ $t('ui.source') }} {{ source.name }}
        </div>
        <h1>
          {{ $t('ui.documents') }}
          <span class="accent">.</span>
        </h1>
        <p>{{ $t('ui.explore_what_has_been_published_in_the_index_of_this_so') }}</p>
      </div>
      <button class="outline" :disabled="listBusy" @click="load(list?.page || 0)">
        {{ $t('ui.refresh') }}
      </button>
    </div>
    <p v-if="error" class="alert error" role="alert">
      {{ error }}
      <button @click="error = ''">×</button>
    </p>
    <p v-if="list?.source.indexed_at" class="documents-hint">
      {{ $t('ui.index_published_on') }} {{ formattedDate(list.source.indexed_at)
      }}{{ $t('ui.filters_can_overlap') }}
    </p>
    <details class="context-guide document-guide">
      <summary>{{ $t('ui.how_to_read_these_statuses') }}</summary>
      <p>{{ $t('ui.searchable_content_means_lucea_extracted_text_name_only') }}</p>
    </details>
    <div v-if="list" class="document-summary" :aria-label="$t('ui.document_summary')">
      <div>
        <strong>{{ list.summary.total.toLocaleString(locale) }}</strong>
        <span>{{ $t('ui.documents') }}</span>
      </div>
      <div>
        <strong>{{ list.summary.text.toLocaleString(locale) }}</strong>
        <span>{{ $t('ui.searchable_content') }}</span>
      </div>
      <div>
        <strong>{{ list.summary.name_only.toLocaleString(locale) }}</strong>
        <span>{{ $t('ui.name_only') }}</span>
      </div>
      <div>
        <strong>{{ list.summary.issues.toLocaleString(locale) }}</strong>
        <span>{{ $t('ui.to_review') }}</span>
      </div>
    </div>
    <div class="documents-layout">
      <section class="panel documents-list">
        <div class="section-heading">
          <div>
            <span class="eyebrow muted">{{ $t('ui.published_index') }}</span>
            <h2>
              {{ $t('ui.documents') }}
              <span v-if="list" class="count">{{ list.total }}</span>
            </h2>
          </div>
        </div>
        <p v-if="list && !list.source.published" class="documents-hint">
          {{ $t('ui.the_source_does_not_yet_have_a_published_index') }}
        </p>
        <form class="documents-search" @submit.prevent="submitSearch">
          <input
            v-model="search"
            maxlength="200"
            :placeholder="$t('ui.search_in_name_or_path')"
            :aria-label="$t('ui.search_in_name_or_path')"
          />
          <button class="outline">{{ $t('ui.search_2') }}</button>
        </form>
        <div class="documents-filters" :aria-label="$t('ui.filter_documents')">
          <button
            v-for="item in filters"
            :key="item.id"
            :class="{ selected: filter === item.id }"
            :aria-pressed="filter === item.id"
            @click="setFilter(item.id)"
          >
            {{ item.label }}
          </button>
        </div>
        <p v-if="listBusy" class="documents-hint" role="status">{{ $t('ui.loading') }}</p>
        <p v-else-if="list && !list.documents.length" class="empty">
          {{ $t('ui.no_documents_for_these_filters') }}
        </p>
        <div v-else class="document-rows">
          <button
            v-for="item in list?.documents"
            :key="item.id"
            class="document-row"
            :class="{ selected: detail?.id === item.id }"
            @click="openDocument(item.id)"
          >
            <span class="document-row-icon">▤</span>
            <span class="document-row-copy">
              <b>{{ basename(item.path) }}</b>
              <small>{{ directory(item.path) }}</small>
              <span>{{ label(item.extraction) }}</span>
            </span>
            <span class="document-row-arrow">›</span>
          </button>
        </div>
        <div v-if="list && list.total > list.page_size" class="documents-pagination">
          <button class="outline" :disabled="list.page === 0 || listBusy" @click="load(list.page - 1)">
            {{ $t('ui.previous_2') }}
          </button>
          <span>{{ $t('ui.page') }} {{ list.page + 1 }} / {{ Math.ceil(list.total / list.page_size) }}</span>
          <button
            class="outline"
            :disabled="(list.page + 1) * list.page_size >= list.total || listBusy"
            @click="load(list.page + 1)"
          >
            {{ $t('ui.next') }}
          </button>
        </div>
      </section>
      <section ref="detailPanel" class="panel document-detail" :aria-label="$t('ui.document_detail')">
        <div v-if="detailBusy && !detail" class="empty">{{ $t('ui.loading_document') }}</div>
        <div v-else-if="!detail" class="document-placeholder">
          <span>▤</span>
          <h2>{{ $t('ui.every_document_has_a_story') }}</h2>
          <p>{{ $t('ui.select_a_file_to_see_how_lucea_indexed_it') }}</p>
        </div>
        <template v-else>
          <div class="detail-heading">
            <div>
              <span class="eyebrow muted">{{ $t('ui.document_detail_2') }}</span>
              <h2>{{ basename(detail.path) }}</h2>
              <p>{{ directory(detail.path) }}</p>
            </div>
            <button class="text-button detail-close" @click="closeDetail" :aria-label="$t('ui.close_detail')">
              ×
            </button>
          </div>
          <div class="detail-status">
            <b>{{ label(detail.extraction) }}</b>
            <span>
              {{ sizeLabel(detail.size) }}
              <template v-if="detail.extractor">
                ·
                {{ detail.extractor === 'text' ? $t('ui.text_extractor_name') : detail.extractor }}
              </template>
            </span>
          </div>
          <dl class="detail-facts">
            <template v-if="detail.detected_encoding || detail.text_encoding">
              <div>
                <dt>{{ $t('ui.encoding') }}</dt>
                <dd>
                  {{ detail.detected_encoding || detail.text_encoding }}
                  <span v-if="detail.encoding_method === 'detected'">{{ $t('ui.estimated') }}</span>
                </dd>
              </div>
            </template>
            <div v-if="detail.encoding_confidence !== null">
              <dt>{{ $t('ui.confidence') }}</dt>
              <dd>{{ Math.round(detail.encoding_confidence * 100) }}{{ $t('ui.estimate_not_guarantee') }}</dd>
            </div>
            <div>
              <dt>{{ $t('ui.text_in_the_index') }}</dt>
              <dd>{{ detail.text_length.toLocaleString(locale) }} {{ $t('ui.characters') }}</dd>
            </div>
          </dl>
          <div class="detail-actions">
            <a
              class="outline link-button"
              :href="`/api/file?token=${encodeURIComponent(detail.token)}&view=1`"
              target="_blank"
              rel="noopener"
            >
              {{ $t('ui.open_original') }}
            </a>
            <a class="text-button" :href="`/api/file?token=${encodeURIComponent(detail.token)}`">
              {{ $t('ui.download') }}
            </a>
          </div>
          <div class="detail-section">
            <div class="detail-section-title">
              <div>
                <span class="eyebrow muted">{{ $t('ui.text_search') }}</span>
                <h3>{{ $t('ui.check_the_index') }}</h3>
              </div>
            </div>
            <form class="document-verify" @submit.prevent="verify">
              <input
                v-model="term"
                maxlength="200"
                :placeholder="$t('ui.enter_a_word')"
                :aria-label="$t('ui.word_to_check')"
                required
              />
              <button :disabled="matchBusy">{{ $t('ui.check') }}</button>
            </form>
            <p v-if="match" class="verify-result" role="status">
              <template v-if="match.match">
                {{ $t('ui.found') }}
                <span v-if="match.name_match && match.body_match">{{ $t('ui.in_name_and_content') }}</span>
                <span v-else-if="match.body_match">{{ $t('ui.in_the_content') }}</span>
                <span v-else-if="match.name_match">{{ $t('ui.in_the_name') }}</span>
                <span v-else>{{ $t('ui.between_name_and_content') }}</span>
                .
              </template>
              <template v-else>{{ $t('ui.not_found_in_the_index_for_this_document') }}</template>
            </p>
            <small class="documents-hint">{{ $t('ui.use_the_same_rules_as_lucea_s_text_search') }}</small>
          </div>
          <div class="detail-section">
            <div class="detail-section-title">
              <div>
                <span class="eyebrow muted">{{ $t('ui.published_extraction') }}</span>
                <h3>{{ $t('ui.text_in_the_index') }}</h3>
              </div>
            </div>
            <p class="documents-hint">
              {{ $t('ui.this_text_comes_from_the_index_not_from_the_current_fil') }}
            </p>
            <pre v-if="detail.text_length" class="indexed-text">{{ detail.text_chunk }}</pre>
            <div v-else class="indexed-empty">
              {{ $t('ui.no_text_has_been_published_for_this_document') }}
            </div>
            <div v-if="detail.text_length > detail.text_page_size" class="documents-pagination">
              <button
                class="outline"
                :disabled="detail.text_offset === 0 || detailBusy"
                @click="openDocument(detail.id, Math.max(0, detail.text_offset - detail.text_page_size))"
              >
                {{ $t('ui.previous_3') }}
              </button>
              <span>
                {{ (detail.text_offset + 1).toLocaleString(locale) }}–{{
                  Math.min(detail.text_offset + detail.text_page_size, detail.text_length).toLocaleString(
                    locale
                  )
                }}
                / {{ detail.text_length.toLocaleString(locale) }}
              </span>
              <button
                class="outline"
                :disabled="detail.text_offset + detail.text_page_size >= detail.text_length || detailBusy"
                @click="openDocument(detail.id, detail.text_offset + detail.text_page_size)"
              >
                {{ $t('ui.next_2') }}
              </button>
            </div>
          </div>
        </template>
      </section>
    </div>
  </div>
</template>
