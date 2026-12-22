<script setup lang="ts">
import type { Capabilities } from './models'
defineProps<{ capabilities: Capabilities | null }>()
const guiVersion = __LUCEA_GUI_VERSION__
const features = [
  ['semantic', 'ui.semantic_search_2'],
  ['notification', 'ui.change_notifications'],
  ['delegation', 'ui.delegation_to_desktops'],
  ['remote_agents', 'ui.remote_agents']
] as const
</script>
<template>
  <div class="page-title">
    <div>
      <div class="eyebrow">
        <span></span>
        {{ $t('ui.components') }}
      </div>
      <h1>
        Engine
        <span class="accent">.</span>
      </h1>
      <p>{{ $t('ui.features_available_in_this_installation') }}</p>
    </div>
  </div>
  <section class="panel">
    <div class="section-heading">
      <div>
        <span class="eyebrow muted">{{ $t('ui.search_engine') }}</span>
        <h2>{{ capabilities?.engine || $t('dynamic.not_available_2') }}</h2>
      </div>
      <span class="pill">{{ capabilities?.version }}</span>
    </div>
    <div v-if="capabilities" class="source-title">
      <p>
        {{ $t('ui.gui_version') }}
        <b>{{ guiVersion }}</b>
      </p>
      <p>
        {{ $t('ui.build_revision') }}
        <b>{{ capabilities.revision || $t('dynamic.not_available') }}</b>
      </p>
      <p>
        {{ $t('ui.database_schema') }}
        <b>{{ capabilities.schema_version ?? $t('dynamic.not_yet_released') }}</b>
      </p>
      <p>
        {{ $t('ui.text_search_2') }}
        <b>{{ capabilities.text ? $t('dynamic.available') : $t('dynamic.not_available') }}</b>
      </p>
      <p v-for="[key, title] in features" :key="key">
        {{ $t(title) }}
        <b>{{ $t(capabilities[key] ? 'dynamic.available' : 'dynamic.in_development') }}</b>
      </p>
      <p v-if="capabilities.extractors.length">
        {{ $t('ui.formats_with_text_extraction') }} {{ capabilities.extractors.join(', ')
        }}{{ $t('ui.limits_and_encoding_of_text_files_configurable_in_the_a') }}
      </p>
    </div>
  </section>
</template>
