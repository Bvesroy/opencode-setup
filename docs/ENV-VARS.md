# Environment variables

The installed configs never contain a literal key. Every credential is an
OpenCode `{env:NAME}` reference, resolved from your shell environment at
startup (unset variables substitute as empty strings). The installer writes
these names blank into `~/.config/opencode/.env`; fill in the ones for the
providers you use and export them (see `~/.config/opencode/ENV-SETUP.txt`).

| Variable | Used by |
|---|---|
| `ANTHROPIC_API_KEY` | provider `anthropic` |
| `ANTSEED_API_KEY` | provider `antseed` |
| `APIKEYCASA_API_KEY` | provider `apikeycasa` |
| `BOZROUTER_API_KEY` | provider `bozrouter` |
| `CHEAPLLM_API_KEY` | provider `cheapllm` |
| `COARENA_API_KEY` | provider `coarena` |
| `COARENA_ANTHROPIC_API_KEY` | provider `coarena-anthropic` |
| `CROWLLM_API_KEY` | provider `crowllm`, some `deepseek-free` models |
| `DEEPSEEK_API_KEY` | provider `deepseek` |
| `DEEPSEEK_FREE_API_KEY` | `providers.deepseek-free` settings |
| `EXPERIENTIAL_API_KEY` | provider `experiential` |
| `FORTYTWO_API_KEY` | `providers.fortytwo` settings |
| `FREELLMAPI_API_KEY` | provider `freellmapi` |
| `GOOGLE_API_KEY` | provider `google` |
| `INCEPTION_API_KEY` | provider `inception` |
| `INCEPTION2_API_KEY` | provider `inception2` |
| `INFRON_API_KEY` | provider `infron` |
| `ITERACOMPUTE_API_KEY` | `providers.iteracompute` settings |
| `JEV_API_KEY` | MCP server `jev` environment |
| `LEBREL_API_KEY` | `providers.lebrel` settings |
| `NUMES_API_KEY` | `providers.numes` settings, some `deepseek-free` models |
| `NUN_API_KEY` | provider `nun` |
| `NUN_BASE_PATH` | path segment token in provider `nun` baseURL |
| `NVIDIA_API_KEY` | provider `nvidia` |
| `OLLAMA_API_KEY` | provider `ollama-cloud` |
| `OPENAI_API_KEY` | provider `openai` |
| `OPENFERENCE_API_KEY` | `providers.openference` settings |
| `OXIONAI_API_KEY` | provider `oxionai` |
| `RADOXAI_API_KEY` | provider `radoxai` |
| `RADOXAI_CLAUDE_API_KEY` | provider `radoxai-claude` |
| `REFUSELESS_API_KEY` | provider `refuseless` |
| `RESPAN_API_KEY` | provider `respan`, `config/optional/respan-sync.py` |
| `RUNCOMPUTER_API_KEY` | provider `runcomputer` |
| `SANDBASE_API_KEY` | provider `sandbase` |
| `THK_API_KEY` | provider `thk` |
| `TOKENVALLEY_API_KEY` | `providers.tokenvalley` settings |
| `TREG_API_KEY` | MCP server `treg` Authorization header (value only — the `Bearer` prefix stays in config) |
| `ZENMUX_API_KEY` | provider `zenmux` |

Notes:

- Providers that support OAuth instead of API keys can skip their variable:
  run `opencode auth login` and remove/ignore the env ref.
- A missing key does not break startup; that provider's models simply fail
  when called. `opencode models` lists models regardless.
- Never commit a filled `.env`. The repo `.gitignore` blocks it.
