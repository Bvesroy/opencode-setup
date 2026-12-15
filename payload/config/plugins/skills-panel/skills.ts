// Reads the same skill roots the skill-mcp server scans, so the sidebar panel
// and the MCP tools always agree on what is installed.
import { existsSync, readFileSync, readdirSync } from "node:fs"
import { homedir } from "node:os"
import { join } from "node:path"

export type SkillRecord = {
  name: string
  description: string
  root: string
  path: string
  duplicate: boolean
}

const ROOTS = [
  { key: "opencode", dir: join(homedir(), ".config/opencode/skills") },
  { key: "claude", dir: join(homedir(), ".claude/skills") },
  { key: "agents", dir: join(homedir(), ".agents/skills") },
]

/** Minimal YAML frontmatter reader: top-level `key: value` pairs only. */
function frontmatter(raw: string): Record<string, string> {
  const block = /^---\r?\n([\s\S]*?)\r?\n---/.exec(raw)
  if (!block) return {}
  const data: Record<string, string> = {}
  const lines = block[1].split(/\r?\n/)
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    if (!line.trim() || line.trimStart().startsWith("#")) continue
    const entry = /^([A-Za-z0-9_-]+):(.*)$/.exec(line)
    if (!entry) continue
    let value = entry[2].trim()
    if (value === "" || value === ">" || value === "|" || value === ">-" || value === "|-") {
      const parts: string[] = []
      while (i + 1 < lines.length && (lines[i + 1].startsWith("  ") || lines[i + 1].startsWith("\t"))) {
        parts.push(lines[++i].trim())
      }
      value = parts.join(" ").replace(/\s+/g, " ").trim()
    } else {
      value = value.replace(/^["']|["']$/g, "")
    }
    data[entry[1]] = value
  }
  return data
}

export function scanSkills(): SkillRecord[] {
  const found: SkillRecord[] = []
  const roots = new Map<string, number>()

  for (const root of ROOTS) {
    let entries
    try {
      if (!existsSync(root.dir)) continue
      entries = readdirSync(root.dir, { withFileTypes: true })
    } catch {
      continue
    }
    for (const entry of entries) {
      if (!entry.isDirectory()) continue
      const file = join(root.dir, entry.name, "SKILL.md")
      if (!existsSync(file)) continue
      let meta: Record<string, string>
      try {
        meta = frontmatter(readFileSync(file, "utf8"))
      } catch {
        continue
      }
      const name = meta.name || entry.name
      roots.set(name, (roots.get(name) ?? 0) + 1)
      found.push({
        name,
        description: meta.description || "",
        root: root.key,
        path: file,
        duplicate: false,
      })
    }
  }

  for (const skill of found) skill.duplicate = (roots.get(skill.name) ?? 0) > 1
  found.sort((a, b) => a.name.localeCompare(b.name))
  return found
}