import { computed, reactive } from 'vue';
import { localDate } from './labels.js';

const pages = new Set(['home', 'mine', 'claims', 'notifications', 'profile', 'profile-password',
  'admin-items', 'admin-claims', 'admin-users', 'admin-logs']);
// Fill complete rows in the home grid at its one-, two- and three-column breakpoints.
const searchPageSize = 12;
const blankFilters = () => ({ q: '', type: '', category: '', location: '', status: '', from: '', to: '' });
const blankPublish = () => ({ type: 'LOST', category: '', title: '', description: '', location: '',
  event_date: localDate(), contact: '', hidden_features: '' });

export function useApplication() {
  const state = reactive({
    user: null, csrf: '', categories: [], page: 'home', menuOpen: false,
    loading: false, error: '', rows: [], title: '', info: '', searchPage: 1,
    filters: blankFilters(), search: { total: 0, pageSize: searchPageSize, mode: 'recent', suggestions: {} },
    aiStatus: '正在连接检索服务', toast: { message: '', error: false },
    auth: { open: false, register: false, notice: '', busy: false, username: '', password: '', display_name: '' },
    publish: { open: false, editing: null, draft: blankPublish(), images: [], files: [], busy: false, error: '' },
    detail: { open: false, item: null, matches: null, proof: '', file: null, busy: false, error: '' },
    profile: {}, profileNotice: '', profileError: false, profileBusy: false,
    password: { current_password: '', new_password: '', confirm_password: '' },
  });
  let pendingPage;
  let toastTimer;
  let viewRequest = 0;
  let detailRequest = 0;
  let disposed = false;
  const administrator = computed(() => state.user?.role === 'ADMIN');
  const totalPages = computed(() => Math.ceil(state.search.total / state.search.pageSize));
  const modeNote = computed(() => state.page !== 'home' ? '' : state.search.mode === 'hybrid'
    ? '已过滤低相关结果 · 语义与关键词综合匹配，相关分仅供寻找参考'
    : state.search.mode === 'keyword'
      ? '已过滤低相关结果 · 当前使用关键词检索，语义服务暂不可用。'
      : '按最近更新展示 · 已领取信息可在状态筛选中查看');
  function toast(message, error = false) {
    state.toast = { message, error };
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { state.toast.message = ''; }, 5000);
  }
  async function run(operation) {
    try { return await operation(); }
    catch (error) { toast(error.message, true); }
  }
  function showLogin(notice = '') {
    state.auth.register = false;
    state.auth.notice = notice;
    state.auth.open = true;
  }
  async function api(path, options = {}) {
    const method = options.method || 'GET';
    const headers = { ...options.headers };
    let body = options.body;
    if (method !== 'GET') headers['X-CSRF-Token'] = state.csrf;
    if (body && !(body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(body);
    }
    const response = await fetch(path, { ...options, method, headers, body, credentials: 'same-origin' });
    let result;
    try { result = await response.json(); }
    catch { throw new Error('服务返回异常，请稍后重试'); }
    if (!response.ok) {
      if (response.status === 401 && !['/api/login', '/api/register', '/api/session'].includes(path)) {
        const message = state.user || result.error?.includes('过期')
          ? '登录态过期，请重新登录后再操作' : '请先登录后再操作';
        state.user = null;
        state.csrf = '';
        state.menuOpen = false;
        try { await session(); } catch { /* Leave the draft intact when reconnecting fails. */ }
        showLogin(message);
        throw new Error(message);
      }
      throw new Error(result.error || '操作失败');
    }
    return result;
  }
  async function session() {
    const result = await api('/api/session');
    state.user = result.user;
    state.csrf = result.csrf;
    state.categories = result.categories;
    if (!state.user) state.menuOpen = false;
  }
  async function requireLogin() {
    const wasLoggedIn = !!state.user;
    await session();
    if (state.user) return true;
    const message = wasLoggedIn ? '登录态过期，请重新登录后再操作' : '请先登录后再操作';
    showLogin(message);
    if (wasLoggedIn) toast(message, true);
    return false;
  }
  function routePage() {
    const page = window.location.hash.slice(1);
    return pages.has(page) ? page : 'home';
  }
  async function navigate(page, updateHistory = true) {
    if (!pages.has(page)) page = 'home';
    const request = ++viewRequest;
    if (page !== 'home' && !await requireLogin()) { pendingPage = page; return; }
    if (request !== viewRequest || disposed) return;
    if (page.startsWith('admin-') && !administrator.value) throw new Error('此操作需要管理员权限');
    state.menuOpen = false;
    state.page = page;
    if (updateHistory && window.location.hash !== '#' + page) window.history.pushState(null, '', '#' + page);
    state.error = '';
    state.loading = true;
    state.rows = [];
    state.info = '';
    try {
      if (page === 'home') { await loadSearch(request); return; }
      if (page.startsWith('profile')) {
        const user = await api('/api/account/profile');
        if (request !== viewRequest || disposed) return;
        state.user = user;
        state.profile = { ...user, current_password: '' };
        state.profileNotice = '';
        state.password = { current_password: '', new_password: '', confirm_password: '' };
        state.title = '个人信息';
        state.info = '管理你的资料与账号';
        return;
      }
      const endpoint = page === 'mine' ? '/api/mine/items' : page === 'claims'
        ? '/api/mine/claims' : page === 'notifications' ? '/api/notifications' : '/api/admin/' + page.slice(6);
      const rows = await api(endpoint);
      if (request !== viewRequest || disposed) return;
      state.rows = rows;
      state.title = { mine: '我的发布', claims: '我的申领', notifications: '站内消息',
        'admin-items': '全部信息与审核', 'admin-claims': '申领核验与交接',
        'admin-users': '账号管理', 'admin-logs': '操作记录' }[page];
      state.info = page === 'notifications' ? `${rows.filter(row => !row.is_read).length} 条未读`
        : `${rows.length} 条${page === 'claims' ? '申请' : '记录'}`;
    } catch (error) {
      if (request === viewRequest) { state.error = error.message; toast(error.message, true); }
    } finally {
      if (request === viewRequest) state.loading = false;
    }
  }
  async function loadSearch(request = ++viewRequest) {
    state.loading = true;
    state.error = '';
    try {
      const filters = new URLSearchParams({ ...state.filters, page: String(state.searchPage), pageSize: String(searchPageSize) });
      const result = await api('/api/items?' + filters);
      if (request !== viewRequest || state.page !== 'home' || disposed) return;
      state.search = result;
      state.rows = result.items;
      state.title = '正在寻找的相遇';
      state.info = `${result.total} 条线索`;
    } catch (error) {
      if (request === viewRequest) { state.error = error.message; toast(error.message, true); }
    } finally {
      if (request === viewRequest) state.loading = false;
    }
  }
  async function search() { state.searchPage = 1; await loadSearch(); }
  async function resetSearch() { state.filters = blankFilters(); await search(); }
  async function applyHints() {
    const hints = state.search.suggestions || {};
    for (const key of ['category', 'location']) if (hints[key]) state.filters[key] = hints[key];
    if (hints.date) state.filters.from = state.filters.to = hints.date;
    await search();
  }
  async function changePage(delta) {
    const next = state.searchPage + delta;
    if (next < 1 || next > totalPages.value || state.loading) return;
    state.searchPage = next;
    await loadSearch();
  }
  async function login() {
    if (state.auth.busy) return;
    state.auth.busy = true;
    state.auth.notice = '';
    const registering = state.auth.register;
    const body = { username: state.auth.username, password: state.auth.password, display_name: state.auth.display_name };
    try {
      await session();
      if (registering) {
        await api('/api/register', { method: 'POST', body });
        state.auth.register = false;
        state.auth.notice = '注册成功，正在登录';
      }
      const result = await api('/api/login', { method: 'POST', body });
      state.user = result.user;
      state.csrf = result.csrf;
      state.auth.open = false;
      state.auth.password = '';
      toast(registering ? '注册成功，登录成功' : '登录成功');
      const destination = pendingPage || state.page;
      pendingPage = undefined;
      await navigate(destination);
    } catch (error) {
      state.auth.notice = error.message;
      toast(error.message, true);
    } finally { state.auth.busy = false; }
  }
  async function logout() {
    await api('/api/logout', { method: 'POST' });
    clearPrivateDrafts();
    await session();
    await navigate('home');
    toast('已退出登录');
  }
  function clearPrivateDrafts() {
    state.publish.open = state.detail.open = false;
    state.publish.draft = blankPublish();
    state.publish.files = [];
    state.publish.images = [];
    state.publish.editing = null;
    state.publish.error = state.detail.error = '';
    state.detail.item = null;
    state.detail.matches = null;
    state.detail.proof = '';
    state.detail.file = null;
    state.profile = {};
    state.password = { current_password: '', new_password: '', confirm_password: '' };
    state.auth.password = '';
    pendingPage = undefined;
  }
  async function openPublish(id) {
    if (!await requireLogin()) return;
    const item = id ? await api('/api/items/' + id) : null;
    state.publish.editing = id || null;
    state.publish.draft = item ? Object.fromEntries(Object.keys(blankPublish()).map(key => [key, item[key] || '']))
      : { ...blankPublish(), category: state.categories[0] || '', location: state.user.default_address || '' };
    state.publish.images = item?.images || [];
    state.publish.files = [];
    state.publish.error = '';
    state.publish.open = true;
  }
  async function upload(file, kind) {
    if (file.size > 5242880) throw new Error('单张图片不能超过 5MB');
    if (!['image/jpeg', 'image/png'].includes(file.type)) throw new Error('请使用 JPEG 或 PNG 图片');
    const body = new FormData();
    body.append('file', file);
    return (await api('/api/uploads?kind=' + kind, { method: 'POST', body })).id;
  }
  async function savePublish() {
    if (state.publish.busy) return;
    state.publish.busy = true;
    state.publish.error = '';
    try {
      if (!await requireLogin()) return;
      if (state.publish.files.length > 3) throw new Error('最多上传三张图片');
      const images = state.publish.files.length
        ? await Promise.all(state.publish.files.map(file => upload(file, 'PUBLIC'))) : state.publish.images;
      const id = state.publish.editing;
      const adminEditing = administrator.value && !!id;
      await api('/api/items' + (id ? '/' + id : ''), { method: id ? 'PUT' : 'POST', body: { ...state.publish.draft, images } });
      state.publish.open = false;
      toast(adminEditing ? '更改已确认，已生效' : '提交成功，请等待管理员审核');
      await navigate(state.page.startsWith('admin-') ? state.page : 'mine');
    } catch (error) { state.publish.error = error.message; toast(error.message, true); }
    finally { state.publish.busy = false; }
  }
  async function openDetail(id) {
    const request = ++detailRequest;
    const item = await api('/api/items/' + id);
    if (request !== detailRequest || disposed) return;
    state.detail.item = item;
    state.detail.matches = null;
    state.detail.proof = '';
    state.detail.file = null;
    state.detail.error = '';
    state.detail.open = true;
  }
  async function saveClaim() {
    if (state.detail.busy) return;
    state.detail.busy = true;
    state.detail.error = '';
    try {
      if (!await requireLogin()) return;
      const body = { proof: state.detail.proof };
      if (state.detail.file) body.proof_attachment_id = await upload(state.detail.file, 'PROOF');
      await api('/api/items/' + state.detail.item.id + '/claims', { method: 'POST', body });
      state.detail.open = false;
      toast('申请已提交，审核结果会通过站内消息通知');
      await navigate('claims');
    } catch (error) { state.detail.error = error.message; toast(error.message, true); }
    finally { state.detail.busy = false; }
  }
  async function saveProfile() {
    if (state.profileBusy) return;
    state.profileBusy = true;
    state.profileNotice = '';
    try {
      const changed = state.profile.username.trim().toLowerCase() !== state.user.username;
      state.user = await api('/api/account/profile', { method: 'PUT', body: state.profile });
      state.profile = { ...state.user, current_password: '' };
      state.profileError = false;
      state.profileNotice = changed ? '保存成功，下次请使用新的登录账号登录。' : '个人信息已保存。';
      toast('个人信息已保存');
    } catch (error) {
      state.profileError = true;
      state.profileNotice = error.message;
      toast(error.message, true);
    } finally { state.profileBusy = false; }
  }
  async function savePassword() {
    if (state.profileBusy) return;
    state.profileBusy = true;
    try {
      if (state.password.new_password !== state.password.confirm_password) throw new Error('两次输入的新密码不一致');
      await api('/api/account/password', { method: 'POST', body: state.password });
      clearPrivateDrafts();
      await session();
      await navigate('home');
      showLogin('密码已修改，请使用新密码重新登录。');
      toast('密码已修改，请重新登录');
    } catch (error) {
      state.profileError = true;
      state.profileNotice = error.message;
      toast(error.message, true);
    } finally { state.profileBusy = false; }
  }
  async function deleteAccount() {
    const password = window.prompt('注销后将匿名化账号，保留必要的业务记录。请先结束进行中的业务，并输入密码确认。');
    if (password === null) return;
    await api('/api/account', { method: 'DELETE', body: { password } });
    clearPrivateDrafts();
    await session();
    await navigate('home');
    toast('账号已注销');
  }
  async function action(action, id) {
    if (action === 'detail') return openDetail(id);
    if (action === 'edit') return openPublish(id);
    if (action === 'matches') {
      const result = await api('/api/items/' + id + '/matches');
      state.detail.item = null;
      state.detail.matches = result.items;
      state.detail.open = true;
      return;
    }
    if (action === 'read') {
      await api('/api/notifications/read', { method: 'POST' });
      return navigate('notifications');
    }
    let path, method = 'POST', body = {};
    if (['close', 'delete', 'resolve'].includes(action)) {
      if (!window.confirm(action === 'delete' ? '确认删除这条信息？' : '确认结束这条信息？关闭时将同时结束未完成的申领。')) return;
      path = '/api/items/' + id + (action === 'delete' ? '' : '/' + action);
      if (action === 'delete') method = 'DELETE';
    } else if (action === 'withdraw') {
      if (!window.confirm('确认撤回申请？')) return;
      path = '/api/claims/' + id + '/withdraw';
    } else if (action.startsWith('review-')) {
      const approve = action === 'review-approve';
      const reason = window.prompt(approve ? '审核说明（可留空）' : '请填写驳回原因', '');
      if (reason === null) return;
      path = '/api/admin/items/' + id + '/review';
      body = { approve, reason };
    } else if (action.startsWith('claim-')) {
      const operation = action.slice(6);
      if (operation === 'complete' && !window.confirm('请确认物品已经线下交接完成，再标记已领取。')) return;
      const reason = window.prompt('处理说明' + (['reject', 'cancel'].includes(operation) ? '（必填）' : '（可留空）'), '');
      if (reason === null) return;
      path = '/api/admin/claims/' + id + '/' + operation;
      body = { reason };
    } else if (action.startsWith('user-')) {
      const reason = window.prompt('请填写账号处理原因。注销前必须先结束该用户进行中的业务。', '');
      if (reason === null) return;
      path = '/api/admin/users/' + id + '/' + action.slice(5);
      body = { reason };
    }
    if (path) {
      await api(path, { method, body });
      toast('操作已完成');
      await navigate(state.page);
    }
  }
  async function initialize() {
    try {
      await session();
      await navigate(routePage());
      try {
        const health = await api('/api/health');
        state.aiStatus = health.ai ? '本地语义检索已连接' : '关键词检索可用 · 语义服务未连接';
      } catch { state.aiStatus = '检索服务连接异常'; }
    } catch (error) { state.error = error.message; toast(error.message, true); }
  }
  function dispose() { disposed = true; viewRequest++; detailRequest++; clearTimeout(toastTimer); }
  return { state, administrator, totalPages, modeNote, run, toast, api, session, showLogin, requireLogin,
    routePage, navigate, search, resetSearch, applyHints, changePage, login, logout, openPublish,
    savePublish, openDetail, saveClaim, saveProfile, savePassword, deleteAccount, action, initialize, dispose };
}
