// sse-finish-last — OpenCode v2 global plugin
//
// Fixes: AI.Error.InvalidProviderOutput: OpenAI Chat received content after
// the finish reason  (followed by "Failed to drain Session").
//
// Some OpenAI-compatible gateways (Radox AI, SenseNova, DashScope, ...) send a
// content / reasoning / tool-call delta AFTER the chunk that carries
// `finish_reason`. OpenCode's strict OpenAI Chat adapter rejects such a stream
// and kills the whole turn. This transform leaves the provider's bytes
// untouched except that the chunk carrying `finish_reason` is re-emitted with
// the reason cleared (its content/usage stay in place) and one synthetic
// finish chunk is appended just before `data: [DONE]`. Late deltas therefore
// arrive BEFORE the finish reason instead of after it.
//
// Streams that never send a finish reason are left exactly as they are, so a
// genuinely cut stream still surfaces as an incomplete, retryable turn.
//
// Env knobs (all optional):
//   OPENCODE_SSE_FINISH_LAST_DISABLE=1  - turn the plugin off
//   OPENCODE_SSE_FINISH_LAST_DEBUG=1    - log to stderr
//   OPENCODE_SSE_FINISH_LAST_LOG=<path> - append log lines to a file

import { appendFileSync } from "node:fs"
import { Plugin } from "@opencode/plugin"

const asToggle = (value: string | undefined) =>
  ["1", "true", "yes", "on"].includes((value ?? "").trim().toLowerCase())

const DEBUG = asToggle(process.env.OPENCODE_SSE_FINISH_LAST_DEBUG)
const LOG_FILE = process.env.OPENCODE_SSE_FINISH_LAST_LOG ?? ""
const DISABLED = asToggle(process.env.OPENCODE_SSE_FINISH_LAST_DISABLE)

const log = (message: string) => {
  if (!DEBUG && !LOG_FILE) return
  const line = `[sse-finish-last] ${new Date().toISOString()} ${message}\n`
  try {
    if (LOG_FILE) appendFileSync(LOG_FILE, line)
    else console.error(line.trimEnd())
  } catch {
    // logging must never break a request
  }
}

type JsonObject = Record<string, unknown>

const DATA_LINE = /^data:\s?(.*)$/

/** Move any chunk carrying `finish_reason` to the end of an OpenAI SSE stream. */
export function finishLastTransform(): TransformStream<Uint8Array, Uint8Array> {
  const decoder = new TextDecoder()
  const encoder = new TextEncoder()
  let buffer = ""
  let template: JsonObject | null = null
  const finishReasons = new Map<number, string>()
  let sawDone = false
  let held = 0

  const write = (controller: TransformStreamDefaultController<Uint8Array>, text: string) => {
    controller.enqueue(encoder.encode(text))
  }

  const handleLine = (controller: TransformStreamDefaultController<Uint8Array>, raw: string) => {
    const eol = raw.endsWith("\r") ? "\r\n" : "\n"
    const line = raw.endsWith("\r") ? raw.slice(0, -1) : raw
    const match = DATA_LINE.exec(line)
    if (!match) {
      // comments, event names, blank separator lines: pass through verbatim
      write(controller, raw + "\n")
      return
    }
    const payload = match[1] ?? ""
    if (payload.trim() === "[DONE]") {
      sawDone = true // replayed in flush(), after the synthetic finish chunk
      return
    }
    let parsed: JsonObject
    try {
      parsed = JSON.parse(payload) as JsonObject
    } catch {
      write(controller, raw + "\n")
      return
    }
    if (parsed === null || typeof parsed !== "object") {
      write(controller, raw + "\n")
      return
    }
    const choices = Array.isArray(parsed.choices) ? (parsed.choices as unknown[]) : null
    if (!choices || choices.length === 0) {
      // A chunk without choices (e.g. a trailing usage-only chunk) is not an
      // ordering problem; forward it untouched.
      write(controller, raw + "\n")
      return
    }
    let sawFinish = false
    choices.forEach((choice, position) => {
      if (choice === null || typeof choice !== "object") return
      const entry = choice as JsonObject
      const reason = entry.finish_reason
      if (reason === undefined || reason === null) return
      sawFinish = true
      const rawIndex = entry.index
      const index = typeof rawIndex === "number" && Number.isFinite(rawIndex) ? rawIndex : position
      finishReasons.set(index, String(reason))
    })
    if (!sawFinish) {
      write(controller, raw + "\n")
      return
    }
    // Hold the finish reason back: strip it in place so any later chunk stays
    // BEFORE the finish for the adapter; re-emitted as a fresh chunk at the end.
    template = parsed
    held += 1
    const stripped = {
      ...parsed,
      choices: choices.map((choice) =>
        choice !== null && typeof choice === "object" ? { ...(choice as JsonObject), finish_reason: null } : choice,
      ),
    }
    write(controller, "data: " + JSON.stringify(stripped) + eol)
  }

  return new TransformStream({
    transform(chunk, controller) {
      buffer += decoder.decode(chunk, { stream: true })
      let index: number
      while ((index = buffer.indexOf("\n")) >= 0) {
        const raw = buffer.slice(0, index)
        buffer = buffer.slice(index + 1)
        handleLine(controller, raw)
      }
    },
    flush(controller) {
      buffer += decoder.decode()
      if (buffer.length > 0) {
        handleLine(controller, buffer)
        buffer = ""
      }
      if (template && finishReasons.size > 0) {
        for (const [index, reason] of [...finishReasons.entries()].sort((a, b) => a[0] - b[0])) {
          write(
            controller,
            "data: " +
              JSON.stringify({
                id: template.id,
                object: template.object ?? "chat.completion.chunk",
                created: template.created,
                model: template.model,
                choices: [{ index, delta: {}, finish_reason: reason }],
              }) +
              "\n\n",
          )
        }
        log(
          `moved finish reason '${[...finishReasons.values()].join(",")}' to the end of the stream (${held} chunk(s) held)`,
        )
      }
      if (sawDone) write(controller, "data: [DONE]\n\n")
    },
  })
}

/**
 * Wrap a provider body so a socket that dies mid-stream ends cleanly instead of
 * rejecting: flush() then decides from what arrived whether the stream had a
 * finish reason (complete) or not (left unterminated for opencode to retry).
 */
function tolerantReadable(source: ReadableStream<Uint8Array>): ReadableStream<Uint8Array> {
  const reader = source.getReader()
  return new ReadableStream<Uint8Array>({
    async pull(controller) {
      try {
        const { done, value } = await reader.read()
        if (done) controller.close()
        else if (value !== undefined) controller.enqueue(value)
      } catch {
        // socket died mid-stream: close cleanly so flush() can terminate
        try {
          controller.close()
        } catch {
          // already closed
        }
      }
    },
    cancel(reason) {
      return reader.cancel(reason)
    },
  })
}

export default Plugin.define({
  id: "sse-finish-last",
  async setup(ctx) {
    if (DISABLED) return () => {}
    if (typeof ctx?.session?.hook !== "function") return () => {}
    const registration = await ctx.session.hook("http.response", (event) => {
      try {
        const response = event?.response
        if (!response || typeof response !== "object" || !response.body) return
        if (response.ok === false) return
        const contentType = response.headers?.get?.("content-type") ?? ""
        if (!/text\/event-stream/i.test(contentType)) return
        event.response = new Response(tolerantReadable(response.body).pipeThrough(finishLastTransform()), {
          status: response.status,
          statusText: response.statusText,
          headers: response.headers,
        })
        log(`normalising SSE stream (${event.request?.url ?? "provider request"})`)
      } catch (error) {
        log(`response left untouched: ${String(error)}`)
      }
    })
    return async () => {
      try {
        await registration?.dispose?.()
      } catch {
        // dispose is best-effort
      }
    }
  },
})
