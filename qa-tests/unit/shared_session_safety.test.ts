/**
 * 前端共享包会话安全单测（SHR-026 / SHR-027 / SHR-035 判定内核）。
 *
 * 跑法（Node 24 原生 TS 剥离，无需打包器）：
 *   node --test qa-tests/unit/shared_session_safety.test.ts
 * 这里锁的是"什么算会话死亡、什么只是暂时不可用、否决名单什么时候该忘"这三段
 * 纯判定；浏览器侧的真实交互（多标签刷新、后端停机、另一页登录失败）在
 * .logs/qa/b1d_browser.md 里按同样口径实测。
 */
import assert from 'node:assert/strict'
import test from 'node:test'

import {
  classifyRefreshError,
  classifyRefreshResponse,
  isLoginEndpoint,
  isTransientHttpStatus,
} from '../../packages/shared/src/request/session-safety.ts'
import { TokenRejectList, tokenExpireAtMs } from '../../packages/shared/src/sso/token-reject.ts'

/** 造一个只带 exp 声明的 JWT 样子串（判定只看 payload，不校验签名） */
function jwtWithExp(expSeconds: number): string {
  const payload = Buffer.from(JSON.stringify({ sub: '1', exp: expSeconds })).toString('base64url')
  return `eyJhbGciOiJSUzI1NiJ9.${payload}.c2ln`
}

// =====================================================
// SHR-027：暂不可用 vs 会话死亡
// =====================================================
test('无响应与服务器侧故障、限流都判为可恢复', () => {
  for (const s of [undefined, null, 0, 500, 502, 503, 408, 425, 429]) {
    assert.equal(isTransientHttpStatus(s as any), true, `status=${s}`)
  }
})

test('401/403/404/422 是确定性拒绝，不算可恢复', () => {
  for (const s of [401, 403, 404, 422]) assert.equal(isTransientHttpStatus(s), false, `status=${s}`)
})

test('刷新成功：取回 access_token 与轮换后的 refresh_token', () => {
  const body = { code: 200, data: { access_token: 'AT2', refresh_token: 'RT2' } }
  assert.deepEqual(classifyRefreshResponse(200, body), {
    kind: 'ok', token: 'AT2', refreshToken: 'RT2',
  })
})

test('刷新 200 但业务码非 200 / 缺 access_token → 凭据被否决', () => {
  assert.equal(classifyRefreshResponse(200, { code: 401, message: '刷新令牌已失效' }).kind, 'fatal')
  assert.equal(classifyRefreshResponse(200, { code: 200, data: {} }).kind, 'fatal')
  assert.equal(classifyRefreshResponse(200, null).kind, 'fatal')
})

test('刷新 5xx/429 → transient；401 → fatal', () => {
  assert.deepEqual(classifyRefreshResponse(503, null), { kind: 'transient', reason: 'server' })
  assert.deepEqual(classifyRefreshResponse(429, null), { kind: 'transient', reason: 'busy' })
  assert.equal(classifyRefreshResponse(401, { code: 401 }).kind, 'fatal')
})

test('axios 错误：没有 response 就是网络层，不得判定会话死亡', () => {
  assert.deepEqual(classifyRefreshError({ code: 'ECONNREFUSED' }), { kind: 'transient', reason: 'network' })
  assert.deepEqual(classifyRefreshError({ code: 'ECONNABORTED' }), { kind: 'transient', reason: 'network' })
  assert.deepEqual(classifyRefreshError({ response: { status: 500 } }), { kind: 'transient', reason: 'server' })
  assert.equal(classifyRefreshError({ response: { status: 401 } }).kind, 'fatal')
})

// =====================================================
// SHR-036：登录接口 401 与"当前会话失效"分开
// =====================================================
test('只有 /auth/login 算登录接口', () => {
  assert.equal(isLoginEndpoint('/auth/login'), true)
  assert.equal(isLoginEndpoint('http://127.0.0.1:8002/api/v1/uaca/auth/login'), true)
  assert.equal(isLoginEndpoint('/auth/refresh'), false)
  assert.equal(isLoginEndpoint('/auth/logout'), false)
  assert.equal(isLoginEndpoint(undefined), false)
})

// =====================================================
// SHR-035：否决登记表有界且会过期
// =====================================================
test('tokenExpireAtMs 解出 exp（毫秒），非 JWT/无 exp 返回 null', () => {
  assert.equal(tokenExpireAtMs(jwtWithExp(1_700_000_000)), 1_700_000_000_000)
  assert.equal(tokenExpireAtMs('not-a-jwt'), null)
  assert.equal(tokenExpireAtMs('a.eyJub3QiOiJleHAifQ.b'), null)
  assert.equal(tokenExpireAtMs(undefined), null)
})

test('登记的 token 到期后自动失忆（has 顺带删除）', () => {
  const now = 1_000_000
  const list = new TokenRejectList()
  const dead = jwtWithExp(now / 1000 - 1) // 已过期
  list.add(dead, now)
  assert.equal(list.has(dead, now), false)
  assert.equal(list.size, 0)
})

test('未过期的登记项在期内持续命中，兜底 TTL 也能命中', () => {
  const now = 2_000_000_000_000
  const list = new TokenRejectList()
  const live = jwtWithExp(now / 1000 + 600)
  list.add(live, now)
  assert.equal(list.has(live, now), true)
  assert.equal(list.has(live, now + 599_000), true)
  assert.equal(list.has(live, now + 601_000), false)

  const opaque = '不透明串' // 解不出 exp → 走 30 分钟兜底
  list.add(opaque, now)
  assert.equal(list.has(opaque, now + 29 * 60_000), true)
  assert.equal(list.has(opaque, now + 31 * 60_000), false)
})

test('灌入 5000 个 token 也被容量上限压住（原实现是无界 Set）', () => {
  const now = 2_000_000_000_000
  const list = new TokenRejectList(200)
  for (let i = 0; i < 5000; i++) list.add(jwtWithExp(now / 1000 + 3600 + i), now)
  assert.ok(list.size <= 200, `size=${list.size}`)
  assert.equal(list.size, 200)
  // 淘汰的是最早登记的，最近一个仍在否决期内
  assert.equal(list.has(jwtWithExp(now / 1000 + 3600 + 4999), now), true)
  assert.equal(list.has(jwtWithExp(now / 1000 + 3600), now), false)
})

test('prune 只回收到期项，clear 一次清空', () => {
  const now = 5_000_000_000
  const list = new TokenRejectList()
  list.add(jwtWithExp(now / 1000 - 5), now)
  list.add(jwtWithExp(now / 1000 + 5), now)
  // 过期项在 add 时已被顺手清掉
  assert.equal(list.size, 1)
  list.prune(now + 10_000)
  assert.equal(list.size, 0)
  list.add(jwtWithExp(now / 1000 + 5), now)
  list.clear()
  assert.equal(list.size, 0)
})
