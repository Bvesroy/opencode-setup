import { createSignal, For, onCleanup, onMount, Show } from "solid-js"
import { usePlugin } from "@opencode/plugin/tui"
import { scanSkills, type SkillRecord } from "./skills"

/** Rows kept on screen before the list starts scrolling. */
const MAX_VISIBLE = 14

/** A skill counts as in use once a `skill` tool call succeeds for it. */
function usedSkillName(part: any): string | undefined {
  if (part?.type !== "tool") return undefined
  const tool: unknown = part.tool
  // `skill` is the built-in tool; the MCP variants are namespaced by server key.
  const isNative = tool === "skill"
  const isMcp = typeof tool === "string" && /^skills?_skill_load$/.test(tool)
  if (!isNative && !isMcp) return undefined
  if (part.state?.status === "error") return undefined
  const name = part.state?.input?.name
  return typeof name === "string" && name.length > 0 ? name : undefined
}

export function SkillsPanel(props: { sessionID: string }) {
  const api = usePlugin() as any
  const [skills, setSkills] = createSignal<SkillRecord[]>([])
  const [active, setActive] = createSignal<ReadonlySet<string>>(new Set())
  const [open, setOpen] = createSignal<boolean>(false)

  let storeState: any
  let persist: ((fn: (value: any) => void) => Promise<unknown>) | undefined

  const muted = () => api.theme?.text?.muted ?? api.theme?.textMuted
  const base = () => api.theme?.text?.base ?? api.theme?.text
  const success = () =>
    api.theme?.text?.feedback?.success?.base ?? api.theme?.current?.success ?? api.theme?.success

  onMount(() => {
    // Prefer the server catalog so the panel lists exactly what the skill tool can
    // load. The filesystem scan is only a fallback if the server is unreachable.
    Promise.resolve(api?.client?.skill?.list?.({}))
      .then((res: any) => {
        const rows: any[] = res?.data?.skills ?? res?.data ?? res
        if (!Array.isArray(rows) || rows.length === 0) return setSkills(scanSkills())
        setSkills(
          rows.map((row: any) => ({
            name: String(row?.name ?? row?.id ?? ""),
            description: String(row?.description ?? ""),
            root: "opencode",
            path: String(row?.path ?? ""),
            duplicate: false,
          })),
        )
      })
      .catch(() => setSkills(scanSkills()))

    // Expand state is remembered through the shared plugin storage.
    try {
      const store = api?.storage?.store?.("skills-panel", { initial: { open: false } })
      if (Array.isArray(store)) {
        storeState = store[0]
        persist = store[1]
        setOpen(Boolean(storeState?.open))
      }
    } catch {
      // Storage is optional; the panel still works without persistence.
    }

    // Skill usage only reaches us as live tool parts, so track them as they land.
    let stop: (() => void) | undefined
    try {
      stop = api?.data?.on?.("message.part.updated", (event: any) => {
        const part = event?.properties?.part ?? event?.properties
        const sessionID = part?.sessionID ?? event?.properties?.sessionID
        if (sessionID && sessionID !== props.sessionID) return
        const name = usedSkillName(part)
        if (!name) return
        setActive((current) => {
          if (current.has(name)) return current
          const next = new Set(current)
          next.add(name)
          return next
        })
      })
    } catch {
      // Hosts without this event simply never show a dot.
    }

    onCleanup(() => {
      try {
        stop?.()
      } catch {
        // Already detached.
      }
    })
  })

  const toggle = () => {
    const next = !open()
    setOpen(next)
    if (!storeState) return
    try {
      Promise.resolve(persist?.((value: any) => (value.open = next))).catch(() => {})
    } catch {
      // Persistence is best effort.
    }
  }

  // Active skills float to the top so a green dot is never scrolled out of view.
  const rows = () => {
    const names = active()
    const used: SkillRecord[] = []
    const rest: SkillRecord[] = []
    for (const skill of skills()) (names.has(skill.name) ? used : rest).push(skill)
    return [...used, ...rest]
  }

  const activeCount = () => {
    const names = active()
    return skills().filter((skill) => names.has(skill.name)).length
  }

  return (
    <box flexDirection="column" flexShrink={0} paddingLeft={1} paddingRight={1}>
      <box
        id="skills-panel-header"
        flexDirection="row"
        gap={1}
        flexShrink={0}
        onMouseDown={toggle}
        onMouseUp={toggle}
      >
        <text fg={base()} flexShrink={0}>
          {() => (open() ? "▼" : "▶")}
        </text>
        <text fg={base()} flexShrink={0}>
          Skills
        </text>
        <text fg={muted()} flexShrink={1} minWidth={0}>
          {() => {
            const count = skills().length
            const used = activeCount()
            if (!open() && used > 0) return ` (${count} · ${used} in use)`
            return ` (${count})`
          }}
        </text>
      </box>

      <Show when={open()}>
        <scrollbox
          id="skills-panel-list"
          flexShrink={0}
          minWidth={0}
          height={Math.min(rows().length, MAX_VISIBLE)}
          verticalScrollbarOptions={{ visible: false }}
          horizontalScrollbarOptions={{ visible: false }}
        >
          <For each={rows()}>
            {(skill) => {
              const on = () => active().has(skill.name)
              return (
                <box flexDirection="row" gap={1} flexShrink={0} minWidth={0}>
                  <text fg={on() ? success() : muted()} flexShrink={0}>
                    {() => (on() ? "●" : "○")}
                  </text>
                  <text
                    fg={on() ? base() : muted()}
                    wrapMode="none"
                    truncate
                    flexGrow={1}
                    flexShrink={1}
                    minWidth={0}
                  >
                    {() => skill.name}
                  </text>
                  {skill.duplicate && (
                    <text fg={muted()} flexShrink={0}>
                      dup
                    </text>
                  )}
                </box>
              )
            }}
          </For>
        </scrollbox>
      </Show>
    </box>
  )
}