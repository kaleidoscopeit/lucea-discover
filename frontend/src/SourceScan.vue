<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { apiError } from './i18n'
import type { Source } from './models'
import ScanMetrics from './ScanMetrics.vue'
import { formatTimestamp, displayPath } from './format'

const { source, busy } = defineProps<{ source: Source; busy: boolean }>()
const emit = defineEmits<{ approve: [] }>()
const { t, locale } = useI18n()
const formatDate = (value: string) => formatTimestamp(value, locale.value)
// Statistics describe published documents, progress describes the latest attempt.
const summary = computed(() => source.summary)
const latest = computed(() => summary.value?.latest)
const pending = computed(() => source.pending_scan)
const status = computed(() => {
  if (pending.value) return t(pending.value.approved ? 'ui.approval_publishing' : 'ui.approval_waiting')
  switch (latest.value?.state) {
    case 'queued':
      return t('dynamic.queued')
    case 'running':
      return t(
        latest.value.progress_phase === 'publishing' ? 'dynamic.index_update' : 'dynamic.file_analysis'
      )
    case 'failed':
      return t('dynamic.last_scan_stopped')
    default:
      return t('dynamic.completed')
  }
})
const reasons = [
  ['metadata', 'ui.for_unsupported_format'],
  ['unsupported_encoding', 'ui.for_unsupported_encoding'],
  ['encoding_uncertain', 'ui.with_uncertain_encoding'],
  ['too_large', 'ui.beyond_the_size_limit'],
  ['pdf_no_text', 'ui.pdf_without_extractable_text'],
  ['pdf_encrypted', 'ui.password_protected_pdfs'],
  ['pdf_invalid', 'ui.invalid_pdfs'],
  ['pdf_limit', 'ui.pdf_beyond_extraction_limits'],
  ['pdf_error', 'ui.pdf_with_extraction_error'],
  ['pdf_timeout', 'ui.pdf_over_time_limit'],
  ['pdf_memory_limit', 'ui.pdf_beyond_observed_memory_limit'],
  ['other', 'ui.for_other_reasons']
] as const
const breakdown = computed(() => {
  const counts = summary.value
  if (!counts) return ''
  return (
    reasons
      .filter(([key]) => counts[key])
      .map(([key, label]) => `${counts[key].toLocaleString(locale.value)} ${t(label)}`)
      .join(' · ') || '0'
  )
})
</script>
<template>
  <div v-if="!latest" class="source-meta">
    <span>{{ $t('ui.no_scan_completed') }}</span>
  </div>
  <div
    v-if="latest"
    class="scan-progress"
    :class="{ 'scan-progress-warning': pending || latest.state === 'failed' }"
  >
    <details class="scan-event">
      <summary>
        <span class="scan-progress-summary">
          <b>{{ $t('dynamic.last_scan') }}</b>
          <span class="scan-metadata">
            {{ status }}
            <template v-if="latest.state === 'done' && latest.completed_at">
              · {{ formatDate(latest.completed_at) }}
            </template>
          </span>
          <ScanMetrics :scan="latest" />
        </span>
        <span class="scan-progress-toggle">
          <span
            v-if="pending || latest.state === 'failed'"
            class="scan-alert-icon"
            :aria-label="$t('ui.scan_attention')"
          >
            !
          </span>
          {{ $t('ui.scan_details') }}
          <span aria-hidden="true">⌄</span>
        </span>
      </summary>
      <div class="scan-progress-details">
        <p>
          <b>{{ $t('ui.supported_extensions') }}</b>
          {{ source.extensions || $t('dynamic.all_extensions') }}
        </p>
        <div v-if="summary && source.published" class="scan-name-only-row">
          <b>{{ $t('ui.name_only_2') }}</b>
          <span class="source-breakdown scan-name-only-detail">{{ breakdown }}</span>
        </div>
        <div v-if="pending" class="scan-review">
          <p>{{ $t('ui.approval_explanation') }}</p>
          <ul>
            <li v-for="dir in pending.directories" :key="dir">{{ displayPath(dir) }}</li>
          </ul>
          <p>{{ $t('ui.approval_prepared') }} {{ formatDate(pending.prepared_at) }}</p>
          <button class="primary" :disabled="busy || pending.approved" @click="emit('approve')">
            {{ pending.approved ? $t('ui.approval_publishing') : $t('ui.approve_scan') }}
          </button>
        </div>
        <div v-else-if="latest.state === 'failed'" class="scan-review">
          <b>
            {{
              source.published
                ? $t('dynamic.the_latest_published_index_is_available')
                : $t('dynamic.the_source_is_not_yet_searchable')
            }}
          </b>
          <p v-if="latest.error">{{ apiError({ error_code: latest.error }) }}</p>
        </div>
      </div>
    </details>
  </div>
</template>
