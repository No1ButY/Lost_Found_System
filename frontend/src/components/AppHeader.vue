<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
import AppIcon from './AppIcon.vue';
const props = defineProps({ user: Object, page: String, menuOpen: Boolean });
const emit = defineEmits(['navigate', 'login', 'logout', 'menu']);
const account = ref();
const toggle = ref();
const navigation = [['home', '寻物广场'], ['mine', '我的发布'], ['claims', '我的申领'], ['notifications', '消息']];
function outside(event) { if (!account.value?.contains(event.target)) emit('menu', false); }
function escape(event) {
  if (event.key === 'Escape' && props.menuOpen) { emit('menu', false); toggle.value?.focus(); }
}
onMounted(() => {
  document.addEventListener('click', outside);
  document.addEventListener('focusin', outside);
  document.addEventListener('keydown', escape);
});
onBeforeUnmount(() => {
  document.removeEventListener('click', outside);
  document.removeEventListener('focusin', outside);
  document.removeEventListener('keydown', escape);
});
</script>

<template>
  <header class="topbar">
    <a class="brand" href="#home" aria-label="拾光首页" @click.prevent="emit('navigate', 'home')"><span class="brand-icon"><AppIcon name="search" /></span><span>拾光<small>失物招领</small></span></a>
    <nav aria-label="主导航">
      <button v-for="[name, label] in navigation" :key="name" class="nav" :class="{ active: page === name }" :aria-current="page === name ? 'page' : undefined" :data-page="name" @click="emit('navigate', name)">{{ label }}</button>
      <button v-if="user?.role === 'ADMIN'" class="nav" :class="{ active: page.startsWith('admin-') }" :aria-current="page.startsWith('admin-') ? 'page' : undefined" data-page="admin-items" @click="emit('navigate', 'admin-items')">管理工作台</button>
    </nav>
    <div class="account">
      <button v-if="!user" id="auth-button" class="button outline" @click="emit('login')">登录 / 注册</button>
      <div v-else id="user-account" ref="account" class="user-account">
        <button id="user-toggle" ref="toggle" class="user-toggle" type="button" :aria-expanded="menuOpen" aria-controls="user-menu" @click="emit('menu', !menuOpen)"><span class="account-avatar" aria-hidden="true">{{ user.display_name.slice(0, 1) }}</span><span id="user-name">{{ user.display_name }}</span><AppIcon name="chevron" /></button>
        <div v-if="menuOpen" id="user-menu" class="user-menu" aria-label="个人账号">
          <p class="menu-account">登录账号：{{ user.username }}</p>
          <button v-for="[name, label] in [['profile', '个人信息'], ['profile-password', '修改密码'], ['mine', '我的发布'], ['claims', '我的申领']]" :key="name" type="button" :data-page="name" @click="emit('navigate', name)">{{ label }}</button>
          <div class="menu-divider"></div><button id="logout" class="danger" type="button" @click="emit('logout')">退出登录</button>
        </div>
      </div>
    </div>
  </header>
</template>
