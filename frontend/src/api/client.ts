/**
 * 类型化 fetch 封装（沿用「屯屯鼠」的约定）：
 * - 开发时留空 BASE，由 Vite 把 /api 代理到后端 8101
 * - 部署到 HA ingress 时，BASE 的请求前缀从 location 里取（见 utils/base.ts）
 * - 4xx 不重试；5xx / 网络错误最多重试 3 次
 * - 错误统一抛 ApiError，页面只负责展示 message
 * - 以后加认证就在这里统一塞 header，不要散落到各页面
 */
import { INGRESS_PREFIX } from '@/utils/base'

const BASE = (import.meta.env.VITE_API_BASE ?? INGRESS_PREFIX).replace(/\/$/, '')

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown
  retries?: number
}

const RETRYABLE = new Set([502, 503, 504])

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, retries = 3, headers, ...rest } = options

  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await fetch(`${BASE}${path}`, {
        ...rest,
        headers: {
          Accept: 'application/json',
          ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
          ...headers,
        },
        body: body !== undefined ? JSON.stringify(body) : undefined,
      })

      if (res.ok) {
        if (res.status === 204) return undefined as T
        return (await res.json()) as T
      }

      if (!RETRYABLE.has(res.status) || attempt === retries) {
        throw new ApiError(await readError(res), res.status)
      }
    } catch (err) {
      if (err instanceof ApiError) throw err
      if (attempt === retries) {
        throw new ApiError('网络连接失败，请检查后端是否已启动', 0)
      }
    }

    await new Promise((r) => setTimeout(r, 300 * 2 ** attempt))
  }

  throw new ApiError('请求失败', 0)
}

async function readError(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { error?: string; message?: string }
    return data.error || data.message || `请求失败 (${res.status})`
  } catch {
    return `请求失败 (${res.status})`
  }
}

/** 封面上传走 FormData，不能经过上面的 JSON.stringify。 */
async function uploadImage<T>(path: string, file: File): Promise<T> {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(`${BASE}${path}`, { method: 'POST', body: form })
  if (!res.ok) throw new ApiError(await readError(res), res.status)
  return (await res.json()) as T
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body }),
  put: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PUT', body }),
  patch: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PATCH', body }),
  del: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  uploadImage: <T>(path: string, file: File) => uploadImage<T>(path, file),
}
