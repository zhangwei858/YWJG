#!/usr/bin/env node
/**
 * 单病种质量报表独立重算（不走 v_drg_mr_wide，直接查 drg.t_drg_mr + 规则表）。
 *
 * 用途：证明 UNION ALL 改写只改执行方式、不改数值；同时校验接口 <5s。
 * 用法：QA_USER=... QA_PASS=... node qa-tests/e2e/verify_single_disease.mjs
 */
import mysql from 'mysql2/promise'

const DB = {
  host: process.env.DB_HOST || '127.0.0.1',
  port: Number(process.env.DB_PORT || 3308),
  user: process.env.DB_USER || 'root',
  password: process.env.DB_PASSWORD ?? '',
  database: 'drg',
  charset: 'utf8mb4',
  decimalNumbers: true,
}
const API = 'http://127.0.0.1:8006/api/v1/drg/excel-reports/single-disease'
const LOGIN = 'http://127.0.0.1:8001/api/v1/cooperation/auth/login'
const BUDGET_MS = 5000

const DATE_GUARD = "`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'"

function numExpr(expr) {
  return `CASE WHEN ${expr} REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN CAST(${expr} AS DECIMAL(20,6)) ELSE NULL END`
}

function num(col) {
  return numExpr(`\`${col}\``)
}

/** 费用取自 t_drg_fee 按 fee_code 透视（与原视图同一业务口径，不经过 v_drg_mr_wide） */
function fee(code) {
  return `f.f_${code}`
}

function sumParts(...codes) {
  return '(' + codes.map((c) => `COALESCE(${numExpr(fee(c))}, 0)`).join(' + ') + ')'
}

function avg(expr) {
  return `ROUND(SUM(COALESCE(${expr}, 0)) / NULLIF(COUNT(*), 0), 2)`
}

function quote(v) {
  return `'${String(v).replace(/\\/g, '\\\\').replace(/'/g, "''")}'`
}

/** 诊断列在 t_drg_mr，主手术编码来自 t_drg_oper(oper_type=1,seq=1)，故传入已渲染的列表达式 */
const DX_COL = '`出院主要诊断编码`'
const OPER_COL = 'om.oper_code'

function prefixAny(colExpr, raw) {
  const parts = String(raw).split(',').filter(Boolean)
  return '(' + parts.map((p) => `${colExpr} LIKE ${quote(p + '%')}`).join(' OR ') + ')'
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

function ruleWhere(rule) {
  const conds = ['`is_deleted` = 0', DATE_GUARD]
  // 既有口径：icd_dx 非空时只看诊断；仅 icd_dx 为空才看手术编码
  if (rule.icd_dx !== null) conds.push(prefixAny(DX_COL, rule.icd_dx))
  else if (rule.icd_oper !== null) conds.push(prefixAny(OPER_COL, rule.icd_oper))
  if (rule.exclude_dx !== null) conds.push('NOT ' + prefixAny(DX_COL, rule.exclude_dx))
  if (rule.age_from !== null) {
    conds.push(`(\`年龄（岁）\` REGEXP '^[0-9]+$' AND CAST(\`年龄（岁）\` AS SIGNED) >= ${Number(rule.age_from)})`)
  }
  if (rule.age_to !== null) {
    conds.push(`(\`年龄（岁）\` REGEXP '^[0-9]+$' AND CAST(\`年龄（岁）\` AS SIGNED) <= ${Number(rule.age_to)})`)
  }
  return conds.join(' AND ')
}

async function main() {
  const token = await login()

  const t0 = Date.now()
  const res = await fetch(API, { headers: { Authorization: `Bearer ${token}` } })
  const elapsed = Date.now() - t0
  const body = await res.json()
  if (!res.ok || body.code !== 200) throw new Error(`接口失败: ${JSON.stringify(body)}`)
  const items = body.data.items
  const apiMap = new Map(items.map((it) => [it.disease_code, it]))

  const conn = await mysql.createConnection(DB)
  const [rules] = await conn.query(
    `SELECT disease_code, icd_dx, icd_oper, exclude_dx, age_from, age_to
     FROM t_drg_clinical_path_single_disease
     WHERE is_deleted = 0 AND (icd_dx IS NOT NULL OR icd_oper IS NOT NULL)
     ORDER BY disease_code`,
  )

  const diffs = []
  let checked = 0
  let expectedTotal = 0
  for (const rule of rules) {
    const [rows] = await conn.query(`
      SELECT COUNT(*) AS total,
             COALESCE(SUM(CASE WHEN \`离院方式\` = '5' THEN 1 ELSE 0 END), 0) AS deaths,
             COALESCE(SUM(CASE WHEN ${numExpr(fee('13a'))} > 0 THEN 1 ELSE 0 END), 0) AS antibiotic_used,
             ${avg(num('实际住院（天）'))} AS avg_los,
             ${avg(num('住院总费用'))} AS avg_cost,
             ${avg(sumParts('13', '14', '15'))} AS avg_drug,
             ${avg(sumParts('22', '23'))} AS avg_material,
             ROUND(SUM(${sumParts('13', '14', '15')})
                   / NULLIF(SUM(${num('住院总费用')}), 0) * 100, 2) AS drug_ratio,
             ROUND(SUM(${sumParts('22', '23')})
                   / NULLIF(SUM(${num('住院总费用')}), 0) * 100, 2) AS material_ratio
      FROM t_drg_mr
      LEFT JOIN (
        SELECT mr_id,
               MAX(CASE WHEN fee_code='13'  THEN amount END) AS f_13,
               MAX(CASE WHEN fee_code='13a' THEN amount END) AS f_13a,
               MAX(CASE WHEN fee_code='14'  THEN amount END) AS f_14,
               MAX(CASE WHEN fee_code='15'  THEN amount END) AS f_15,
               MAX(CASE WHEN fee_code='22'  THEN amount END) AS f_22,
               MAX(CASE WHEN fee_code='23'  THEN amount END) AS f_23
        FROM t_drg_fee WHERE COALESCE(is_deleted, 0) = 0 GROUP BY mr_id
      ) f ON f.mr_id = t_drg_mr.id
      LEFT JOIN (
        SELECT mr_id, MAX(oper_code) AS oper_code
        FROM t_drg_oper
        WHERE oper_type = 1 AND COALESCE(is_deleted, 0) = 0 AND seq = 1
        GROUP BY mr_id
      ) om ON om.mr_id = t_drg_mr.id
      WHERE ${ruleWhere(rule)}
    `)
    const mine = rows[0]
    expectedTotal += Number(mine.total)
    if (Number(mine.total) === 0) continue
    const api = apiMap.get(rule.disease_code)
    if (!api) {
      diffs.push(`${rule.disease_code}: 独立重算 ${mine.total} 例，接口无该病种`)
      continue
    }
    checked++
    const exact = [
      ['total', Number(mine.total), api.total],
      ['deaths', Number(mine.deaths), api.deaths],
      ['antibiotic_used', Number(mine.antibiotic_used), api.antibiotic_used],
    ]
    for (const [k, a, b] of exact) {
      if (a !== b) diffs.push(`${rule.disease_code}.${k}: 真表=${a} 接口=${b}`)
    }
    for (const k of ['avg_los', 'avg_cost', 'avg_drug', 'avg_material', 'drug_ratio', 'material_ratio']) {
      const a = mine[k] === null ? null : Number(mine[k])
      const b = api[k] === null ? null : Number(api[k])
      if (a === null || b === null) {
        if (a !== b) diffs.push(`${rule.disease_code}.${k}: 真表=${a} 接口=${b}`)
      } else if (Math.abs(a - b) > 0.011) {
        diffs.push(`${rule.disease_code}.${k}: 真表=${a} 接口=${b}`)
      }
    }
  }
  await conn.end()

  if (Number(body.data.total_cases) !== expectedTotal) {
    diffs.push(`total_cases: 真表=${expectedTotal} 接口=${body.data.total_cases}`)
  }

  console.log(`接口耗时: ${elapsed}ms（预算 ${BUDGET_MS}ms）`)
  console.log(`规则 ${rules.length} 条，非空病种 ${checked} 个，真表合计 ${expectedTotal} 例`)
  if (elapsed >= BUDGET_MS) diffs.push(`接口耗时 ${elapsed}ms 超过 ${BUDGET_MS}ms`)

  if (diffs.length) {
    console.error(`\nFAIL（${diffs.length} 处不一致）`)
    for (const d of diffs) console.error('  -', d)
    process.exit(1)
  }
  console.log('\nPASS：数值逐项与真表一致')
}

main().catch((e) => {
  console.error(e)
  process.exit(1)
})
