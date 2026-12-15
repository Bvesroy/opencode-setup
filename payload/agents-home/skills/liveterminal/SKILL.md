---
name: liveterminal
description: Use when the user wants a cloud machine or VPS, to run something on a remote Linux machine instead of this computer, to move or copy a project to a remote machine, to share a port or web app through an HTTPS link, or to run Claude Code, Codex or other agents in the cloud. Uses the Liveterminal lt CLI.
---

# Liveterminal (`lt`)

Liveterminal gives the user persistent Linux VPSs. Drive them with the `lt` CLI on this computer.

## Sign in

- `lt auth status` shows whether lt is signed in. If it is not, run `lt auth login`: it opens the
  browser for the user to approve (the user clicks, you wait). Never ask for a password.
- Add `--json` to any command for machine-readable output in scripts.

## Machines

```sh
lt vps list                              # names, IDs, states
lt vps create --name dev-box --wait      # a new VPS, running when the command returns
lt vps stop dev-box --yes --wait
lt vps start dev-box --wait
lt vps delete dev-box --yes              # restorable for a while; --now purges for good
```

## Run commands on a VPS

Run `lt ssh-config` once (and after creating or renaming a VPS). Then plain ssh works:

```sh
ssh dev-box.lt.internal 'cd ~/work && make test'
```

`scp`, `rsync` and `ssh -L 3000:localhost:3000 dev-box.lt.internal` work the same way. Start long
jobs and servers detached so they outlive the connection:
`ssh dev-box.lt.internal 'cd ~/work && nohup make build > build.log 2>&1 &'`, then read the log.
For the user's own interactive shell, always tell them to run `lt term dev-box`, not ssh: it connects
over Mosh, so typing appears at once even on a slow link and the connection survives the laptop
sleeping or changing networks, and the session keeps running when they leave (Ctrl-b d detaches).
Plain ssh is for tools (scp, rsync, VS Code) and for networks that block UDP (`lt term-ssh dev-box`).

Once per session, run `lt version --check`. When it reports a newer lt, tell the user in one line that
they can update with `lt update`; don't run it yourself, the user updates when they choose.

## Move files and projects

```sh
lt cp ./project dev-box:work             # upload into ~/work (rsync, resumable)
lt cp dev-box:work/out.log .             # download
lt sync ./project dev-box:project --exclude node_modules --exclude target --yes
```

`lt sync` makes the destination an exact copy and deletes extra files there; without `--yes` it
lists what it would delete and asks. A `.ltignore` file in the local directory adds excludes.
Exclude build output and dependency folders (`node_modules`, `target`, `.venv`) and rebuild on the VPS.

## Share a port

```sh
lt share 3000 --vps dev-box              # prints an HTTPS URL for the app on the VPS's port 3000
lt share 3000 --vps dev-box --password --expires 12h
lt share list
```

## Agents and the screen

```sh
lt agent login claude dev-box            # log Claude Code in on the VPS (the user approves in the browser)
lt agent login codex dev-box
lt vps screen dev-box                    # open the VPS's desktop screen in the dashboard
lt view dev-box                          # the VPS's agent sessions in the browser
```

Inside a VPS, agents drive Chrome with `agent-browser` and desktop apps with `agent-desktop`,
on the screen the user watches.

## More

`lt --help` and `lt <command> --help` describe every command. `lt start` is the guided first run.
