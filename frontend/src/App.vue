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
import AppIcon from './components/AppIcon.vue';
import luckyMascot from './assets/lucky-mascot.jpg';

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
    <section v-if="state.page === 'home'" id="hero" class="page-intro">
      <div><h1>寻物广场</h1><p>丢了东西，或是捡到了什么？在这里查找和发布。</p></div>
      <button class="button primary" @click="publish"><AppIcon name="plus" />发布信息</button>
    </section>
    <div class="workspace" :class="{ 'profile-layout': state.page.startsWith('profile'), 'workspace-wide': state.page !== 'home' }"><div class="main-column">
      <SearchPanel v-if="state.page === 'home'" :filters="state.filters" :categories="state.categories" :hints="state.search.suggestions" :busy="state.loading" @search="app.search" @reset="app.resetSearch" @apply="app.applyHints" />
      <div class="section-heading"><h2 id="section-title">{{ state.title }}</h2><span id="result-info" class="muted">{{ state.info }}</span></div>
      <div v-if="state.page.startsWith('admin-') && administrator" id="admin-tabs" class="tabs"><button v-for="[name, label] in [['items', '信息审核'], ['claims', '申领管理'], ['users', '账号管理'], ['logs', '操作记录']]" :key="name" :class="{ active: state.page === 'admin-' + name }" @click="go('admin-' + name)">{{ label }}</button></div>
      <p v-if="modeNote" id="mode-note" class="mode-note">{{ modeNote }}</p>
      <div id="content" aria-live="polite" :aria-busy="state.loading">
        <div v-if="state.loading" class="loading" role="status"><p>正在加载信息…</p><div class="loading-lines" aria-hidden="true"><span></span><span></span><span></span></div></div>
        <div v-else-if="state.error" class="empty"><AppIcon name="inbox" /><h3>暂时无法读取</h3><p>{{ state.error }}</p><button class="button outline" @click="go(state.page)">重新加载</button></div>
        <ProfileView v-else-if="state.page.startsWith('profile')" :state="state" @navigate="go" @save-profile="app.saveProfile" @save-password="app.savePassword" />
        <template v-else-if="state.rows.length">
          <div v-if="['home', 'mine'].includes(state.page)" class="cards"><ItemCard v-for="item in state.rows" :key="item.id" :item="item" :own="state.page === 'mine'" :owner-name="state.user?.display_name" @open="detail" @action="act" /></div>
          <template v-else-if="state.page === 'claims'"><ClaimRow v-for="claim in state.rows" :key="claim.id" :claim="claim" @action="act" /></template>
          <template v-else-if="state.page === 'notifications'"><button class="button outline" @click="act('read')">全部标为已读</button><article v-for="message in state.rows" :key="message.id" class="list-row" :class="{ unread: !message.is_read }"><p>{{ message.message }}</p><span class="muted">{{ dateTime(message.created_at) }}</span></article></template>
          <AdminList v-else-if="state.page.startsWith('admin-') && administrator" :rows="state.rows" :section="state.page.slice(6)" @action="act" />
        </template>
        <div v-else class="empty"><AppIcon name="inbox" /><h3>{{ state.page === 'notifications' ? '暂时没有新消息' : state.page === 'claims' ? '还没有申领记录' : state.page === 'mine' ? '还没有发布信息' : state.page.startsWith('admin-') ? '暂无相关记录' : '没有找到相关物品' }}</h3><p>{{ state.page === 'notifications' ? '审核和申领有进展时，会在这里告诉你。' : state.page === 'claims' ? '找到可能属于你的招领物品后，可在详情中提交申领证明。' : state.page === 'mine' ? '发布寻物或招领信息，通过审核后会出现在广场。' : state.page.startsWith('admin-') ? '后续记录会显示在这里。' : '试试减少筛选条件，或换一个物品特征搜索。' }}</p><div class="empty-actions"><button v-if="state.page === 'home'" class="button outline" @click="app.resetSearch">重置筛选</button><button v-if="['home', 'mine'].includes(state.page)" class="button outline" @click="publish">发布信息</button><button v-if="state.page === 'claims'" class="button outline" @click="go('home')">去广场查找</button></div></div>
      </div>
      <div v-if="state.page === 'home' && totalPages > 1 && !state.error" id="pagination" class="pagination"><button :disabled="state.searchPage === 1 || state.loading" @click="app.changePage(-1)">上一页</button><span>{{ state.searchPage }} / {{ totalPages }}</span><button :disabled="state.searchPage >= totalPages || state.loading" @click="app.changePage(1)">下一页</button></div>
      <div v-if="state.page === 'mine' && !administrator" id="account-actions"><button id="delete-account" class="text-button danger" @click="app.run(app.deleteAccount)">注销我的账号</button></div>
    </div>
    <aside v-if="state.page === 'home'" class="community-notes" aria-label="使用提示">
      <section class="aside-intro"><h3>找东西，从这里开始</h3><p>直接描述物品，也可以按类别、地点和日期缩小范围。</p><dl><dt>物品特征</dt><dd>名称、颜色、品牌，记得多少写多少。</dd><dt>时间与地点</dt><dd>填写遗失或拾取的位置和日期。</dd><dt>核验与交接</dt><dd>申领时提供证明，由管理员核验后安排交接。</dd></dl></section>
      <section class="privacy-note"><h3><AppIcon name="shield" />保护个人信息</h3><p>公开描述和图片请隐去完整证件号码、联系方式及核验秘密。联系方式只向有权限的人开放。</p></section>
      <div class="service-status"><span id="ai-state">{{ state.aiStatus }}</span></div>
      <figure class="lucky-mascot" aria-label="首页小彩蛋"><img :src="luckyMascot" width="64" height="73" alt="" loading="lazy"><figcaption>找东西也需要<br>一点鼠鼠的祝福。</figcaption></figure>
    </aside></div>
  </main>
  <footer><span class="footer-brand">拾光</span><span>校园失物招领服务</span><span>核验清楚，再安心交接。</span></footer>
  <ApplicationDialogs :app="app" />
  <div v-if="state.toast.message" id="toast" role="status" aria-live="polite" aria-atomic="true" class="toast" :class="{ error: state.toast.error }">{{ state.toast.message }}</div>
</template>
