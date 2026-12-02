<script setup>
import { computed } from 'vue';
import AppIcon from './AppIcon.vue';
const props = defineProps({ filters: Object, categories: Array, hints: Object, busy: Boolean });
const emit = defineEmits(['search', 'reset', 'apply']);
const hintText = computed(() => [props.hints?.category, props.hints?.location, props.hints?.date].filter(Boolean).join(' · '));
</script>

<template>
  <section id="search-panel" class="panel search-panel" aria-label="查找物品">
    <form id="search-form" @submit.prevent="emit('search')">
      <div class="search-row"><AppIcon name="search" /><input id="query" v-model="filters.q" name="q" maxlength="200" placeholder="物品名称或特征，如：图书馆的黑色雨伞" aria-label="查询物品"><button class="button primary" type="submit" :disabled="busy">{{ busy ? '查询中…' : '查找物品' }}</button></div>
      <div class="filter-row">
        <label>信息类型<select v-model="filters.type" name="type"><option value="">全部类型</option><option value="LOST">寻物启事</option><option value="FOUND">招领启事</option></select></label>
        <label>物品分类<select id="category-filter" v-model="filters.category" name="category"><option value="">全部分类</option><option v-for="category in categories" :key="category">{{ category }}</option></select></label>
        <label>地点<input v-model="filters.location" name="location" maxlength="100" placeholder="不限地点"></label>
        <label>状态<select v-model="filters.status" name="status"><option value="">正在进行</option><option value="OPEN">寻找中 / 待认领</option><option value="HANDOVER">交接中</option><option value="CLAIMED">已领取</option><option value="RESOLVED">已找回</option><option value="CLOSED">已关闭</option></select></label>
      </div>
      <div class="date-row"><label>事件日期<input v-model="filters.from" name="from" type="date" aria-label="开始日期"></label><span>至</span><input v-model="filters.to" name="to" type="date" aria-label="结束日期"><button id="reset-search" type="button" class="text-button" @click="emit('reset')">重置条件</button></div>
    </form>
    <div v-if="hintText" id="suggestions" class="suggestions">识别到线索：{{ hintText }} <button type="button" @click="emit('apply')">应用建议筛选</button></div>
  </section>
</template>
