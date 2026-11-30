<script setup>
import ClaimRow from './ClaimRow.vue';
import { labels, dateTime } from '../labels.js';
defineProps({ rows: Array, section: String });
const emit = defineEmits(['action']);
</script>

<template>
  <template v-for="row in rows" :key="row.id">
    <ClaimRow v-if="section === 'claims'" :claim="row" admin @action="(name, id) => emit('action', name, id)" />
    <article v-else-if="section === 'users'" class="list-row">
      <h3>{{ row.display_name }} <span class="badge" :class="row.status">{{ labels[row.status] }}</span></h3>
      <p class="muted">{{ row.username }} · {{ row.role === 'ADMIN' ? '管理员' : '普通用户' }} · 编号 {{ row.id }}</p>
      <p v-if="row.ban_reason">{{ row.ban_reason }}</p>
      <template v-if="row.role === 'USER' && row.status !== 'DELETED'">
        <button class="button outline" @click="emit('action', row.status === 'BANNED' ? 'user-unlock' : 'user-ban', row.id)">{{ row.status === 'BANNED' ? '解锁' : '封禁' }}</button>
        <button class="button outline" @click="emit('action', 'user-delete', row.id)">注销账号</button>
      </template>
    </article>
    <article v-else-if="section === 'logs'" class="list-row"><h3>{{ row.action }} <span class="muted">{{ row.target_type }} #{{ row.target_id }}</span></h3><p>{{ row.actor_name }} · {{ dateTime(row.created_at) }}</p><p>{{ row.reason }}</p></article>
    <article v-else class="list-row">
      <h3>{{ row.title }} <span class="badge" :class="row.status">{{ labels[row.status] }}</span></h3>
      <p class="muted">{{ row.owner_name }} · {{ row.category }} · {{ row.location }}</p><p>{{ row.description }}</p>
      <button class="button outline" @click="emit('action', 'detail', row.id)">详情与隐藏特征</button>
      <button class="button outline" @click="emit('action', 'edit', row.id)">编辑</button>
      <template v-if="row.status === 'PENDING'"><button class="button outline" @click="emit('action', 'review-approve', row.id)">审核通过</button><button class="button outline" @click="emit('action', 'review-reject', row.id)">驳回</button></template>
      <button v-if="!['CLOSED', 'RESOLVED', 'CLAIMED'].includes(row.status)" class="button outline" @click="emit('action', 'close', row.id)">关闭并结束申领</button>
      <button class="button outline" @click="emit('action', 'delete', row.id)">删除</button>
    </article>
  </template>
</template>
