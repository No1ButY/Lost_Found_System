<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from 'vue';
const props = defineProps({ open: Boolean, title: String, wide: Boolean, id: String });
const emit = defineEmits(['close']);
const dialog = ref();
watch(() => props.open, async open => {
  await nextTick();
  if (!dialog.value) return;
  if (open && !dialog.value.open) dialog.value.showModal();
  else if (!open && dialog.value.open) dialog.value.close();
}, { immediate: true });
onBeforeUnmount(() => { if (dialog.value?.open) dialog.value.close(); });
</script>

<template>
  <dialog :id="id" ref="dialog" :class="{ 'wide-dialog': wide }" :aria-labelledby="id + '-title'"
    @cancel.prevent="emit('close')" @close="emit('close')">
    <div class="dialog-head"><h2 :id="id + '-title'">{{ title }}</h2>
      <button type="button" class="close" aria-label="关闭" @click="emit('close')">×</button>
    </div>
    <slot />
  </dialog>
</template>
