<script setup lang="ts">
import type { LocalAgent } from './models'
import { useI18n } from 'vue-i18n'
defineProps<{ localAgent: LocalAgent | null; busy: boolean }>()
const emit = defineEmits<{ configure: []; diagnostics: [enabled: boolean] }>()
const { locale } = useI18n()
function diagnosticExpiry(value: number | null) {
  return value === null
    ? ''
    : new Date(value * 1000).toLocaleString(locale.value, { dateStyle: 'short', timeStyle: 'short' })
}
</script>
<template>
  <div class="page-title">
    <div>
      <div class="eyebrow">
        <span></span>
        {{ $t('ui.administration') }}
      </div>
      <h1>
        {{ $t('ui.indexing_agents') }}
        <span class="accent">.</span>
      </h1>
      <p>{{ $t('ui.manage_agents_and_their_extractors') }}</p>
    </div>
  </div>
  <section class="panel">
    <div class="section-heading">
      <div>
        <span class="eyebrow muted">{{ $t('ui.local_agent') }}</span>
        <h2>
          {{ $t('ui.local') }}
          <span class="pill">{{ $t('ui.default') }}</span>
        </h2>
      </div>
      <button class="outline" @click="emit('configure')">{{ $t('ui.configure') }}</button>
    </div>
    <p>{{ $t('ui.process_the_sources_accessible_to_this_installation') }}</p>
    <div v-if="localAgent" class="source-title">
      <p>
        {{ $t('ui.agent_version') }}
        <b>{{ localAgent.version }}</b>
      </p>
      <p>
        {{ $t('ui.pdf_extractor_pymupdf') }}
        {{ localAgent.pdf_versions.pymupdf || $t('dynamic.not_available') }} {{ $t('ui.mupdf') }}
        {{ localAgent.pdf_versions.mupdf || $t('dynamic.not_available') }}
      </p>
      <p>
        {{ $t('ui.text_file_extractor') }}
        <b>{{ localAgent.text_extractor_version }}</b>
      </p>
    </div>
    <section v-if="localAgent" class="section-gap">
      <h3>{{ $t('diagnostics.title') }}</h3>
      <p>{{ $t('diagnostics.description') }}</p>
      <p v-if="localAgent.diagnostics.active" role="status">
        {{
          $t('diagnostics.activeUntil', {
            time: diagnosticExpiry(localAgent.diagnostics.expires_at)
          })
        }}
      </p>
      <p v-else role="status">{{ $t('diagnostics.inactive') }}</p>
      <button class="outline" :disabled="busy" @click="emit('diagnostics', !localAgent.diagnostics.active)">
        {{ localAgent.diagnostics.active ? $t('diagnostics.disable') : $t('diagnostics.enable') }}
      </button>
    </section>
    <p class="small-muted">{{ $t('ui.remote_agents_will_be_available_in_a_later_release') }}</p>
  </section>
</template>
