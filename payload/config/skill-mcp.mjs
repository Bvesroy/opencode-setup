#!/usr/bin/env node
// Zero-dependency stdio MCP server that exposes local Agent Skills as 2 tools.
// skill_list  -> catalog (name, description, path, root)
// skill_load  -> full SKILL.md text
import { readdirSync, readFileSync, existsSync } from "node:fs"
import { homedir } from "node:os"
import { join } from "node:path"

// Single access point: ~/skills aggregates every skill on this machine as
// symlinks (see ~/.local/share/agent-skills/refresh-skills-farm.py).
const ROOTS = [
  { key: "skills", dir: join(homedir(), "skills") },
]

function parseFrontmatter(raw) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---/.exec(raw)
  if (!m) return { data: {}, body: raw }
  const data = {}
  const lines = m[1].split(/\r?\n/)
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    if (!line.trim() || line.trimStart().startsWith("#")) continue
    const km = /^([A-Za-z0-9_-]+):(.*)$/.exec(line)
    if (!km) continue
    const key = km[1]
    let val = km[2].trim()
    if (val === ">" || val === "|" || val === ">-") {
      const block = []
      while (i + 1 < lines.length && (lines[i + 1].startsWith("  ") || lines[i + 1].startsWith("\t"))) {
        block.push(lines[++i].trim())
      }
      val = block.join(" ").replace(/\s+/g, " ").trim()
    } else if (/^"(.*)"$/.test(val) || /^'(.*)'$/.test(val)) {
      val = val.slice(1, -1)
    } else if (val === "") {
      const block = []
      while (i + 1 < lines.length && (lines[i + 1].startsWith("  ") || lines[i + 1].startsWith("\t"))) {
        block.push(lines[++i].trim())
      }
      val = block.join(" ")
    }
    data[key] = val
  }
  return { data, body: raw.slice(m[0].length) }
}

function scan() {
  const out = []
  const byName = new Map()
  for (const root of ROOTS) {
    if (!existsSync(root.dir)) continue
    let entries
    try {
      entries = readdirSync(root.dir, { withFileTypes: true })
    } catch {
      continue
    }
    for (const e of entries) {
      if (!e.isDirectory() && !e.isSymbolicLink()) continue
      const file = join(root.dir, e.name, "SKILL.md")
      if (!existsSync(file)) continue
      let rec
      try {
        rec = { dir: join(root.dir, e.name), file }
        const parsed = parseFrontmatter(readFileSync(file, "utf8"))
        rec.name = parsed.data.name || e.name
        rec.description = parsed.data.description || ""
        rec.root = root.key
        rec.rootDir = root.dir
      } catch (err) {
        continue
      }
      out.push(rec)
      if (!byName.has(rec.name)) byName.set(rec.name, [])
      byName.get(rec.name).push(rec.root)
    }
  }
  out.sort((a, b) => a.name.localeCompare(b.name))
  return { all: out, dupes: byName }
}

function listSkills(filter) {
  const { all, dupes } = scan()
  const q = filter ? filter.toLowerCase() : null
  const rows = all
    .filter((s) => !q || s.name.toLowerCase().includes(q) || s.description.toLowerCase().includes(q))
    .map((s) => ({
      name: s.name,
      root: s.root,
      duplicate: dupes.get(s.name).length > 1,
      description: s.description,
      path: s.file,
    }))
  return { total: all.length, matched: rows.length, skills: rows }
}

function loadSkill(name) {
  const { all } = scan()
  const hits = all.filter((s) => s.name === name)
  if (hits.length === 0) {
    const { all: pool } = scan()
    const near = pool.filter((s) => s.name.includes(name) || name.includes(s.name)).slice(0, 8).map((s) => s.name)
    return { error: `Unknown skill "${name}".`, suggestions: near }
  }
  const rec = hits[0]
  const raw = readFileSync(rec.file, "utf8")
  return {
    name: rec.name,
    root: rec.root,
    path: rec.file,
    duplicate: hits.length > 1,
    content: raw,
  }
}

const TOOLS = [
  {
    name: "skill_list",
    description:
      "List every locally installed Agent Skill with its description and SKILL.md path. Optionally filter by substring.",
    inputSchema: {
      type: "object",
      properties: {
        filter: { type: "string", description: "Case-insensitive substring match on name or description." },
      },
      additionalProperties: false,
    },
  },
  {
    name: "skill_load",
    description: "Return the full raw SKILL.md contents for one skill by exact name.",
    inputSchema: {
      type: "object",
      properties: {
        name: { type: "string", description: "Exact skill name, e.g. ponytail." },
      },
      required: ["name"],
      additionalProperties: false,
    },
  },
]

function send(msg) {
  process.stdout.write(JSON.stringify(msg) + "\n")
}

function reply(id, result) {
  send({ jsonrpc: "2.0", id, result })
}

function replyError(id, code, message) {
  send({ jsonrpc: "2.0", id, error: { code, message } })
}

function handle(msg) {
  const { id, method, params } = msg
  const isNotification = id === undefined || id === null

  switch (method) {
    case "initialize":
      return reply(id, {
        protocolVersion: params?.protocolVersion ?? "2024-11-05",
        capabilities: { tools: { listChanged: false } },
        serverInfo: { name: "skill-mcp", version: "1.0.0" },
      })

    case "notifications/initialized":
    case "notifications/cancelled":
      return

    case "ping":
      return reply(id, {})

    case "tools/list":
      return reply(id, { tools: TOOLS })

    case "tools/call": {
      const name = params?.name
      const args = params?.arguments ?? {}
      try {
        if (name === "skill_list") {
          const res = listSkills(args.filter)
          const header =
            `${res.total} skills installed, ${res.matched} matched.\n` +
            `(roots: ${ROOTS.map((r) => r.key).join(", ")})\n\n`
          const body = res.skills
            .map((s) => `- ${s.name}  [${s.root}${s.duplicate ? ", DUPLICATE" : ""}]  ${s.description}`)
            .join("\n")
          return reply(id, {
            content: [{ type: "text", text: res.matched ? header + body : header + "(no matches)" }],
          })
        }
        if (name === "skill_load") {
          if (!args.name) return replyError(id, -32602, "skill_load requires 'name'")
          const res = loadSkill(args.name)
          if (res.error) {
            return reply(id, {
              isError: true,
              content: [{ type: "text", text: res.error + (res.suggestions.length ? `\nDid you mean: ${res.suggestions.join(", ")}` : "") }],
            })
          }
          return reply(id, {
            content: [{ type: "text", text: `--- ${res.name} (${res.root}) ---\n${res.content}` }],
          })
        }
        return replyError(id, -32601, `Unknown tool: ${name}`)
      } catch (err) {
        return reply(id, {
          isError: true,
          content: [{ type: "text", text: `Error: ${err?.message ?? String(err)}` }],
        })
      }
    }

    default:
      if (!isNotification) return replyError(id, -32601, `Method not found: ${method}`)
  }
}

let buf = ""
process.stdin.on("data", (chunk) => {
  buf += chunk
  let idx
  while ((idx = buf.indexOf("\n")) !== -1) {
    const line = buf.slice(0, idx).trim()
    buf = buf.slice(idx + 1)
    if (!line) continue
    try {
      handle(JSON.parse(line))
    } catch (err) {
      process.stderr.write(`parse error: ${err?.message ?? err}\n`)
    }
  }
})
process.stdin.on("end", () => process.exit(0))