<script setup lang="ts">
import type { Job, Cleanup } from './models'
import { useI18n } from 'vue-i18n'
import { apiError } from './i18n'
import ScanMetrics from './ScanMetrics.vue'
import { formatTimestamp } from './format'
defineProps<{ jobs: Job[]; cleanups: Cleanup[] }>()
const emit = defineEmits<{ refresh: [] }>()
const { t, locale } = useI18n()
const formatDate = (value: string | null) => formatTimestamp(value, locale.value)
const phaseLabel = (phase: string | null) =>
  phase === 'awaiting_approval'
    ? t('ui.approval_waiting')
    : phase === 'publishing'
      ? t('dynamic.index_update')
      : t('dynamic.file_analysis')
const scanMode = (mode: string | null) =>
  ({
    incremental: t('dynamic.incremental'),
    full: t('dynamic.complete'),
    full_fallback: t('dynamic.complete_for_consistency_check'),
    metadata: t('dynamic.local_scanning')
  })[mode || ''] || ''
const label = (s: string) =>
  ({
    done: t('dynamic.completed'),
    running: t('dynamic.in_progress'),
    queued: t('dynamic.queued'),
    failed: t('dynamic.error')
  })[s] || s
</script>
<template>
  <div class="page-title">
    <div>
      <div class="eyebrow">
        <span></span>
        {{ $t('ui.activity') }}
      </div>
      <h1>
        {{ $t('ui.activities') }}
        <span class="accent">.</span>
      </h1>
      <p>{{ $t('ui.follow_the_scans_and_check_the_status_of_your_sources') }}</p>
    </div>
    <button class="outline" @click="emit('refresh')">{{ $t('ui.refresh') }}</button>
  </div>
  <section class="panel">
    <div class="section-heading">
      <div>
        <span class="eyebrow muted">{{ $t('ui.recent_history') }}</span>
        <h2>{{ $t('ui.scans') }}</h2>
      </div>
    </div>
    <div v-if="!jobs.length && !cleanups.length" class="empty">
      {{ $t('ui.there_are_no_activities_yet') }}
    </div>
    <div v-for="j in jobs" :key="j.id" class="activity-row">
      <span class="round-icon sage">◷</span>
      <div class="source-title">
        <b>{{ j.name }}</b>
        <small>
          {{ formatDate(j.created_at) }}
          <span v-if="j.scan_mode">· {{ scanMode(j.scan_mode) }}</span>
          <span v-if="j.error">· {{ apiError({ error_code: j.error }) }}</span>
        </small>
        <small v-if="j.duration_seconds !== null">
          {{ j.state === 'running' ? phaseLabel(j.progress_phase) + ' · ' : '' }}
          <ScanMetrics :scan="j" />
        </small>
      </div>
      <span class="pill" :class="j.state">{{ label(j.state) }}</span>
    </div>
    <div v-for="c in cleanups" :key="`cleanup-${c.id}`" class="activity-row">
      <span class="round-icon ochre">♧</span>
      <div class="source-title">
        <b>{{ $t('ui.index_cleanup_source') }} {{ c.source_id }}</b>
        <small>{{ c.error ? apiError({ error_code: c.error }) : $t('dynamic.all_indices') }}</small>
      </div>
      <span class="pill" :class="c.state">{{ label(c.state) }}</span>
    </div>
  </section>
</template>
