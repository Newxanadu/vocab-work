// 考研词表 · 跨设备同步后端（HTTP 云函数）
//
// 对外接口（站点前端 fetch 这里）：
//   GET  /sync?key=XXXX-XXXX        -> { "state": { wrong, stats, pref } }
//   PUT  /sync   body {key, state}  -> { "ok": true }
//   OPTIONS /sync                   -> CORS 预检
//
// 数据存在 CloudBase PostgreSQL 的 public.sync 表：
//   sync_key TEXT PRIMARY KEY, state JSONB, updated_at TIMESTAMPTZ
//
// 通过 @cloudbase/node-sdk 的 app.rdb() 直连 PG（PostgREST 风格 API）。
// 凭证由环境变量注入：TCB_ENV（环境 ID）、CLOUDBASE_APIKEY（服务端 API Key）。

const http = require('http')
const { URL } = require('url')

const tcb = require('@cloudbase/node-sdk')

// 环境 ID 与 API Key 从环境变量读取（部署时注入，不写死在代码里）。
const ENV = process.env.TCB_ENV || ''
const API_KEY = process.env.CLOUDBASE_APIKEY || ''

const app = tcb.init({
  env: ENV || undefined,
  accessKey: API_KEY || undefined
})

// rdb 客户端：延迟初始化，避免冷启动时因缺凭证直接崩。
// 注意：node-sdk 的 app.rdb() 默认把 database 设为 envId，会被后端当成 schema 名报
// "Invalid schema: <envId>"。表建在 public schema，这里显式指定 database: 'public'。
let _db = null
function db() {
  if (!_db) {
    _db = app.rdb({ database: 'public' })
  }
  return _db
}

const CORS_HEADERS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, PUT, POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type'
}

function sendJson(res, statusCode, data) {
  res.writeHead(statusCode, {
    'Content-Type': 'application/json; charset=utf-8',
    ...CORS_HEADERS
  })
  res.end(JSON.stringify(data))
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let raw = ''
    req.on('data', (chunk) => { raw += chunk })
    req.on('end', () => {
      if (!raw) return resolve({})
      try {
        resolve(JSON.parse(raw))
      } catch (e) {
        reject(new Error('invalid json body'))
      }
    })
    req.on('error', reject)
  })
}

function normKey(key) {
  // 配对码：大写、去空格、去掉中间多余的横线以外字符。
  return String(key || '').trim().toUpperCase()
}

const server = http.createServer(async (req, res) => {
  // CORS 预检
  if (req.method === 'OPTIONS') {
    res.writeHead(204, CORS_HEADERS)
    return res.end()
  }

  const url = new URL(req.url || '/', 'http://127.0.0.1')
  const path = (url.pathname || '/').replace(/\/+$/, '') || '/'

  // 只提供 /sync 一个端点
  if (path !== '/sync') {
    return sendJson(res, 404, { error: 'not found' })
  }

  try {
    if (req.method === 'GET') {
      const key = normKey(url.searchParams.get('key'))
      if (!key) return sendJson(res, 400, { error: 'key required' })

      const { data, error } = await db().from('sync')
        .select('state')
        .eq('sync_key', key)

      if (error) return sendJson(res, 500, { error: error.message || 'db error' })

      const row = (Array.isArray(data) && data.length) ? data[0] : null
      return sendJson(res, 200, { state: row && row.state ? row.state : {} })
    }

    if (req.method === 'PUT') {
      const body = await readBody(req)
      const key = normKey(body.key)
      if (!key) return sendJson(res, 400, { error: 'key required' })

      const state = body.state && typeof body.state === 'object' ? body.state : {}
      const { error } = await db().from('sync').upsert(
        { sync_key: key, state, updated_at: new Date().toISOString() },
        { onConflict: 'sync_key' }
      )
      if (error) return sendJson(res, 500, { error: error.message || 'db error' })

      return sendJson(res, 200, { ok: true })
    }

    return sendJson(res, 405, { error: 'method not allowed' })
  } catch (e) {
    return sendJson(res, 500, { error: (e && e.message) || 'server error' })
  }
})

server.listen(9000, () => {
  console.log('sync HTTP function listening on 9000')
})
