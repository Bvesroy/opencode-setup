#!/usr/bin/env node
"use strict";
/**
 * opencode-setup installer engine (Node stdlib only, no dependencies).
 *
 * Installs a complete OpenCode v2 setup onto macOS, Linux, Windows and
 * Termux from the payload shipped in this repository:
 *   ~/.config/opencode        (config, agents, commands, plugins, skills, MCP helpers)
 *   ~/.opencode/commands      (extra slash commands)
 *   ~/.agents/skills          (the full skills library)
 *   ~/skills                  (symlink farm used by the skills MCP server)
 *
 * Secrets are never installed: every provider key in the payload config is an
 * {env:NAME} reference. This script writes a blank ~/.config/opencode/.env
 * template and, interactively, can collect values and export instructions.
 *
 * Usage: opencode-setup [--dry-run] [--skip-opencode] [--yes]
 *                        [--config-dir PATH] [--agents-dir PATH]
 *                        [--opencode-home PATH] [--home PATH]
 */
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");
const readline = require("readline");

const args = process.argv.slice(2);
const opts = { dryRun: false, skipOpencode: false, yes: false };
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === "--dry-run") opts.dryRun = true;
  else if (a === "--skip-opencode") opts.skipOpencode = true;
  else if (a === "--yes" || a === "-y") opts.yes = true;
  else if (a === "--help" || a === "-h") {
    console.log("opencode-setup [--dry-run] [--skip-opencode] [--yes] [--config-dir P] [--agents-dir P] [--opencode-home P] [--home P]");
    process.exit(0);
  } else if (a.startsWith("--config-dir")) opts.configDir = takeValue(args, ++i, a);
  else if (a.startsWith("--agents-dir")) opts.agentsDir = takeValue(args, ++i, a);
  else if (a.startsWith("--opencode-home")) opts.opencodeHome = takeValue(args, ++i, a);
  else if (a.startsWith("--home")) opts.homeDir = takeValue(args, ++i, a);
  else { console.error("Unknown argument: " + a); process.exit(2); }
}
function takeValue(argv, idx, flag) {
  if (flag.includes("=")) return flag.split("=").slice(1).join("=");
  if (idx >= argv.length) { console.error("Missing value for " + flag); process.exit(2); }
  return argv[idx];
}

const HOME = opts.homeDir ? path.resolve(opts.homeDir) : os.homedir();
const CONFIG_DIR = opts.configDir ? path.resolve(opts.configDir)
  : path.join(process.env.XDG_CONFIG_HOME || path.join(HOME, ".config"), "opencode");
const AGENTS_DIR = opts.agentsDir ? path.resolve(opts.agentsDir) : path.join(HOME, ".agents");
const OPENCODE_HOME = opts.opencodeHome ? path.resolve(opts.opencodeHome) : path.join(HOME, ".opencode");
const PAYLOAD = path.join(__dirname, "..", "payload");
const TEXT_EXT = new Set([".json", ".jsonc", ".md", ".toml", ".py", ".sh", ".js", ".mjs", ".ts", ".tsx", ".txt", ".yaml", ".yml", ".html", ".css"]);
const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
let copied = 0, backedUp = 0, warnings = 0;

function log(...m) { console.log(...m); }
function warn(...m) { warnings++; console.warn("[warn]", ...m); }
function toPosix(p) { return p.split(path.sep).join("/"); }

if (!fs.existsSync(path.join(PAYLOAD, "config", "opencode.jsonc"))) {
  console.error("Payload not found next to this installer (" + PAYLOAD + ").");
  console.error("Run from a repo checkout, or use install.sh / install.ps1 which downloads it.");
  process.exit(2);
}

/** Copy src tree onto dest tree (merge). Conflicting files are backed up first. */
function copyTreeRooted(src, dest) {
  const backupRoot = dest + ".setup-backup-" + stamp;
  const walk = (s, d) => {
    if (!fs.existsSync(s)) return;
    for (const e of fs.readdirSync(s, { withFileTypes: true })) {
      const sp = path.join(s, e.name), dp = path.join(d, e.name);
      if (e.isDirectory()) { if (!opts.dryRun) fs.mkdirSync(dp, { recursive: true }); walk(sp, dp); }
      else if (e.isFile() || e.isSymbolicLink()) {
        if (fs.existsSync(dp) && !opts.dryRun) {
          const bp = path.join(backupRoot, path.relative(dest, dp));
          fs.mkdirSync(path.dirname(bp), { recursive: true });
          fs.copyFileSync(dp, bp); backedUp++;
        }
        if (!opts.dryRun) { fs.mkdirSync(path.dirname(dp), { recursive: true }); fs.copyFileSync(fs.realpathSync(sp), dp); }
        copied++;
      }
    }
  };
  walk(src, dest);
  return backedUp ? backupRoot : null;
}

function retokenize(root) {
  if (opts.dryRun || !fs.existsSync(root)) return;
  const reps = [["__CONFIG_DIR__", toPosix(CONFIG_DIR)], ["__AGENTS_DIR__", toPosix(AGENTS_DIR)], ["__HOME__", toPosix(HOME)]];
  const walk = (dir) => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, e.name);
      if (e.isDirectory()) walk(p);
      else if (TEXT_EXT.has(path.extname(e.name).toLowerCase()) && fs.statSync(p).size < 3_000_000) {
        let t = fs.readFileSync(p, "utf8");
        const orig = t;
        for (const [tok, val] of reps) t = t.split(tok).join(val);
        if (t !== orig) fs.writeFileSync(p, t);
      }
    }
  };
  walk(root);
}

function parseEnvExample(file) {
  const names = [];
  if (!fs.existsSync(file)) return names;
  for (const line of fs.readFileSync(file, "utf8").split("\n")) {
    const m = line.match(/^([A-Z][A-Z0-9_]*)=/);
    if (m) names.push(m[1]);
  }
  return names;
}

function makeFarm() {
  const farm = path.join(HOME, "skills");
  const sources = [path.join(AGENTS_DIR, "skills"), path.join(CONFIG_DIR, "skills")];
  let made = 0;
  for (const srcDir of sources) {
    if (!fs.existsSync(srcDir)) continue;
    for (const name of fs.readdirSync(srcDir)) {
      const target = path.join(srcDir, name);
      try { if (!fs.statSync(target).isDirectory()) continue; } catch { continue; }
      const link = path.join(farm, name);
      if (fs.existsSync(link) || pathExists(link)) continue;
      if (opts.dryRun) { made++; continue; }
      try {
        fs.mkdirSync(farm, { recursive: true });
        fs.symlinkSync(target, link, process.platform === "win32" ? "junction" : "dir");
        made++;
      } catch (err) { warn("skill farm link skipped for " + name + ": " + err.message); }
    }
  }
  return made;
}
function pathExists(p) { try { fs.lstatSync(p); return true; } catch { return false; } }

function hasCmd(cmd, extraArgs) {
  const r = spawnSync(process.platform === "win32" ? cmd + ".cmd" : cmd, extraArgs || ["--version"], { encoding: "utf8", shell: process.platform === "win32" });
  return r.status === 0;
}
function run(cmd, cmdArgs, label) {
  log("  $ " + [cmd, ...cmdArgs].join(" "));
  if (opts.dryRun) return true;
  const r = spawnSync(cmd, cmdArgs, { stdio: "inherit", shell: process.platform === "win32" });
  if (r.status !== 0) { warn((label || cmd) + " failed (exit " + r.status + ")"); return false; }
  return true;
}

function installOpencode() {
  if (hasCmd("opencode")) { log("opencode already installed: " + (spawnSync("opencode", ["--version"], { encoding: "utf8" }).stdout || "").trim()); return; }
  log("Installing OpenCode v2...");
  const isTermux = !!process.env.TERMUX_VERSION || (process.env.PREFIX || "").includes("com.termux");
  if (process.platform === "win32") {
    if (hasCmd("npm")) { run("npm", ["install", "-g", "@opencode/cli"], "npm install @opencode/cli"); return; }
    const arch = process.arch === "arm64" ? "arm64" : "x64";
    const url = "https://opencode.ai/update/api/latest/cli/opencode/opencode-windows-" + arch + ".zip";
    const dest = path.join(process.env.LOCALAPPDATA || path.join(HOME, "AppData", "Local"), "Programs", "opencode");
    if (!opts.dryRun) fs.mkdirSync(dest, { recursive: true });
    const ps = "$ErrorActionPreference='Stop'; Invoke-WebRequest -Uri '" + url + "' -OutFile $env:TEMP\\opencode.zip; Expand-Archive -Force $env:TEMP\\opencode.zip '" + dest + "'";
    if (run("powershell", ["-NoProfile", "-Command", ps], "download opencode windows zip")) {
      warn("Add this folder to PATH if opencode is not found: " + dest);
    }
    return;
  }
  if (process.platform === "darwin") {
    if (hasCmd("brew")) { run("brew", ["install", "anomalyco/tap/opencode-v2"], "brew install opencode-v2"); return; }
  }
  if (isTermux) {
    if (!hasCmd("node") && hasCmd("pkg")) run("pkg", ["install", "-y", "nodejs", "git"], "pkg install nodejs");
    if (hasCmd("npm")) { run("npm", ["install", "-g", "@opencode/cli"], "npm install @opencode/cli"); return; }
  }
  if (hasCmd("npm") && process.platform === "darwin" && !hasCmd("brew")) {
    run("npm", ["install", "-g", "@opencode/cli"], "npm install @opencode/cli"); return;
  }
  run("bash", ["-c", "curl -fsSL https://opencode.ai/v2/install | bash"], "official install script");
}

async function collectEnv(names) {
  const values = {};
  const interactive = process.stdin.isTTY && !opts.yes && !opts.dryRun;
  if (interactive && names.length) {
    const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
    const q = (s) => new Promise((res) => rl.question(s, res));
    const fill = (await q("Enter API keys now into ~/.config/opencode/.env? [y/N] ")).trim().toLowerCase();
    if (fill === "y" || fill === "yes") {
      for (const n of names) {
        const v = (await q(n + "= ")).trim();
        if (v) values[n] = v;
      }
    }
    rl.close();
  }
  return values;
}

async function main() {
  log("opencode-setup" + (opts.dryRun ? " (dry run - nothing will be written)" : ""));
  log("  home:    " + HOME);
  log("  config:  " + CONFIG_DIR);
  log("  agents:  " + AGENTS_DIR);
  log("  .opencode: " + OPENCODE_HOME);

  const b1 = copyTreeRooted(path.join(PAYLOAD, "config"), CONFIG_DIR);
  const b2 = copyTreeRooted(path.join(PAYLOAD, "agents-home"), AGENTS_DIR);
  const b3 = copyTreeRooted(path.join(PAYLOAD, "opencode-home"), OPENCODE_HOME);
  log("Copied " + copied + " files" + (opts.dryRun ? " (planned)" : "") + ".");
  for (const b of [b1, b2, b3]) if (b) log("  overwritten files backed up to: " + b);

  retokenize(CONFIG_DIR); retokenize(AGENTS_DIR); retokenize(OPENCODE_HOME);

  // .env template + optional interactive fill
  const envNames = parseEnvExample(path.join(PAYLOAD, "config", ".env.example"));
  const values = await collectEnv(envNames);
  const envPath = path.join(CONFIG_DIR, ".env");
  if (!opts.dryRun) {
    fs.mkdirSync(CONFIG_DIR, { recursive: true });
    let existing = {};
    if (fs.existsSync(envPath)) {
      for (const line of fs.readFileSync(envPath, "utf8").split("\n")) {
        const m = line.match(/^([A-Z][A-Z0-9_]*)=(.*)$/);
        if (m) existing[m[1]] = m[2];
      }
    }
    const lines = envNames.map((n) => n + "=" + (values[n] ?? existing[n] ?? ""));
    fs.writeFileSync(envPath, lines.join("\n") + "\n", { mode: 0o600 });
    try { fs.chmodSync(envPath, 0o600); } catch {}
    const filled = Object.keys(values).length;
    const txt = [
      "OpenCode reads {env:NAME} references from this process environment.",
      "Fill " + envPath + " and export the same values in your shell, e.g.:",
      "",
      "  # bash / zsh",
      "  set -a; source ~/.config/opencode/.env; set +a",
      "",
      "  # fish",
      "  while read -l line; set -l k (string split -m1 = $line); set -gx $k[1] $k[2]; end < ~/.config/opencode/.env",
      "",
      "  # PowerShell",
      "  Get-Content ~/.config/opencode/.env | ForEach-Object { $k,$v = $_ -split '=',2; Set-Item \"Env:$k\" $v }",
      "",
      filled ? ("Filled " + filled + " value(s) interactively - still export them in your shell profile.") : "No values were entered during install.",
      "Providers that support OAuth can instead use: opencode auth login",
    ].join("\n");
    fs.writeFileSync(path.join(CONFIG_DIR, "ENV-SETUP.txt"), txt + "\n");
    log("Wrote " + envPath + " (" + envNames.length + " variables" + (filled ? ", " + filled + " filled" : ", blank template") + ").");
  } else {
    log("Would write " + envPath + " with " + envNames.length + " variables.");
  }

  const farmCount = makeFarm();
  log("Skill farm ~/skills: " + farmCount + " link(s)" + (opts.dryRun ? " planned" : " ensured") + ".");

  if (!opts.skipOpencode) installOpencode();
  else log("Skipped OpenCode installation (--skip-opencode).");

  log("");
  log("Next steps:");
  log("  1. Export keys:  see " + path.join(CONFIG_DIR, "ENV-SETUP.txt"));
  log("  2. Log in where supported:  opencode auth login");
  log("  3. Start:  opencode");
  if (warnings) log(warnings + " warning(s) above - config is installed regardless.");
  log("Done.");
}

main().catch((err) => { console.error("FAIL: " + err.message); process.exit(1); });
