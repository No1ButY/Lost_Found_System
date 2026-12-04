<script setup>
import AppDialog from './AppDialog.vue';
import ItemCard from './ItemCard.vue';
import AppIcon from './AppIcon.vue';
import { computed } from 'vue';
import { labels, localDate } from '../labels.js';
const props = defineProps({ app: Object });
const state = props.app.state;
const adminEditing = computed(() => state.user?.role === 'ADMIN' && !!state.publish.editing);
</script>

<template>
  <AppDialog id="auth-dialog" :open="state.auth.open" :title="state.auth.register ? '加入拾光' : '欢迎回到拾光'" @close="state.auth.open = false">
    <p class="muted">登录后发布信息、申领物品，查看专属线索。</p>
    <p v-if="state.auth.notice" id="auth-notice" class="auth-notice" role="status" aria-live="polite">{{ state.auth.notice }}</p>
    <form id="auth-form" class="stack" @submit.prevent="app.login">
      <label>登录账号<input v-model="state.auth.username" name="username" required minlength="3" maxlength="30" pattern="[A-Za-z0-9_]+" autocomplete="username" placeholder="字母、数字或下划线"></label>
      <label v-if="state.auth.register">显示名称<input v-model="state.auth.display_name" name="display_name" required maxlength="30" placeholder="大家如何称呼你"></label>
      <label>密码<input v-model="state.auth.password" name="password" type="password" required :minlength="state.auth.register ? 8 : 1" maxlength="128" :autocomplete="state.auth.register ? 'new-password' : 'current-password'"></label>
      <button id="auth-submit" class="button primary" type="submit" :disabled="state.auth.busy">{{ state.auth.register ? '创建账号' : '登录' }}</button>
      <button id="auth-toggle" class="text-button" type="button" :disabled="state.auth.busy" @click="state.auth.register = !state.auth.register; state.auth.notice = ''">{{ state.auth.register ? '已有账号？返回登录' : '还没有账号？立即注册' }}</button>
    </form>
  </AppDialog>

  <AppDialog id="publish-dialog" :open="state.publish.open" :title="adminEditing ? '修改信息 · 管理员确认' : state.publish.editing ? '修改信息 · 重新审核' : '发布一份线索'" wide @close="state.publish.open = false">
    <form v-if="state.publish.open" id="publish-form" class="stack" @submit.prevent="app.savePublish">
      <div class="form-grid"><label>信息类型<select v-model="state.publish.draft.type" name="type"><option value="LOST">我丢了物品 · 寻物启事</option><option value="FOUND">我拾到物品 · 招领启事</option></select></label><label>物品类别<select v-model="state.publish.draft.category" name="category" required><option v-for="category in state.categories" :key="category">{{ category }}</option></select></label></div>
      <label>标题<input v-model="state.publish.draft.title" name="title" required minlength="2" maxlength="80" placeholder="例如：图书馆拾到黑色折叠伞"></label>
      <label>公开描述<textarea v-model="state.publish.draft.description" name="description" required minlength="5" maxlength="2000" rows="3" placeholder="描述颜色、品牌、外观等公开特征，保留部分细节用于核验。"></textarea></label>
      <div class="form-grid"><label>遗失 / 拾取地点<input v-model="state.publish.draft.location" name="location" required minlength="2" maxlength="100" placeholder="例如：图书馆二楼"></label><label>事件日期<input v-model="state.publish.draft.event_date" name="event_date" type="date" required :max="localDate()"></label></div>
      <label>联系方式 · 受权限保护<input v-model="state.publish.draft.contact" name="contact" required minlength="2" maxlength="200" placeholder="手机号、微信或交接方式"></label>
      <label>隐藏核验特征 · 仅本人和管理员可见<textarea v-model="state.publish.draft.hidden_features" name="hidden_features" maxlength="500" rows="2" placeholder="例如：杯底的刻字，不会用于公开搜索。"></textarea></label>
      <label>公开图片 · 最多三张 JPEG / PNG，每张不超过 5MB<input type="file" name="photos" accept="image/jpeg,image/png" multiple @change="state.publish.files = Array.from($event.target.files)"></label>
      <div v-if="state.publish.images.length" class="detail-photos"><img v-for="image in state.publish.images" :key="image" :src="'/media/' + image" alt="已上传的公开图片"></div>
      <p class="muted">{{ state.publish.images.length ? '未选择新图片时保留原图；选择新图片后替换原图。' : '' }}{{ adminEditing ? '管理员确认更改后立即生效，无需再次审核。' : '发布和修改后需要管理员审核。' }}请先给证件图片脱敏。</p>
      <p v-if="state.publish.error" class="auth-notice" role="alert">{{ state.publish.error }}</p>
      <button class="button primary" type="submit" :disabled="state.publish.busy">{{ adminEditing ? '确认更改' : '提交审核' }}</button>
    </form>
  </AppDialog>

  <AppDialog id="detail-dialog" :open="state.detail.open" :title="state.detail.matches ? '相关线索' : '物品详情'" wide @close="state.detail.open = false">
    <div v-if="state.detail.open" id="detail-content">
      <template v-if="state.detail.matches">
        <p class="muted">根据类别、描述、地点与事件日期推荐，最终仍需核验。</p>
        <div v-if="state.detail.matches.length" class="cards"><ItemCard v-for="item in state.detail.matches" :key="item.id" :item="item" @open="id => app.run(() => app.openDetail(id))" /></div>
        <p v-else class="empty">暂时没有相关记录，试试稍后再查看。</p>
      </template>
      <template v-else-if="state.detail.item">
        <div><span class="badge" :class="state.detail.item.status">{{ labels[state.detail.item.status] }}</span> <span class="muted">{{ state.detail.item.type === 'LOST' ? '寻物启事' : '招领启事' }} · {{ state.detail.item.category }}</span></div>
        <h3 class="detail-title">{{ state.detail.item.title }}</h3>
        <div class="detail-meta"><span><AppIcon name="location" /> {{ state.detail.item.location }}</span><span>{{ state.detail.item.event_date }}</span><span>发布者：{{ state.detail.item.owner_name }}</span><span>{{ state.detail.item.claim_count }} 人次申领</span></div>
        <div class="detail-photos"><a v-for="image in state.detail.item.images" :key="image" :href="'/media/' + image" target="_blank" rel="noopener"><img :src="'/media/' + image" alt="物品公开图片"></a></div>
        <div class="detail-description">{{ state.detail.item.description }}</div>
        <div v-if="state.detail.item.contact" class="private-info">联系方式：{{ state.detail.item.contact }}</div>
        <p v-else class="muted">联系方式将在申领审核通过后向申领人开放。</p>
        <div v-if="state.detail.item.hidden_features" class="private-info">隐藏核验特征：{{ state.detail.item.hidden_features }}</div>
        <p v-if="state.detail.item.review_note" class="muted">审核说明：{{ state.detail.item.review_note }}</p>
        <form v-if="state.detail.item.type === 'FOUND' && state.detail.item.status === 'OPEN' && state.user?.id !== state.detail.item.owner_id" id="claim-form" class="stack" @submit.prevent="app.saveClaim">
          <h3>这是你遗失的物品？</h3>
          <label>申领证明 · 仅本人和管理员可见<textarea v-model="state.detail.proof" name="proof" required minlength="10" maxlength="1500" rows="3" placeholder="请提供遗失时间、地点和未公开的特征，帮助管理员核验。"></textarea></label>
          <label>证明图片（可选，JPEG / PNG）<input name="photo" type="file" accept="image/jpeg,image/png" @change="state.detail.file = $event.target.files[0] || null"></label>
          <p v-if="state.detail.error" class="auth-notice" role="alert">{{ state.detail.error }}</p>
          <button class="button primary" type="submit" :disabled="state.detail.busy">提交申领申请</button><p class="muted">同一物品可以有多位申请人，最终交接由管理员核验确认。</p>
        </form>
      </template>
    </div>
  </AppDialog>
</template>
