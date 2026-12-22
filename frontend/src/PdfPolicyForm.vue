<script setup lang="ts">
import type { PdfPolicy as Policy } from './models'
const model = defineModel<Policy>({ required: true })
</script>
<template>
  <div class="pdf-policy-fields">
    <label>
      {{ $t('policy.pdfSize') }}
      <input v-model.number="model.max_file_mb" type="number" min="1" max="512" required />
      <small>{{ $t('policy.pdfSizeHelp') }}</small>
    </label>
    <label>
      {{ $t('policy.pdfTimeout') }}
      <input v-model.number="model.timeout_seconds" type="number" min="1" max="3600" required />
    </label>
    <label>
      {{ $t('policy.recycle') }}
      <input v-model.number="model.recycle_mb" type="number" min="0" max="65536" required />
      <small>{{ $t('policy.recycleHelp') }}</small>
    </label>
    <label>
      {{ $t('policy.memory') }}
      <input v-model.number="model.max_memory_mb" type="number" min="0" max="65536" required />
      <small>{{ $t('policy.memoryHelp') }}</small>
    </label>
    <label>
      {{ $t('policy.maxDocuments') }}
      <input v-model.number="model.max_documents" type="number" min="1" max="10000" required />
      <small>{{ $t('policy.maxDocumentsHelp') }}</small>
    </label>
  </div>
</template>
