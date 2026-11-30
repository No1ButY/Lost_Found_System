<script setup>
import { onBeforeUnmount, onMounted } from 'vue';
import { useApplication } from './useApplication.js';
import { dateTime } from './labels.js';
import AppHeader from './components/AppHeader.vue';
import ItemCard from './components/ItemCard.vue';
import ClaimRow from './components/ClaimRow.vue';
import SearchPanel from './components/SearchPanel.vue';
import ProfileView from './components/ProfileView.vue';
import AdminList from './components/AdminList.vue';
import ApplicationDialogs from './components/ApplicationDialogs.vue';

const app = useApplication();
const { state, administrator, totalPages, modeNote } = app;
const go = page => app.run(() => app.navigate(page));
const act = (name, id) => app.run(() => app.action(name, id));
const detail = id => app.run(() => app.openDetail(id));
const publish = () => app.run(() => app.openPublish());
const route = () => app.run(() => app.navigate(app.routePage(), false));
onMounted(() => { window.addEventListener('hashchange', route); app.initialize(); });
onBeforeUnmount(() => { window.removeEventListener('hashchange', route); app.dispose(); });
defineExpose({ app });
</script>

<template>
  <AppHeader :user="state.user" :page="state.page" :menu-open="state.menuOpen" @navigate="go"
    @menu="state.menuOpen = $event" @login="app.run(async () => { await app.session(); app.showLogin(); })" @logout="app.run(app.logout)" />
  <main class="shell">
    <section v-if="state.page === 'home'" id="hero" class="hero"><div><div class="eyebrow"><span class="live-dot"></span>让每一份遗失，都有回响</div><h1>遗失的美好，<br>在这里<span>重新相遇。</span></h1><p>一张校园卡，一把雨伞，一段失而复得的小幸运。<br>说说你在寻找什么，让拾光帮你找到线索。</p><button class="button primary" @click="publish">＋ 发布信息</button><span class="hero-note">寻物与招领，一起连接善意</span></div><div class="hero-art" aria-hidden="true"><div class="orbit orbit-one"></div><div class="orbit orbit-two"></div><div class="art-tag tag-key">⌁<small>每件物品都有归处</small></div><div class="art-card"><div class="art-magnifier"></div><span>FOUND IT.</span><small>下一次相遇，正在发生</small></div><div class="art-tag tag-star">✦<small>让善意被看见</small></div></div></section>
    <div class="workspace" :class="{ 'profile-layout': state.page.startsWith('profile') }"><div class="main-column">
      <SearchPanel v-if="state.page === 'home'" :filters="state.filters" :categories="state.categories" :hints="state.search.suggestions" :busy="state.loading" @search="app.search" @reset="app.resetSearch" @apply="app.applyHints" />
      <div class="section-heading"><div><div class="eyebrow">THE COMMUNITY BOARD</div><h2 id="section-title">{{ state.title }}</h2></div><span id="result-info" class="muted">{{ state.info }}</span></div>
      <div v-if="state.page.startsWith('admin-') && administrator" id="admin-tabs" class="tabs"><button v-for="[name, label] in [['items', '信息审核'], ['claims', '申领管理'], ['users', '账号管理'], ['logs', '操作记录']]" :key="name" :class="{ active: state.page === 'admin-' + name }" @click="go('admin-' + name)">{{ label }}</button></div>
      <p v-if="modeNote" id="mode-note" class="mode-note">{{ modeNote }}</p>
      <div id="content" aria-live="polite" :aria-busy="state.loading">
        <div v-if="state.loading" class="loading">正在整理线索…</div>
        <div v-else-if="state.error" class="empty"><span>⌕</span><h3>暂时无法读取</h3><p>{{ state.error }}</p><button class="button outline" @click="go(state.page)">重新加载</button></div>
        <ProfileView v-else-if="state.page.startsWith('profile')" :state="state" @navigate="go" @save-profile="app.saveProfile" @save-password="app.savePassword" />
        <template v-else-if="state.rows.length">
          <div v-if="['home', 'mine'].includes(state.page)" class="cards"><ItemCard v-for="item in state.rows" :key="item.id" :item="item" :own="state.page === 'mine'" :owner-name="state.user?.display_name" @open="detail" @action="act" /></div>
          <template v-else-if="state.page === 'claims'"><ClaimRow v-for="claim in state.rows" :key="claim.id" :claim="claim" @action="act" /></template>
          <template v-else-if="state.page === 'notifications'"><button class="button outline" @click="act('read')">全部标为已读</button><article v-for="message in state.rows" :key="message.id" class="list-row" :class="{ unread: !message.is_read }"><p>{{ message.message }}</p><span class="muted">{{ dateTime(message.created_at) }}</span></article></template>
          <AdminList v-else-if="state.page.startsWith('admin-') && administrator" :rows="state.rows" :section="state.page.slice(6)" @action="act" />
        </template>
        <div v-else class="empty"><span>⌕</span><h3>{{ state.page === 'notifications' ? '暂时没有新消息' : state.page === 'claims' ? '还没有申领记录' : '线索还在路上' }}</h3><p>{{ state.page === 'notifications' ? '审核和申领有进展时，会在这里告诉你。' : '暂时没有相关记录。试试放宽条件，或发布信息让更多人看见。' }}</p><button class="button outline" @click="publish">发布一份线索</button></div>
      </div>
      <div v-if="state.page === 'home' && totalPages > 1 && !state.error" id="pagination" class="pagination"><button :disabled="state.searchPage === 1 || state.loading" @click="app.changePage(-1)">上一页</button><span>{{ state.searchPage }} / {{ totalPages }}</span><button :disabled="state.searchPage >= totalPages || state.loading" @click="app.changePage(1)">下一页</button></div>
      <div v-if="state.page === 'mine' && !administrator" id="account-actions"><button id="delete-account" class="text-button danger" @click="app.run(app.deleteAccount)">注销我的账号</button></div>
    </div>
    <aside><section class="panel aside-intro"><span class="small-symbol">✦</span><h3>让寻找少一点绕路</h3><p>不必想好准确的关键词。用自己的话描述物品，也可以发现相关线索。</p><div class="divider"></div><div class="feature"><span>01</span><div><strong>写下物品特征</strong><p>颜色、品牌和外观，让线索更清晰。</p></div></div><div class="feature"><span>02</span><div><strong>补充地点与时间</strong><p>帮助缩小范围，找到更近的可能。</p></div></div><div class="feature"><span>03</span><div><strong>核验后安心交接</strong><p>申领由管理员审核，保护双方信息。</p></div></div></section><section class="privacy-note"><span>♡</span><h3>善意，也需要保护</h3><p>请勿在公开描述和图片中展示完整证件号码、联系方式或核验秘密。联系方式只向审核通过的申领人开放。</p></section><div class="service-status"><span class="live-dot"></span><span id="ai-state">{{ state.aiStatus }}</span></div></aside></div>
  </main>
  <footer><span class="footer-brand">拾光 · LOST &amp; FOUND</span><span>让遗失有回音，让善意有归处。</span><span>校园失物招领服务</span></footer>
  <ApplicationDialogs :app="app" />
  <div v-if="state.toast.message" id="toast" role="status" aria-live="polite" aria-atomic="true" class="toast" :class="{ error: state.toast.error }">{{ state.toast.message }}</div>
</template>
