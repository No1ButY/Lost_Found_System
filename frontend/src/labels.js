export const labels = {
  PENDING: '待审核', REJECTED: '已驳回', OPEN: '进行中', HANDOVER: '交接中',
  CLAIMED: '已领取', RESOLVED: '已找回', CLOSED: '已关闭', APPROVED: '审核通过',
  WITHDRAWN: '已撤回', COMPLETED: '领取完成', CANCELLED: '已取消',
  ACTIVE: '正常', BANNED: '已封禁', DELETED: '已注销',
};
export const dateTime = value => new Date(value).toLocaleString();
export function localDate() {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}
