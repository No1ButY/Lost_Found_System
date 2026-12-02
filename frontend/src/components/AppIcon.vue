<script setup>
defineProps({ name: { type: String, default: 'search' } });
const paths = {
  search: ['m21 21-4.5-4.5', 'M19 10.5a8.5 8.5 0 1 1-17 0 8.5 8.5 0 0 1 17 0'],
  plus: ['M12 5v14', 'M5 12h14'],
  arrow: ['M5 12h14', 'm13 6 6 6-6 6'],
  location: ['M20 10c0 6-8 11-8 11S4 16 4 10a8 8 0 1 1 16 0Z', 'M15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0'],
  chevron: ['m7 10 5 5 5-5'],
  shield: ['m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3Z', 'm8 12 3 3 5-6'],
  inbox: ['m4 4-2 10v6h20v-6L20 4H4Z', 'M2 14h6l2 3h4l2-3h6'],
  card: ['M3 5h18v14H3z', 'M6 9h4v5H6z', 'M14 9h4', 'M14 13h4'],
  device: ['M5 3h14v18H5z', 'M10 18h4'],
  key: ['M14 8a5 5 0 1 1-10 0 5 5 0 0 1 10 0', 'm12.5 11.5 8.5 8.5', 'm17 16 3-3', 'm19 18 3-3'],
  bag: ['M4 8h16l1 13H3L4 8Z', 'M8 8V6a4 4 0 0 1 8 0v2'],
  clothing: ['m8 3-6 4 3 5 3-2v11h8V10l3 2 3-5-6-4a4 4 0 0 1-8 0Z'],
  cup: ['M4 5h12v10a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V5Z', 'M16 6h2a3 3 0 0 1 0 6h-2'],
  umbrella: ['M2 12a10 10 0 0 1 20 0H2Z', 'M12 12v7a2 2 0 0 0 4 0', 'M12 2v1'],
  book: ['M3 4h7l2 2 2-2h7v16h-7l-2 2-2-2H3V4Z', 'M12 6v16'],
  box: ['m12 2 9 5v10l-9 5-9-5V7l9-5Z', 'm3 7 9 5 9-5', 'M12 12v10'],
};
</script>

<template>
  <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
    <path v-for="path in paths[name] || paths.box" :key="path" :d="path" />
  </svg>
</template>
