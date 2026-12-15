import { createSignal, onCleanup, onMount } from "solid-js"
import { usePlugin } from "@opencode/plugin/tui"

type Assistant = {
  type?: string
  summary?: boolean
  time?: { created?: number; completed?: number }
  tokens?: { output?: number }
}

type SessionData = {
  message: {
    sync?: (sessionID: string) => Promise<unknown>
    list: (sessionID: string) => ReadonlyArray<Assistant> | undefined
  }
}

/** Newest non-summary assistant message in the session. */
function latestAssistant(list: ReadonlyArray<Assistant>): Assistant | undefined {
  for (let i = list.length - 1; i >= 0; i--) {
    const m = list[i]
    if (m?.type === "assistant" && !m.summary) return m
  }
  return undefined
}

/** Output tokens per second, averaged across the message so far. */
function formatRate(info: Assistant | undefined): string | undefined {
  const output = info?.tokens?.output ?? 0
  const start = info?.time?.created
  if (!info || !start || output <= 0) return undefined
  const seconds = ((info.time?.completed ?? Date.now()) - start) / 1000
  if (seconds <= 0) return undefined
  const rate = output / seconds
  if (!Number.isFinite(rate)) return undefined
  // A trailing "*" marks a message that is still streaming.
  const live = info.time?.completed === undefined ? " *" : ""
  return `${rate < 10 ? rate.toFixed(2) : rate.toFixed(1)} tok/s${live}`
}

export function TokenRate(props: { sessionID: string }) {
  const context = usePlugin()
  const [text, setText] = createSignal<string>("")

  const refresh = () => {
    let list: ReadonlyArray<Assistant> = []
    try {
      const session = context.data.session as unknown as SessionData
      list = session.message?.list?.(props.sessionID) ?? []
    } catch {
      setText("")
      return
    }
    setText(formatRate(latestAssistant(list)) ?? "")
  }

  onMount(() => {
    const session = context.data.session as unknown as SessionData
    const id = props.sessionID

    Promise.resolve(session.message?.sync?.(id))
      .then(refresh)
      .catch(() => setText(""))

    // Token events drive updates; the interval keeps an in-flight message
    // ticking between them.
    const timer = setInterval(refresh, 1000)
    let stop: (() => void) | undefined
    try {
      stop = context.data.on("message.updated", refresh)
    } catch {
      // Not every server emits this event; the interval still refreshes.
    }
    onCleanup(() => {
      clearInterval(timer)
      stop?.()
    })
  })

  return (
    <box flexDirection="row" paddingLeft={1} paddingRight={1}>
      <text fg={context.theme.text.muted}>{() => text()}</text>
    </box>
  )
}