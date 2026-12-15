#!/usr/bin/env node
// Zero-dependency stdio MCP server exposing the Jev-Style decision API (api.jevstyle.com).
const API_URL = process.env.JEV_API_URL ?? "https://api.jevstyle.com/v1"
const API_KEY = process.env.JEV_API_KEY
const TIMEOUT_MS = Number(process.env.JEV_TIMEOUT_MS ?? 120000)

const TOOLS = [
  {
    name: "jev_decide",
    description:
      "Ask the Jev-Style 2B decision model (jev-style-2b-decision-v3) one or more typed questions about a piece of text and get calibrated probabilities back. " +
      "Question types: 'noul' = yes/no (probability 0-1); 'choice' = pick one label, requires a 'criteria' map of label -> description (or null); " +
      "'score' = ordered scale, 'criteria' is 2-10 strings from low to high. Max ~8000 input tokens.",
    inputSchema: {
      type: "object",
      properties: {
        state: { type: "string", description: "The text/situation to judge, e.g. a customer message." },
        questions: {
          type: "object",
          description:
            'Map of question name -> {type, instructions, criteria?}. Example: {"refund": {"type": "noul", "instructions": "The customer asks for money back."}, ' +
            '"team": {"type": "choice", "instructions": "Which team handles this?", "criteria": {"billing": "charges, refunds", "tech": "bugs", "sales": null}}}',
          additionalProperties: {
            type: "object",
            properties: {
              type: { type: "string", enum: ["noul", "choice", "score"] },
              instructions: { type: "string" },
              criteria: {},
            },
            required: ["type", "instructions"],
          },
        },
      },
      required: ["state", "questions"],
      additionalProperties: false,
    },
  },
  {
    name: "jev_models",
    description: "List the Jev-Style models available to this API key.",
    inputSchema: { type: "object", properties: {}, additionalProperties: false },
  },
]

async function callApi(path, body) {
  if (!API_KEY) throw new Error("JEV_API_KEY is not set in the MCP server environment.")
  const res = await fetch(`${API_URL}${path}`, {
    method: body ? "POST" : "GET",
    headers: { Authorization: `Bearer ${API_KEY}`, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(TIMEOUT_MS),
  })
  const text = await res.text()
  if (!res.ok) throw new Error(`Jev API ${res.status}: ${text.slice(0, 500) || res.statusText}`)
  return text
}

function send(msg) {
  process.stdout.write(JSON.stringify(msg) + "\n")
}

function reply(id, result) {
  send({ jsonrpc: "2.0", id, result })
}

function replyError(id, code, message) {
  send({ jsonrpc: "2.0", id, error: { code, message } })
}

async function handle(msg) {
  const { id, method, params } = msg
  const isNotification = id === undefined || id === null

  switch (method) {
    case "initialize":
      return reply(id, {
        protocolVersion: params?.protocolVersion ?? "2024-11-05",
        capabilities: { tools: { listChanged: false } },
        serverInfo: { name: "jev-mcp", version: "1.0.0" },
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
        if (name === "jev_decide") {
          if (typeof args.state !== "string" || !args.questions || typeof args.questions !== "object") {
            return replyError(id, -32602, "jev_decide requires 'state' (string) and 'questions' (object)")
          }
          const text = await callApi("/systemone", { state: args.state, questions: args.questions })
          return reply(id, { content: [{ type: "text", text }] })
        }
        if (name === "jev_models") {
          const text = await callApi("/models")
          return reply(id, { content: [{ type: "text", text }] })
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
    let msg
    try {
      msg = JSON.parse(line)
    } catch (err) {
      process.stderr.write(`parse error: ${err?.message ?? err}\n`)
      continue
    }
    handle(msg)
  }
})
