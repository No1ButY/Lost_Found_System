<script setup>
import { computed } from 'vue';
import { labels } from '../labels.js';
import AppIcon from './AppIcon.vue';
const props = defineProps({ item: { type: Object, required: true }, own: Boolean, ownerName: String });
const emit = defineEmits(['open', 'action']);
const categoryIcons = { '证件卡片': 'card', '数码电子': 'device', '钥匙': 'key', '包袋': 'bag', '衣物配饰': 'clothing', '水杯餐具': 'cup', '雨伞': 'umbrella', '书籍文具': 'book' };
const status = computed(() => props.item.status === 'OPEN' ? (props.item.type === 'LOST' ? '寻找中' : '待认领') : labels[props.item.status]);
const actions = computed(() => {
  if (!props.own) return [];
  const item = props.item, result = [];
  if (['PENDING', 'REJECTED', 'OPEN'].includes(item.status)) result.push(['edit', '编辑']);
  if (!['CLAIMED', 'RESOLVED', 'CLOSED'].includes(item.status)) result.push(['close', '关闭']);
  result.push(['delete', '删除']);
  if (item.status === 'OPEN') {
    result.push(['matches', '查看匹配']);
    if (item.type === 'LOST') result.push(['resolve', '已找回']);
  }
  return result;
});
</script>

<template>
  <article class="item-card" tabindex="0" :aria-label="'查看' + item.title" :data-open="item.id"
    @click="emit('open', item.id)" @keydown.enter.self.prevent="emit('open', item.id)" @keydown.space.self.prevent="emit('open', item.id)">
    <div class="card-visual" :data-type="item.type">
      <img v-if="item.images?.[0]" :src="'/media/' + item.images[0]" :alt="item.title" loading="lazy">
      <div v-else class="photo-placeholder"><AppIcon :name="categoryIcons[item.category] || 'box'" /><span>{{ item.category }} · 暂无照片</span></div>
      <span class="card-label" :class="{ lost: item.type === 'LOST' }">{{ item.type === 'LOST' ? '寻物启事' : '招领启事' }}</span>
    </div>
    <div class="card-body">
      <div class="card-title-row"><h3>{{ item.title }}</h3><span class="badge" :class="item.status">{{ status }}</span></div>
      <p class="card-description">{{ item.description }}</p>
      <div class="card-meta"><span><AppIcon name="location" />{{ item.location }}</span><span>{{ item.event_date }}</span></div>
      <div v-if="item.score !== undefined" class="match-reasons">相关程度 {{ item.score }} · {{ (item.reasons || []).join(' / ') }}</div>
      <div class="card-bottom"><span>{{ item.category }} · {{ item.owner_name || ownerName || '校园用户' }}</span><span>查看详情<AppIcon name="arrow" /></span></div>
      <div v-if="actions.length" class="card-actions" @click.stop>
        <button v-for="[name, label] in actions" :key="name" class="button outline" :data-action="name" @click="emit('action', name, item.id)">{{ label }}</button>
      </div>
    </div>
  </article>
</template>
