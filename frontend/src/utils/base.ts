/**
 * 运行环境前缀探测：同一份构建产物要跑在两种入口下。
 *
 * | 入口 | 页面 URL | 请求前缀 |
 * |---|---|---|
 * | 直连 8101 / 反代域名 | `/`、`/recipe/1` | 空 |
 * | HA ingress 侧栏面板 | `/api/hassio_ingress/<token>/...` | `/api/hassio_ingress/<token>` |
 *
 * ingress 下如果把请求写成绝对路径 `/api/recipes`，浏览器会打到 HA Core 上，
 * 拿到 404 或一段 HTML，页面看起来就是「能打开但全是空的」。
 * token 每次重启加载项都会重新生成，所以只能运行时从 location 里取，不能写死。
 */
export const INGRESS_PREFIX = (() => {
  const matched = location.pathname.match(/^\/api\/hassio_ingress\/[^/]+/)
  return matched ? matched[0] : ''
})()

/**
 * 把后端返回的绝对路径（`/media/x.jpg`）转成当前入口下可用的地址。
 * - 已经是 http(s):// / data: / blob: 的原样返回（封面预览用的是 blob:）
 * - 空串原样返回，交给 `v-if` 判断
 */
export function assetUrl(path: string | null | undefined): string {
  if (!path) return ''
  if (/^(https?:|data:|blob:)/i.test(path)) return path
  const normalized = path.startsWith('/') ? path : `/${path}`
  return `${INGRESS_PREFIX}${normalized}`
}
