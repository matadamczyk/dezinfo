<script setup lang="ts">
withDefaults(
  defineProps<{
    sizeClass?: string;
  }>(),
  {
    sizeClass: 'w-10 h-10',
  }
);
</script>

<template>
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 64 64"
    fill="none"
    role="img"
    aria-label="dezinfo Logo"
    :class="['shrink-0', sizeClass]"
  >
    <!-- Tarcza (bez tła) -->
    <path
      d="M32 5.5 L52.5 13.2 C53.7 13.7 54.5 14.8 54.5 16.1 V30.2 C54.5 44.8 44.1 54.1 33.3 58.1 C32.5 58.4 31.5 58.4 30.7 58.1 C19.9 54.1 9.5 44.8 9.5 30.2 V16.1 C9.5 14.8 10.3 13.7 11.5 13.2 Z"
      stroke="#3F5E2A"
      stroke-width="3.4"
      stroke-linecap="round"
      stroke-linejoin="round"
    />

    <!-- Krawędzie podgrafu wiedzy -->
    <g stroke="#7A9A58" stroke-width="1.8" stroke-linecap="round" stroke-opacity="0.85">
      <line x1="25" y1="20" x2="19.5" y2="32" />
      <line x1="25" y1="20" x2="44.5" y2="23" />
      <line x1="42" y1="38.5" x2="28.5" y2="41" />
      <line x1="42" y1="38.5" x2="44.5" y2="23" />
      <line x1="25" y1="20" x2="28.5" y2="41" stroke-opacity="0.45" />
    </g>

    <!-- Węzły pomocnicze grafu -->
    <circle cx="25" cy="20" r="2.4" fill="#7A9A58" />
    <circle cx="42" cy="38.5" r="2.4" fill="#7A9A58" />

    <!-- Ścieżka weryfikacji (checkmark) -->
    <path
      d="M19.5 32 L28.5 41 L44.5 23"
      stroke="#3F5E2A"
      stroke-width="3.6"
      stroke-linecap="round"
      stroke-linejoin="round"
    />

    <!-- Główne węzły ścieżki weryfikacji -->
    <circle cx="19.5" cy="32" r="3" fill="#3F5E2A" />
    <circle cx="28.5" cy="41" r="3" fill="#3F5E2A" />
    <circle cx="44.5" cy="23" r="3" fill="#3F5E2A" />
  </svg>
</template>
