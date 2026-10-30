#!/usr/bin/env node
/**
 * 医疗安全报表独立重算 + 新查询原型校验（Node + mysql2）。
 *
 * 目的：证明「40 列逐列 LIKE」压成「整行拼串一次匹配」后
 *   1) 每个科室 × 48 项指标的例数与真表（t_drg_diag/t_drg_oper）一致；
 *   2) 与线上旧实现逐项一致（口径零变化）；
 *   3) 新查询耗时满足 <6s 预算。
 *
 * 用法：QA_USER=... QA_PASS=... node qa-tests/e2e/verify_medical_safety.mjs
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import mysql from 'mysql2/promise'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const SERVICE_SRC = path.join(
  ROOT, 'services/bern-drg/backend/src/services/excel_reports_service.py')
const API = 'http://127.0.0.1:8006/api/v1/drg/excel-reports/medical-safety'
const LOGIN = 'http://127.0.0.1:8001/api/v1/cooperation/auth/login'
const BUDGET_MS = 6000

const DB = {
  host: process.env.DB_HOST || '127.0.0.1',
  port: Number(process.env.DB_PORT || 3308),
  user: process.env.DB_USER || 'root',
  password: process.env.DB_PASSWORD ?? '',
  database: 'drg',
  charset: 'utf8mb4',
  decimalNumbers: true,
}

const DATE_GUARD = "`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'"

/** 从服务源码解析指标表（唯一事实源，避免测试脚本复制一份规则） */
function loadIndicators() {
  const src = fs.readFileSync(SERVICE_SRC, 'utf8')
  const block = src.slice(src.indexOf('SAFETY_INDICATORS'))
  const re = /\{"code": "(S\d+)", "name": "[^"]*", "icd": (None|\(([^)]*)\))\}/g
  const list = []
  let m
  while ((m = re.exec(block))) {
    const prefixes = m[2] === 'None' ? null
      : m[3].split(',').map((s) => s.trim().replace(/^"|"$/g, '')).filter(Boolean)
    list.push({ code: m[1], icd: prefixes })
    if (list.length === 48) break
  }
  if (list.length !== 48) throw new Error(`指标表解析失败，得到 ${list.length} 条`)
  const surgPop = new Set([...Array.from({ length: 22 }, (_, i) => `S${String(i + 1).padStart(2, '0')}`), 'S29'])
  return { list, surgPop }
}

async function login() {
  const user = process.env.QA_USER
  const pass = process.env.QA_PASS
  if (!user || !pass) {
    console.error('缺少 QA_USER / QA_PASS')
    process.exit(2)
  }
  const res = await fetch(LOGIN, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: user, password: pass }),
  })
  const body = await res.json()
  if (!res.ok || body.code !== 200) throw new Error(`登录失败: ${JSON.stringify(body)}`)
  return body.data.access_token
}

/** 真表独立重算：t_drg_mr + t_drg_diag(diag_type=2) + t_drg_oper 主手术分级 */
async function independent(conn, indicators, surgPop) {
  const [depts] = await conn.query(
    `SELECT mr.id, mr.\`出院科别\` AS dept_code,
            COALESCE(d.dept_name, CONCAT('未知科室(', mr.\`出院科别\`, ')')) AS dept,
            CASE WHEN COALESCE(om.oper_level, '-') <> '-' THEN 1 ELSE 0 END AS is_surg
     FROM t_drg_mr mr
     LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.\`出院科别\` AND d.is_deleted = 0
     LEFT JOIN (
       SELECT mr_id, MAX(oper_level) AS oper_level FROM t_drg_oper
       WHERE oper_type = 1 AND seq = 1 AND COALESCE(is_deleted, 0) = 0 GROUP BY mr_id
     ) om ON om.mr_id = mr.id
     WHERE COALESCE(mr.is_deleted, 0) = 0 AND mr.${DATE_GUARD}`,
  )
  const [dxs] = await conn.query(
    `SELECT mr_id, dx_code FROM t_drg_diag
     WHERE diag_type = 2 AND seq <= 40 AND COALESCE(is_deleted, 0) = 0 AND dx_code <> ''`,
  )
  const dxByMr = new Map()
  for (const r of dxs) {
    if (!dxByMr.has(r.mr_id)) dxByMr.set(r.mr_id, [])
    dxByMr.get(r.mr_id).push(r.dx_code)
  }
  const byDept = new Map()
  for (const r of depts) {
    let g = byDept.get(r.dept)
    if (!g) {
      g = { total: 0, surgeries: 0, counts: {} }
      for (const ind of indicators) g.counts[ind.code] = 0
      byDept.set(r.dept, g)
    }
    g.total++
    if (r.is_surg) g.surgeries++
    const codes = dxByMr.get(r.id) || []
    for (const ind of indicators) {
      if (!ind.icd) continue
      if (surgPop.has(ind.code) && !r.is_surg) continue
      if (codes.some((c) => ind.icd.some((p) => c.startsWith(p)))) g.counts[ind.code]++
    }
  }
  return byDept
}

/** 新查询原型：诊断明细走 t_drg_diag.dx_code 前缀索引，一个指标一个 UNION ALL 分支 */
function buildNewSql(indicators, surgPop) {
  const totals = `
    SELECT COALESCE(d.dept_name, CONCAT('未知科室(', mr.\`出院科别\`, ')')) AS dept,
           COUNT(*) AS total,
           COALESCE(SUM(CASE WHEN COALESCE(mr.\`主要手术操作级别\`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries
    FROM v_drg_mr_wide mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.\`出院科别\` AND d.is_deleted = 0
    WHERE mr.${DATE_GUARD}
    GROUP BY 1`
  const branches = []
  for (const ind of indicators) {
    if (!ind.icd) continue
    const surgJoin = surgPop.has(ind.code) ? 'LEFT JOIN surg om ON om.mr_id = mr.id' : ''
    const surgWhere = surgPop.has(ind.code)
      ? " AND COALESCE(om.oper_level, '-') <> '-'"
      : ''
    const likes = '(' + ind.icd.map((p) => `dg.dx_code LIKE '${p}%'`).join(' OR ') + ')'
    branches.push(`
        SELECT '${ind.code}' AS ind_code, mr.\`出院科别\` AS dept_code,
               COUNT(DISTINCT mr.id) AS cnt
        FROM t_drg_diag dg
        JOIN t_drg_mr mr ON mr.id = dg.mr_id
        ${surgJoin}
        WHERE ${likes}
          AND dg.diag_type = 2 AND dg.seq BETWEEN 1 AND 40
          AND COALESCE(dg.is_deleted, 0) = 0
          AND mr.${DATE_GUARD}${surgWhere}
        GROUP BY 2`)
  }
  const counts = `
    WITH surg AS (
      SELECT mr_id, MAX(oper_level) AS oper_level FROM t_drg_oper
      WHERE oper_type = 1 AND seq = 1 AND COALESCE(is_deleted, 0) = 0 GROUP BY mr_id
    )
    SELECT COALESCE(d.dept_name, CONCAT('未知科室(', x.dept_code, ')')) AS dept,
           x.ind_code, x.cnt
    FROM (${branches.join(' UNION ALL ')}) x
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = x.dept_code AND d.is_deleted = 0`
  return { totals, counts }
}

function toMap(items, indicators) {
  const m = new Map()
  for (const it of items) {
    const g = { total: it.total, surgeries: it.surgeries, counts: {} }
    for (const ind of indicators) g.counts[ind.code] = it[`${ind.code}_count`]
    m.set(it.dept, g)
  }
  return m
}

async function main() {
  const { list: indicators, surgPop } = loadIndicators()
  const token = await login()
  const res = await fetch(API, { headers: { Authorization: `Bearer ${token}` } })
  const body = await res.json()
  if (!res.ok || body.code !== 200) throw new Error(`接口失败: ${JSON.stringify(body)}`)
  const apiMap = toMap(body.data.items, indicators)

  const conn = await mysql.createConnection(DB)
  const { totals, counts } = buildNewSql(indicators, surgPop)
  const t0 = Date.now()
  const [totalRows] = await conn.query(totals)
  const [countRows] = await conn.query(counts)
  const elapsed = Date.now() - t0
  const newMap = new Map()
  for (const r of totalRows) {
    const g = { total: r.total, surgeries: r.surgeries, counts: {} }
    for (const ind of indicators) g.counts[ind.code] = 0
    newMap.set(r.dept, g)
  }
  for (const r of countRows) {
    const g = newMap.get(r.dept)
    if (!g) continue
    g.counts[r.ind_code] = r.cnt
  }
  const indepMap = await independent(conn, indicators, surgPop)
  await conn.end()

  const diffs = []
  const compare = (aLabel, a, bLabel, b) => {
    if (!b) {
      diffs.push(`科室「${aLabel}」在 ${bLabel} 中不存在`)
      return
    }
    if (Number(a.total) !== Number(b.total)) diffs.push(`${aLabel}.total: ${aLabel}=${a.total} ${bLabel}=${b.total}`)
    if (Number(a.surgeries) !== Number(b.surgeries)) diffs.push(`${aLabel}.surgeries: ${aLabel}=${a.surgeries} ${bLabel}=${b.surgeries}`)
    for (const ind of indicators) {
      if (Number(a.counts[ind.code]) !== Number(b.counts[ind.code])) {
        diffs.push(`${aLabel}.${ind.code}: ${aLabel}=${a.counts[ind.code]} ${bLabel}=${b.counts[ind.code]}`)
      }
    }
  }

  for (const [dept, g] of newMap) {    compare(dept, g, '旧接口', apiMap.get(dept))
    compare(dept, g, '真表', indepMap.get(dept))
  }
  for (const dept of apiMap.keys()) {
    if (!newMap.has(dept)) diffs.push(`科室「${dept}」新查询缺失（旧接口有）`)
  }

  const sum = (m, key) => [...m.values()].reduce((s, g) => s + Number(g[key]), 0)
  console.log(`新查询耗时: ${elapsed}ms（预算 ${BUDGET_MS}ms）`)
  console.log(`科室 ${newMap.size} 个；病案合计 新=${sum(newMap, 'total')} 旧=${sum(apiMap, 'total')} 真表=${sum(indepMap, 'total')}`)
  console.log(`手术病例 新=${sum(newMap, 'surgeries')} 旧=${sum(apiMap, 'surgeries')} 真表=${sum(indepMap, 'surgeries')}`)
  if (elapsed >= BUDGET_MS) diffs.push(`新查询耗时 ${elapsed}ms 超过 ${BUDGET_MS}ms`)

  if (diffs.length) {
    console.error(`\nFAIL（${diffs.length} 处不一致）`)
    for (const d of diffs.slice(0, 30)) console.error('  -', d)
    process.exit(1)
  }
  console.log('\nPASS：48 项指标逐科室与旧接口/真表一致')
}

main().catch((e) => {
  console.error(e)
  process.exit(1)
})
