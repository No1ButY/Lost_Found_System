import { afterEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import App from '../src/App.vue';

const user = () => ({ id: 7, username: 'verify_user', display_name: '测试用户', role: 'USER', phone: '', default_address: '' });
const item = () => ({ id: 21, owner_id: 9, type: 'FOUND', title: '黑色折叠伞', category: '雨伞', description: '图书馆拾到的一把黑色折叠雨伞', location: '图书馆', event_date: '2026-11-20', status: 'OPEN', owner_name: '拾物者', images: [], claim_count: 0 });
const mounted = [];
afterEach(() => { mounted.splice(0).forEach(wrapper => wrapper.unmount()); });
async function environment(options = {}) {
  const server = { user: options.user === undefined ? user() : options.user, calls: [], items: options.items || [item()], rows: [], total: 1, suggestions: {}, csrf: 'test-token', ...options };
  vi.stubGlobal('fetch', vi.fn(async (path, init = {}) => {
    const call = { path, method: init.method || 'GET', headers: init.headers, body: typeof init.body === 'string' ? JSON.parse(init.body) : init.body };
    server.calls.push(call);
    let data;
    const special = await server.respond?.(call);
    if (special) return { ok: special.status < 400, status: special.status, json: async () => special.data };
    if (path === '/api/session') data = { user: server.user, csrf: server.csrf, categories: ['雨伞', '其他'] };
    else if (path === '/api/health') data = { ok: true, ai: true };
    else if (path.startsWith('/api/items?')) {
      const params = new URLSearchParams(path.split('?')[1]);
      const pageSize = Number(params.get('pageSize') || 10);
      const offset = (Number(params.get('page') || 1) - 1) * pageSize;
      data = { items: server.items.slice(offset, offset + pageSize), total: server.total, pageSize, mode: 'hybrid', suggestions: server.suggestions };
    }
    else if (path === '/api/login') { server.user ||= user(); data = { user: server.user, csrf: 'login-token' }; }
    else if (path === '/api/logout' || path === '/api/account/password' || path === '/api/account') { server.user = null; data = { ok: true }; }
    else if (path === '/api/account/profile') { if (call.method === 'PUT') server.user = { ...server.user, ...call.body }; data = server.user; }
    else if (path.startsWith('/api/uploads')) data = { id: 88 };
    else if (path.endsWith('/matches')) data = { items: server.items };
    else if (/^\/api\/items\/\d+$/.test(path) && call.method === 'GET') data = server.items.find(row => row.id === Number(path.split('/').at(-1)));
    else if (/^\/api\/(mine|admin|notifications)/.test(path) && call.method === 'GET') data = server.rows;
    else data = { ok: true };
    return { ok: true, status: 200, json: async () => data };
  }));
  const wrapper = mount(App, { attachTo: document.body });
  mounted.push(wrapper);
  await flushPromises();
  return { wrapper, app: wrapper.vm.app, server };
}
const calls = (server, path, method) => server.calls.filter(call => call.path.startsWith(path) && (!method || call.method === method));
async function credentials(wrapper) {
  await wrapper.get('#auth-form [name=username]').setValue('verify_user');
  await wrapper.get('#auth-form [name=password]').setValue('password123');
  await wrapper.get('#auth-form').trigger('submit');
  await flushPromises();
}

describe('Vue application workflows', () => {
  it('fills complete home rows and visits every result once across three pages', async () => {
    const items = Array.from({ length: 27 }, (_, i) => ({ ...item(), id: i + 1, title: `Result ${i + 1}` }));
    const { wrapper, server } = await environment({ items, total: items.length });
    const seen = [];
    for (const [page, count] of [[1, 12], [2, 12], [3, 3]]) {
      const cards = wrapper.findAll('#content .item-card');
      expect(cards).toHaveLength(count);
      expect(wrapper.get('#pagination span').text()).toBe(`${page} / 3`);
      seen.push(...cards.map(card => card.get('h3').text()));
      if (page < 3) {
        for (const columns of [1, 2, 3]) expect(cards.length % columns).toBe(0);
        expect(wrapper.get('#pagination button:last-child').element.disabled).toBe(false);
        await wrapper.get('#pagination button:last-child').trigger('click');
        await flushPromises();
      }
    }
    expect(seen).toEqual(items.map(row => row.title));
    expect(wrapper.get('#pagination button:last-child').element.disabled).toBe(true);
    expect(calls(server, '/api/items?').map(call => new URLSearchParams(call.path.split('?')[1]).get('pageSize'))).toEqual(['12', '12', '12']);
    await wrapper.get('#pagination button:first-child').trigger('click');
    await flushPromises();
    expect(wrapper.findAll('#content .item-card').map(card => card.get('h3').text())).toEqual(items.slice(12, 24).map(row => row.title));
    await wrapper.get('#search-form').trigger('submit');
    await flushPromises();
    expect(wrapper.get('#pagination span').text()).toBe('1 / 3');
    expect(wrapper.findAll('#content .item-card').map(card => card.get('h3').text())).toEqual(items.slice(0, 12).map(row => row.title));
  });
  it('keeps the small decorative mascot on the public home page only', async () => {
    const { wrapper, app } = await environment();
    expect(wrapper.get('.lucky-mascot img').attributes()).toMatchObject({ alt: '', width: '64', height: '73' });
    expect(wrapper.get('[data-page=home]').attributes('aria-current')).toBe('page');
    await app.navigate('mine');
    expect(wrapper.find('.lucky-mascot').exists()).toBe(false);
    expect(wrapper.find('aside').exists()).toBe(false);
  });
  it('opens a result using Space', async () => {
    const { wrapper } = await environment();
    await wrapper.get('.item-card').trigger('keydown', { key: ' ' });
    await flushPromises();
    expect(wrapper.get('.detail-title').text()).toBe('黑色折叠伞');
  });
  it('offers search recovery and a relevant claims empty state', async () => {
    const { wrapper, app, server } = await environment({ items: [] });
    expect(wrapper.get('.empty h3').text()).toBe('没有找到相关物品');
    expect(wrapper.findAll('.empty button').map(button => button.text())).toEqual(['重置筛选', '发布信息']);
    await app.navigate('claims');
    expect(wrapper.get('.empty button').text()).toBe('去广场查找');
    await wrapper.get('.empty button').trigger('click');
    await flushPromises();
    expect(app.state.page).toBe('home');
    expect(calls(server, '/api/items?').length).toBeGreaterThan(1);
  });
  it('renders search results and opens details with the keyboard', async () => {
    const { wrapper } = await environment();
    expect(wrapper.get('#ai-state').text()).toContain('已连接');
    await wrapper.get('.item-card').trigger('keydown', { key: 'Enter' });
    await flushPromises();
    expect(wrapper.get('.detail-title').text()).toBe('黑色折叠伞');
    expect(wrapper.find('.private-info').exists()).toBe(false);
  });
  it('escapes item titles and profile names', async () => {
    const malicious = '<img src=x onerror=alert(1)>';
    const { wrapper, app } = await environment({ items: [{ ...item(), title: malicious }], user: { ...user(), display_name: '<script>alert(1)</script>' } });
    expect(wrapper.get('.card-title-row h3').text()).toBe(malicious);
    expect(wrapper.find('.card-title-row img').exists()).toBe(false);
    await app.navigate('profile');
    expect(wrapper.find('script').exists()).toBe(false);
  });
  it('logs in through the Vue form with a CSRF token', async () => {
    const { wrapper, app, server } = await environment({ user: null });
    await wrapper.get('#auth-button').trigger('click'); await flushPromises();
    await credentials(wrapper);
    expect(app.state.user.username).toBe('verify_user');
    expect(calls(server, '/api/login')[0].headers['X-CSRF-Token']).toBe('test-token');
    expect(app.state.auth.open).toBe(false);
  });
  it('registers then logs in', async () => {
    const { wrapper, app, server } = await environment({ user: null });
    app.showLogin(); await flushPromises();
    await wrapper.get('#auth-toggle').trigger('click');
    await wrapper.get('#auth-form [name=display_name]').setValue('新同学');
    await credentials(wrapper);
    expect(calls(server, '/api/register', 'POST')).toHaveLength(1);
    expect(app.state.user).toBeTruthy();
  });
  it('does not register twice when the first automatic login fails', async () => {
    let failures = 1;
    const { app, server } = await environment({ user: null, respond: call => call.path === '/api/login' && failures-- > 0 ? { status: 500, data: { error: '连接失败' } } : null });
    app.state.auth.register = true; await app.login(); await app.login();
    expect(calls(server, '/api/register', 'POST')).toHaveLength(1);
    expect(app.state.auth.open).toBe(false);
  });
  it('permits the existing six digit admin password but requires eight characters on registration', async () => {
    const { wrapper, app } = await environment({ user: null });
    app.showLogin(); await flushPromises();
    expect(wrapper.get('#auth-form [name=password]').attributes('minlength')).toBe('1');
    await wrapper.get('#auth-toggle').trigger('click');
    expect(wrapper.get('#auth-form [name=password]').attributes('minlength')).toBe('8');
  });
  it('returns to a protected deep link after login', async () => {
    history.replaceState(null, '', '#mine');
    const { wrapper, app } = await environment({ user: null });
    expect(app.state.auth.open).toBe(true);
    await credentials(wrapper);
    expect(app.state.page).toBe('mine');
  });
  it('responds to browser hash navigation', async () => {
    const { app } = await environment();
    history.replaceState(null, '', '#claims'); window.dispatchEvent(new HashChangeEvent('hashchange'));
    await flushPromises(); expect(app.state.page).toBe('claims');
  });
  it('closes the account menu on Escape and outside click', async () => {
    const { wrapper, app } = await environment();
    await wrapper.get('#user-toggle').trigger('click'); expect(app.state.menuOpen).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); await flushPromises();
    expect(app.state.menuOpen).toBe(false);
    await wrapper.get('#user-toggle').trigger('click'); document.body.click();
    expect(app.state.menuOpen).toBe(false);
  });
  it('applies search suggestions only when requested and resets pagination', async () => {
    const { wrapper, app, server } = await environment({ suggestions: { category: '雨伞', location: '图书馆', date: '2026-11-20' }, total: 30 });
    expect(app.state.filters.location).toBe('');
    await wrapper.get('#query').setValue('黑伞'); await wrapper.get('#search-form').trigger('submit'); await flushPromises();
    expect(new URLSearchParams(calls(server, '/api/items?').at(-1).path.split('?')[1]).get('q')).toBe('黑伞');
    await app.changePage(1); expect(app.state.searchPage).toBe(2);
    await wrapper.get('#suggestions button').trigger('click'); await flushPromises();
    expect(app.state.searchPage).toBe(1);
    expect(app.state.filters.from).toBe('2026-11-20');
    expect(app.state.filters.to).toBe('2026-11-20');
  });
  it('ignores a slow search response after navigation', async () => {
    const { app, server } = await environment();
    let finish;
    server.respond = call => call.path.startsWith('/api/items?') ? new Promise(resolve => { finish = resolve; }) : null;
    const pending = app.search(); await flushPromises();
    server.rows = [{ ...item(), id: 55 }]; await app.navigate('mine');
    finish({ status: 200, data: { items: [item()], total: 1, pageSize: 10 } }); await pending;
    expect(app.state.rows[0].id).toBe(55);
  });
  it('prefills only the default location when publishing', async () => {
    const { app } = await environment({ user: { ...user(), phone: '13800138000', default_address: '图书馆二楼' } });
    await app.openPublish();
    expect(app.state.publish.draft.location).toBe('图书馆二楼');
    expect(app.state.publish.draft.contact).toBe('');
  });
  it('preserves a publish draft on 401 without replaying the write after login', async () => {
    const { app, server } = await environment(); await app.openPublish();
    app.state.publish.draft.title = '不能丢的草稿';
    server.respond = call => call.path === '/api/items' && call.method === 'POST' ? { status: 401, data: { error: '登录已过期' } } : null;
    await app.savePublish(); expect(app.state.auth.open).toBe(true);
    expect(app.state.publish.draft.title).toBe('不能丢的草稿');
    await app.login();
    expect(calls(server, '/api/items', 'POST')).toHaveLength(1);
  });
  it('requires login before opening a new publishing form', async () => {
    const { app, server } = await environment(); server.user = null; await app.openPublish();
    expect(app.state.publish.open).toBe(false); expect(app.state.auth.open).toBe(true);
  });
  it('reports CSRF rejection without claiming the session has expired', async () => {
    const { app, server } = await environment();
    server.respond = call => call.path === '/api/items' ? { status: 403, data: { error: 'CSRF 校验失败' } } : null;
    await app.openPublish(); await app.savePublish();
    expect(app.state.auth.open).toBe(false); expect(app.state.toast.message).toContain('CSRF');
  });
  it('uploads public images with CSRF and posts the resulting ids', async () => {
    const { app, server } = await environment(); await app.openPublish();
    app.state.publish.files = [new File(['png'], 'photo.png', { type: 'image/png' })];
    await app.savePublish();
    const upload = calls(server, '/api/uploads?kind=PUBLIC')[0];
    expect(upload.headers['X-CSRF-Token']).toBe('test-token'); expect(upload.body).toBeInstanceOf(FormData);
    expect(calls(server, '/api/items', 'POST')[0].body.images).toEqual([88]);
    expect(app.state.page).toBe('mine');
  });
  it('rejects more than three images before uploading', async () => {
    const { app, server } = await environment(); await app.openPublish();
    app.state.publish.files = Array(4).fill(new File(['x'], 'p.png', { type: 'image/png' }));
    await app.savePublish(); expect(calls(server, '/api/uploads')).toHaveLength(0);
    expect(app.state.toast.message).toContain('三张');
  });
  it('uploads a protected proof image and submits a claim', async () => {
    const { app, server } = await environment(); await app.openDetail(21);
    app.state.detail.proof = '伞柄内侧有我的名字和学号';
    app.state.detail.file = new File(['x'], 'proof.png', { type: 'image/png' });
    await app.saveClaim(); expect(calls(server, '/api/uploads?kind=PROOF')).toHaveLength(1);
    expect(calls(server, '/api/items/21/claims')[0].body.proof_attachment_id).toBe(88);
    expect(app.state.page).toBe('claims');
  });
  it('edits account fields and updates the visible user name', async () => {
    const { wrapper, app } = await environment(); await app.navigate('profile');
    await wrapper.get('#profile-form [name=username]').setValue('new_user');
    await wrapper.get('#profile-form [name=current_password]').setValue('password123');
    await wrapper.get('#profile-form [name=display_name]').setValue('新的昵称');
    await wrapper.get('#profile-form').trigger('submit'); await flushPromises();
    expect(wrapper.get('#user-name').text()).toBe('新的昵称'); expect(app.state.profile.current_password).toBe('');
  });
  it('validates password confirmation and returns to login after success', async () => {
    const { app, server } = await environment(); await app.navigate('profile-password');
    Object.assign(app.state.password, { current_password: 'old', new_password: 'password123', confirm_password: 'wrong' });
    await app.savePassword(); expect(calls(server, '/api/account/password')).toHaveLength(0);
    app.state.password.confirm_password = 'password123'; await app.savePassword();
    expect(app.state.user).toBeNull(); expect(app.state.auth.open).toBe(true); expect(app.state.csrf).toBe('test-token');
  });
  it('renders admin review actions and keeps the admin login name readonly', async () => {
    const { wrapper, app, server } = await environment({ user: { ...user(), username: 'admin', role: 'ADMIN' } });
    server.rows = [{ ...item(), status: 'PENDING' }]; await app.navigate('admin-items');
    vi.spyOn(window, 'prompt').mockReturnValue('通过核验');
    await wrapper.findAll('#content button').find(button => button.text() === '审核通过').trigger('click'); await flushPromises();
    expect(calls(server, '/api/admin/items/21/review')[0].body).toEqual({ approve: true, reason: '通过核验' });
    await app.navigate('profile'); expect(wrapper.get('#profile-form [name=username]').attributes()).toHaveProperty('readonly');
  });
  it('rejects admin navigation for normal accounts before calling admin endpoints', async () => {
    const { app, server } = await environment();
    await expect(app.navigate('admin-items')).rejects.toThrow('管理员');
    expect(calls(server, '/api/admin/')).toHaveLength(0);
  });
  it('marks notifications as read', async () => {
    const { app, server } = await environment(); await app.action('read');
    expect(calls(server, '/api/notifications/read', 'POST')).toHaveLength(1);
    expect(app.state.page).toBe('notifications');
  });
  it('clears private drafts on explicit logout', async () => {
    const { app } = await environment(); app.state.publish.draft.contact = 'private'; app.state.detail.proof = 'private';
    await app.logout(); expect(app.state.publish.draft.contact).toBe(''); expect(app.state.detail.proof).toBe(''); expect(app.state.user).toBeNull();
  });
  it('shows upload failures inside the publishing dialog', async () => {
    const { wrapper, app } = await environment(); await app.openPublish();
    app.state.publish.files = [new File(['x'], 'not-image.txt', { type: 'text/plain' })];
    await wrapper.get('#publish-form').trigger('submit'); await flushPromises();
    expect(wrapper.get('#publish-dialog [role=alert]').text()).toContain('JPEG');
    expect(app.state.publish.open).toBe(true);
  });
  it('shows failed claim feedback inside the detail dialog and retains the proof', async () => {
    const { wrapper, app, server } = await environment(); await app.openDetail(21);
    server.respond = call => call.path.endsWith('/claims') && call.method === 'POST' ? { status: 409, data: { error: '已有进行中的申请' } } : null;
    await wrapper.get('#claim-form [name=proof]').setValue('伞柄内侧有我的姓名和班级');
    await wrapper.get('#claim-form').trigger('submit'); await flushPromises();
    expect(wrapper.get('#detail-dialog [role=alert]').text()).toContain('已有进行中的申请');
    expect(app.state.detail.proof).toContain('班级');
  });
  it('edits an existing item while preserving images when no new image is selected', async () => {
    const { wrapper, app, server } = await environment({ items: [{ ...item(), images: [67], contact: '私密联系方式', hidden_features: '伞底刻字' }] });
    await app.openPublish(21); expect(app.state.publish.draft.contact).toBe('私密联系方式');
    await flushPromises();
    expect(wrapper.get('#publish-form button[type=submit]').text()).toBe('提交审核');
    app.state.publish.draft.title = '修改后的标题'; await app.savePublish();
    expect(calls(server, '/api/items/21', 'PUT')[0].body).toMatchObject({ title: '修改后的标题', images: [67], hidden_features: '伞底刻字' });
    expect(app.state.toast.message).toBe('提交成功，请等待管理员审核');
  });
  it('lets administrators confirm edits with matching dialog copy and success feedback', async () => {
    const { wrapper, app, server } = await environment({ user: { ...user(), role: 'ADMIN' } });
    await app.navigate('admin-items');
    await app.openPublish(21); await flushPromises();
    expect(wrapper.get('#publish-form button[type=submit]').text()).toBe('确认更改');
    expect(wrapper.get('#publish-dialog').text()).toContain('管理员确认更改后立即生效，无需再次审核');
    expect(wrapper.get('#publish-dialog').text()).not.toContain('重新审核');
    app.state.publish.draft.title = '管理员修改后的标题';
    await wrapper.get('#publish-form').trigger('submit'); await flushPromises();
    expect(calls(server, '/api/items/21', 'PUT')[0].body.title).toBe('管理员修改后的标题');
    expect(app.state.toast.message).toBe('更改已确认，已生效');
    expect(app.state.page).toBe('admin-items');
    expect(app.state.publish.open).toBe(false);
  });
  it('keeps new administrator publications on the existing review flow', async () => {
    const { wrapper, app } = await environment({ user: { ...user(), role: 'ADMIN' } });
    await app.openPublish(); await flushPromises();
    expect(wrapper.get('#publish-form button[type=submit]').text()).toBe('提交审核');
    await app.savePublish();
    expect(app.state.toast.message).toBe('提交成功，请等待管理员审核');
  });
  it('retains administrator edits and reports rejection without showing success', async () => {
    const { app, server } = await environment({ user: { ...user(), role: 'ADMIN' } });
    await app.openPublish(21);
    server.respond = call => call.path === '/api/items/21' && call.method === 'PUT'
      ? { status: 409, data: { error: '已有申领历史，不能直接修改' } } : null;
    app.state.publish.draft.title = '待处理的修改'; await app.savePublish();
    expect(app.state.publish.open).toBe(true);
    expect(app.state.publish.draft.title).toBe('待处理的修改');
    expect(app.state.toast.error).toBe(true);
    expect(app.state.toast.message).toContain('不能直接修改');
  });
  it.each(['approve', 'reject', 'complete', 'cancel'])('submits the admin claim %s action with its explanation', async operation => {
    const { app, server } = await environment({ user: { ...user(), role: 'ADMIN' } });
    vi.spyOn(window, 'prompt').mockReturnValue('已线下核验'); vi.spyOn(window, 'confirm').mockReturnValue(true);
    await app.action('claim-' + operation, 31);
    expect(calls(server, '/api/admin/claims/31/' + operation)[0].body).toEqual({ reason: '已线下核验' });
  });
  it('withdraws a pending application and refreshes its list', async () => {
    const { wrapper, app, server } = await environment();
    server.rows = [{ id: 31, item_id: 21, title: '黑伞', proof: '我的证明', status: 'PENDING', applicant_name: '测试用户' }];
    await app.navigate('claims'); vi.spyOn(window, 'confirm').mockReturnValue(true);
    await wrapper.findAll('#content button').find(button => button.text() === '撤回申请').trigger('click'); await flushPromises();
    expect(calls(server, '/api/claims/31/withdraw', 'POST')).toHaveLength(1);
  });
});
