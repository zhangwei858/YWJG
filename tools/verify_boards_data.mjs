// 板块数据核查：遍历各后端 OpenAPI 的 GET 端点，统计真实返回行数，输出 JSON。
// 用法: node tools/verify_boards_data.mjs [out.json]
import fs from "node:fs";
import path from "node:path";

const BASE = {
  cooperation: "http://127.0.0.1:8001",
  uaca: "http://127.0.0.1:8002",
  quota: "http://127.0.0.1:8003",
  admin: "http://127.0.0.1:8004",
  drg: "http://127.0.0.1:8006",
  datafront: "http://127.0.0.1:8007",
};
const LOGIN = {
  cooperation: "/api/v1/cooperation/auth/login",
  quota: "/api/v1/quota/auth/login",
  admin: "/api/v1/admin/auth/login",
  drg: "/api/v1/drg/auth/login",
  uaca: "/api/v1/uaca/auth/login",
};
const CREDS = { username: "user_admin", password: "Admin@2026!" };
// 个人面板按角色授权：admin 账号没有 physician_id，用它测只会拿到空列表。
// 医生看「我的申请/会诊/上报」，科主任（director）看「我的排班/督查任务」。
const ROLE_VIEWS = {
  admin: [
    { role: "physician", creds: { username: "d533103001795", password: "Admin@2026!" },
      paths: ["/api/v1/admin/credentials/my-applications", "/api/v1/admin/consultations/my-apply",
              "/api/v1/admin/incidents/my-reports"] },
    { role: "director", creds: { username: "d533199004461", password: "Admin@2026!" },
      paths: ["/api/v1/admin/schedules/my-schedule", "/api/v1/admin/supervisions/my-tasks"] },
  ],
};

async function jget(url, token, timeout = 180000) {
  const ac = new AbortController();
  const t = setTimeout(() => ac.abort(), timeout);
  try {
    const r = await fetch(url, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      signal: ac.signal,
    });
    const text = await r.text();
    let body;
    try { body = JSON.parse(text); } catch { body = text.slice(0, 300); }
    return { status: r.status, body };
  } catch (e) {
    return { status: 0, body: String(e.message || e) };
  } finally {
    clearTimeout(t);
  }
}

function describe(body) {
  if (body == null) return { kind: "null" };
  if (Array.isArray(body)) return { kind: "array", count: body.length };
  if (typeof body !== "object") return { kind: typeof body, value: body };
  if (Array.isArray(body.items)) {
    return { kind: "paged", count: body.total ?? body.items.length, page: body.page ?? null };
  }
  const d = body.data;
  if (Array.isArray(d)) return { kind: "data-array", count: d.length };
  if (d && typeof d === "object") {
    if (Array.isArray(d.items)) return { kind: "data-paged", count: d.total ?? d.items.length };
    if (Array.isArray(d.list)) return { kind: "data-list", count: d.total ?? d.list.length };
    if (Array.isArray(d.rows)) return { kind: "data-rows", count: d.total ?? d.rows.length };
    const keys = Object.keys(d);
    const numeric = keys.filter((k) => typeof d[k] === "number");
    return { kind: "data-object", keys: keys.slice(0, 14), numeric: Object.fromEntries(numeric.map((k) => [k, d[k]])) };
  }
  return { kind: "scalar", value: d };
}

async function main() {
  const outPath = process.argv[2] || "reports/verify-boards-data.json";
  const tokens = {};
  for (const [svc, p] of Object.entries(LOGIN)) {
    const r = await jget(BASE[svc] + p, null).catch(() => null);
    const res = await fetch(BASE[svc] + p, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(CREDS),
    });
    const body = await res.json();
    tokens[svc] = body?.data?.access_token || null;
  }
  tokens.datafront = tokens.uaca;

  const roleTokens = {};
  for (const [svc, views] of Object.entries(ROLE_VIEWS)) {
    for (const v of views) {
      const res = await fetch(BASE[svc] + LOGIN[svc], {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(v.creds),
      });
      const body = await res.json();
      roleTokens[`${svc}:${v.role}`] = body?.data?.access_token || null;
    }
  }

  const report = {};
  for (const [svc, base] of Object.entries(BASE)) {
    const token = tokens[svc];
    const rolePaths = new Map();
    for (const v of ROLE_VIEWS[svc] || []) {
      for (const p of v.paths) rolePaths.set(p, v.role);
    }
    const open = await jget(`${base}/openapi.json`, token, 30000);
    if (open.status !== 200 || !open.body?.paths) {
      report[svc] = { error: `openapi ${open.status}` };
      continue;
    }
    const entries = [];
    for (const [p, ops] of Object.entries(open.body.paths)) {
      if (!ops.get) continue;
      if (p.includes("{")) continue;
      if (p === "/health") continue;
      const role = rolePaths.get(p);
      const useToken = role ? roleTokens[`${svc}:${role}`] : token;
      const params = (ops.get.parameters || []).filter((x) => x.in === "query");
      const qs = new URLSearchParams();
      let missingRequired = null;
      for (const q of params) {
        if (q.required) { missingRequired = missingRequired || []; missingRequired.push(q.name); }
        else if (q.name === "page" || q.name === "page_size" || q.name === "pageSize") qs.set(q.name, "1");
      }
      if (params.some((q) => q.name === "page_size")) qs.set("page_size", "1");
      if (missingRequired) {
        entries.push({ path: p, status: -1, note: `缺少必填参数 ${missingRequired.join(",")}` });
        continue;
      }
      const url = `${base}${p}${qs.toString() ? "?" + qs : ""}`;
      const t0 = Date.now();
      const res = await jget(url, useToken);
      const ms = Date.now() - t0;
      const desc = res.status === 200 ? describe(res.body) : { kind: "http", detail: typeof res.body === "string" ? res.body : JSON.stringify(res.body).slice(0, 200) };
      entries.push({ path: p, status: res.status, ms, viewer: role || "user_admin", ...desc });
    }
    report[svc] = entries;
  }

  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, JSON.stringify(report, null, 2), "utf8");

  for (const [svc, entries] of Object.entries(report)) {
    if (!Array.isArray(entries)) { console.log(`${svc}: ${entries.error}`); continue; }
    const empty = entries.filter((e) => e.status === 200 && e.count === 0);
    const bad = entries.filter((e) => e.status !== 200);
    const ok = entries.filter((e) => e.status === 200 && (e.count === undefined || e.count > 0));
    console.log(`${svc}: 端点=${entries.length} 有数据=${ok.length} 空=${empty.length} 异常=${bad.length}`);
    for (const e of empty) console.log(`   EMPTY ${e.path}`);
    for (const e of bad) console.log(`   ${e.status === -1 ? "SKIP " : "ERR  "} ${e.path} ${e.note || e.detail || ""}`);
    const slow = entries.filter((e) => e.status === 200 && e.ms > 3000).sort((a, b) => b.ms - a.ms);
    for (const e of slow) console.log(`   SLOW ${(e.ms / 1000).toFixed(1)}s ${e.path}`);
  }
  console.log(`\nwritten: ${outPath}`);
}

main().catch((e) => { console.error(e); process.exit(1); });
