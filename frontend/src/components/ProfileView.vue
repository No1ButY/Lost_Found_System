<script setup>
import { computed } from 'vue';
const props = defineProps({ state: Object });
const emit = defineEmits(['navigate', 'save-profile', 'save-password']);
const administrator = computed(() => props.state.user?.role === 'ADMIN');
const usernameChanged = computed(() => props.state.profile.username?.trim().toLowerCase() !== props.state.user?.username);
</script>

<template>
  <div v-if="state.user" class="panel profile-panel">
    <section class="profile-summary"><span class="profile-avatar" aria-hidden="true">{{ state.user.display_name.slice(0, 1) }}</span><div><h3>{{ state.user.display_name }}</h3><p>{{ administrator ? '管理员' : '校园用户' }} · 登录账号 {{ state.user.username }}</p></div></section>
    <div class="profile-tabs" aria-label="个人信息栏目"><button v-for="[name, label] in [['profile', '基本资料'], ['profile-password', '修改密码']]" :key="name" type="button" :class="{ active: state.page === name }" :aria-current="state.page === name ? 'page' : undefined" @click="emit('navigate', name)">{{ label }}</button></div>
    <form v-if="state.page === 'profile'" id="profile-form" class="stack profile-form" @submit.prevent="emit('save-profile')">
      <h3>基本资料</h3>
      <div class="form-grid"><label>登录账号<input v-model="state.profile.username" name="username" required minlength="3" maxlength="30" pattern="[A-Za-z0-9_]+" autocomplete="username" :readonly="administrator"></label><label>显示昵称<input v-model="state.profile.display_name" name="display_name" required maxlength="30" autocomplete="nickname"></label></div>
      <p class="muted">{{ administrator ? '管理员登录账号固定为 admin，昵称可以修改。' : '登录账号用于登录，支持 3～30 位字母、数字和下划线；昵称用于页面展示。' }}</p>
      <label v-if="usernameChanged && !administrator">当前密码 · 修改登录账号时验证<input v-model="state.profile.current_password" name="current_password" type="password" required maxlength="128" autocomplete="current-password"></label>
      <label>电话号码 <span class="field-optional">可留空</span><input v-model="state.profile.phone" name="phone" type="tel" maxlength="25" autocomplete="tel" placeholder="填写手机号或含区号的电话号码"></label>
      <label>默认地址 <span class="field-optional">可留空</span><input v-model="state.profile.default_address" name="default_address" maxlength="100" autocomplete="street-address" placeholder="例如：图书馆二楼、自习室"></label>
      <p class="muted">电话号码和默认地址仅在本人资料中展示。默认地址可在新发布时填入地点，发布前可以修改。</p>
      <p v-if="state.profileNotice" id="profile-notice" class="profile-notice" :class="{ error: state.profileError }" role="status">{{ state.profileNotice }}</p>
      <div class="profile-buttons"><button class="button primary" type="submit" :disabled="state.profileBusy">保存个人信息</button><button class="button outline" type="button" @click="emit('navigate', 'home')">返回广场</button></div>
    </form>
    <form v-else id="password-form" class="stack profile-form" @submit.prevent="emit('save-password')">
      <h3>修改登录密码</h3><p class="muted">修改成功后，请使用新密码重新登录。</p>
      <label>当前密码<input v-model="state.password.current_password" name="current_password" type="password" required minlength="1" maxlength="128" autocomplete="current-password"></label>
      <label>新密码<input v-model="state.password.new_password" name="new_password" type="password" required minlength="8" maxlength="128" autocomplete="new-password" placeholder="8～128 位字符"></label>
      <label>确认新密码<input v-model="state.password.confirm_password" name="confirm_password" type="password" required minlength="8" maxlength="128" autocomplete="new-password"></label>
      <p v-if="state.profileNotice" id="profile-notice" class="profile-notice" :class="{ error: state.profileError }" role="status">{{ state.profileNotice }}</p>
      <div><button class="button primary" type="submit" :disabled="state.profileBusy">保存新密码</button></div>
    </form>
  </div>
</template>
