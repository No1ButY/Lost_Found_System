<script setup>
import { labels, dateTime } from '../labels.js';
defineProps({ claim: { type: Object, required: true }, admin: Boolean });
const emit = defineEmits(['action']);
</script>

<template>
  <article class="list-row">
    <h3>{{ claim.title }} <span class="badge" :class="claim.status">{{ labels[claim.status] }}</span></h3>
    <p class="muted">申请人：{{ claim.applicant_name }} · {{ dateTime(claim.created_at) }}</p>
    <p>申领证明：{{ claim.proof }}</p>
    <a v-if="claim.proof_attachment_id" :href="'/media/' + claim.proof_attachment_id" target="_blank" rel="noopener">查看受保护的证明图片 ↗</a>
    <p v-if="claim.review_note">处理说明：{{ claim.review_note }}</p>
    <div>
      <button class="button outline" @click="emit('action', 'detail', claim.item_id)">物品详情</button>
      <button v-if="!admin && claim.status === 'PENDING'" class="button outline" @click="emit('action', 'withdraw', claim.id)">撤回申请</button>
      <template v-if="admin && claim.status === 'PENDING'">
        <button class="button outline" @click="emit('action', 'claim-approve', claim.id)">批准交接</button>
        <button class="button outline" @click="emit('action', 'claim-reject', claim.id)">驳回</button>
      </template>
      <template v-if="admin && claim.status === 'APPROVED'">
        <button class="button outline" @click="emit('action', 'claim-complete', claim.id)">确认已交接</button>
        <button class="button outline" @click="emit('action', 'claim-cancel', claim.id)">取消交接</button>
      </template>
    </div>
  </article>
</template>
