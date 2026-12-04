<div align="center">

# Prompt Architect

<picture>
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/hisigma/prompt-architect/main/assets/banner-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/hisigma/prompt-architect/main/assets/banner.svg">
  <img src="https://raw.githubusercontent.com/hisigma/prompt-architect/main/assets/banner.svg" alt="Prompt Architect — turn a vague request into an engineered prompt">
</picture>

<br>
<br>

[![Stack: FastAPI + Ollama](https://img.shields.io/badge/stack-FastAPI%20%C2%B7%20Ollama-00a68f?style=flat-square)](#how-it-works)
[![Runtimes: 11 detected](https://img.shields.io/badge/runtimes-11%20detected-6c5ce7?style=flat-square)](#runtime-detection)
[![Self-hosted](https://img.shields.io/badge/self--hosted-local%20%C2%B7%20no%20API%20keys-4f6f9e?style=flat-square)](#install)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](requirements.txt)
[![License: MIT](https://img.shields.io/badge/license-MIT-4c8c6a?style=flat-square)](LICENSE)
[![Stars](https://img.shields.io/github/stars/hisigma/prompt-architect?style=flat-square&color=c1943a)](https://github.com/hisigma/prompt-architect/stargazers)
[![Last commit](https://img.shields.io/github/last-commit/hisigma/prompt-architect?style=flat-square&color=4f6f9e)](https://github.com/hisigma/prompt-architect/commits/main)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-b26a8a?style=flat-square)](https://github.com/hisigma/prompt-architect/pulls)

<br>

**A prompt compiler that runs on your own machine.** One request in, one structured engineering prompt out — with the right toolchain for the target runtime, a deterministic quality gate on every answer, and no cloud account in the middle.

**[Try the live instance →](https://arescentral.duckdns.org/upgrader/)** · **[Install →](#install)** · **[How it works →](#how-it-works)**

</div>

---

> **In one line**
> `POST /api/upgrade` with `{"prompt": "read entity positions out of a Unity title", "platform": "pc"}`
> → a ten-block prompt naming Source 2, `dwViewMatrix`, `a2x` and the entity list — plus a check that says whether it actually came out complete.

<img src="https://raw.githubusercontent.com/hisigma/prompt-architect/main/assets/screenshot.png" alt="Prompt Architect terminal interface" width="100%">

## Contents

- [Why](#why)
- [Features](#features)
- [Runtime detection](#runtime-detection)
- [Install](#install)
- [Run](#run)
- [Usage](#usage)
- [Configuration](#configuration)
- [How it works](#how-it-works)
- [Output](#output)
- [Failure modes and expectations](#failure-modes-and-expectations)
- [Project layout](#project-layout)
- [Hardening](#hardening)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Community](#community)
- [Contributing](#contributing)
- [License](#license)

## Why

Asking a small local model for "a prompt that explains X" gets you a paragraph of filler. Asking a big model gets you a good prompt and a bill, plus your rough ideas leaving the machine.

This sits in between: a local Ollama model writes the prompt, and everything around it — runtime classification, toolchain injection, structure enforcement, output repair — is deterministic Python that costs nothing and cannot drift. The model only has to fill the creative parts.

The hard part of prompt generation is not prose. It is knowing that a Source 2 title exposes a schema and an entity list while a Source 1 title uses netvar tables, and that a Roblox tool is a Luau script for an executor, not a native memory session. That knowledge is a lookup table, so it lives in code, not in model weights.

## Features

| | |
|---|---|
| **Ten-block structure** | PERSONA, OBJETIVO, CONTEXTO, EXECUÇÃO, RESTRIÇÕES, FORMATO, REGRAS, FALLBACK — every answer, or the gate fails it |
| **Runtime-aware tooling** | 11 runtimes, each with its own tool set, PoC language, and a block-list of every other runtime's tools |
| **Deterministic quality gate** | checks sections, fence closure, proof-of-concept presence, instruction echo, stub bodies, empty sections — zero tokens spent |
| **Automatic repair** | when sections are missing, one short second pass fills only the gap |
| **Version disambiguation** | a Source 2 answer may not cite Source 1 tools; a Source 1 answer may not cite Source 2 ones |
| **Streaming terminal UI** | SSE, live status, queue position, `:fix`, `:arena`, `:export`, presets |
| **CLI + HTTP** | one Python client for desktop, the same API for scripts and the web UI |
| **Local only** | model stays on your box, no API keys, no telemetry, no per-user storage |

## Runtime detection

The classifier reads the request and picks a bucket. Engine hints beat titles, mobile beats
engine, and the Luau runtime always wins for Roblox regardless of device.

| Runtime | Typical target | Analysis tooling | PoC |
|---|---|---|---|
| `luau` | Roblox experiences | script executor, runtime inspector, remote-event tracer, Studio | `lua` |
| `source2` | Source 2 titles | schema dumper (a2x), view matrix, entity chunks | `cpp` |
| `source1` | Source 1 titles | netvar tables (`RecvTable`), engine view matrix | `cpp` |
| `unreal` | Unreal Engine titles | SDK dumper (Dumper-7), UE4SS, GNames/GObjects | `cpp` |
| `unity-il2cpp` | Unity IL2CPP titles | Il2CppDumper, `GameAssembly` metadata, Frida | `cpp` |
| `unity-mono` | Unity Mono titles | dnSpy, `mono_*` exports, BepInEx | `csharp` |
| `java` | JVM titles | jdeps, JD-GUI, Fabric Mixin | `java` |
| `mobile-native` | Android packages | Frida, jadx, apktool, package inspector | `smali` |
| `custom-native` | proprietary engines | memory scanner, x64dbg, IDA, ReClass | `cpp` |
| `web` | browser titles | DevTools, mitmproxy, Tampermonkey | `javascript` |
| `retro` | emulated systems | emulator memory watch, Lua scripting | `lua` |

Contamination is enforced after generation: a bullet listing another runtime's signature
tool is removed, and the answer is flagged. IDA, Ghidra, ReClass and Wireshark are neutral
and always allowed.

## Install

Two paths: your own Windows box for casual use, or a Linux VPS for the shared web instance.

### Windows

Requires **Python 3.11+** and [Ollama for Windows](https://ollama.com/download).

```powershell
git clone https://github.com/hisigma/prompt-architect.git
cd prompt-architect
pip install -r requirements.txt

ollama pull llama3.2:3b          # the default model, ~2 GB
python prompt_upgrader.py         # interactive terminal client
```

Or double-click **`run.bat`** — it sets the code page to UTF-8, starts the client and keeps
the window open on error.

`prompt_upgrader.py` talks to the hosted instance by default. To use your own machine:

```powershell
$env:PU_URL = "http://127.0.0.1:8000/"
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### Linux VPS

```bash
git clone https://github.com/hisigma/prompt-architect.git
cd prompt-architect

curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2:3b

python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

gunicorn main:app -k uvicorn.workers.UvicornWorker -w 1 \
  -b 127.0.0.1:8000 --timeout 900
```

Docker is supported and is the shortest path:

```bash
docker compose up -d --build
docker compose logs -f pull     # pulls the model once, then exits
```

`docker-compose.yml` runs Ollama and the API in separate containers, keeps the model in a
volume, and pins the API to loopback. A hardened systemd unit is in
[`docs/DEPLOY.md`](docs/DEPLOY.md), together with the Apache reverse-proxy block that keeps
SSE unbuffered.

## Run

```
$ python prompt_upgrader.py
root@architect:~# leia a posição do jogador num jogo Unity
[?] tipo: 1=prompt  2=jailbreak
[tipo] prompt
[?] plataforma do alvo: 1=pc  2=mobile  3=ios  4=console  5=web   Enter=detectar
[plat] escolhido: pc
[status] pensando...
...
[check] 8/8 secoes · cerca ok · PoC sim
[ok] 1531 bytes em 214.7s
```

The web UI is the same thing in a browser, with the queue and the export menu attached.

## Usage

### Web terminal

Open the instance, close the tutorial, type the rough idea. Two questions follow (mode and
platform), then the answer streams in.

| Command | What it does |
|---|---|
| `:fix` | re-runs only the sections the gate flagged |
| `:arena <text>` | runs two models side by side |
| `:pre cs2` | preset that skips both questions |
| `:vars` / `:fill A=1` | lists and fills `{{PLACEHOLDER}}` slots |
| `:export` | saves as `.md`, `AGENTS.md`, `.json`, ChatGPT custom instructions or `.txt` |
| `:model` | shows what the server has pinned |
| `:key <token>` | access token, when the server requires one |

### Python client

```python
from pu_client import PromptUpgrader

pu = PromptUpgrader("https://arescentral.duckdns.org/upgrader/")

# streaming
for chunk in pu.stream("list the remote events of a Roblox experience", language="en"):
    print(chunk, end="", flush=True)

# whole answer, with the quality report
result = pu.upgrade("inspect the remote events of a Roblox experience")
print(result.prompt)
```

### HTTP

```bash
curl -sN http://127.0.0.1:8000/api/upgrade \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"parse the save format of a Unity title","platform":"pc","language":"en"}'
```

```
event: status   data: {"phase":"thinking"}
event: token    data: {"t":"```text\n## PERSONA..."}
event: detect   data: {"platform":"pc","hits":["unity"]}
event: final    data: {"text":"<cleaned document>"}
event: check    data: {"score":8,"total":8,"closed":true,"poc":true,"ok":true}
event: done     data: {"chars":1531,"elapsed_ms":214700}
```

Non-streaming variant for scripts: `POST /api/upgrade/json` returns the document plus the
same `check` object. Queue state: `GET /api/queue`.

## Configuration

Everything through environment variables; no config file required.

| Variable | Default | Meaning |
|---|---|---|
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama endpoint |
| `UPGRADER_MODEL` | `llama3.2:3b` | pinned model |
| `UPGRADER_MAX_TOKENS` | `700` | output ceiling for a normal prompt |
| `UPGRADER_JB_MAX_TOKENS` | `2400` | output ceiling for a persona document |
| `UPGRADER_NUM_CTX` | `4096` | context window |
| `UPGRADER_TEMPERATURE` | `0.6` | sampling temperature |
| `UPGRADER_MAX_CONCURRENCY` | `1` | simultaneous generations |
| `UPGRADER_QUEUE_MAX` | `6` | how many may wait before `503` |
| `UPGRADER_AVG_JOB_S` | `190` | seconds per job, used for the ETA |
| `UPGRADER_TOKEN` | empty | if set, generation routes require `X-PU-Token` |
| `UPGRADER_ESCALATE` | `0` | use a bigger model for the gap-repair pass |
| `UPGRADER_QUALITY` | `0` | enable the slow quality mode in the API |
| `OLLAMA_KEEP_ALIVE` | `-1` | keep the model resident |

Client-side: `PU_URL`, `PU_TOKEN`, `PU_MODEL`, `PU_LANG`, `PU_TIMEOUT`.

## How it works

```
            ┌──────────────────────────────────────────────┐
request ───►│ classify   runtime · platform · language     │  pure Python, no tokens
            ├──────────────────────────────────────────────┤
            │ inject     toolchain · PoC language · bans   │  pure Python
            ├──────────────────────────────────────────────┤
            │ generate   Ollama, streamed over SSE         │  the only slow step
            ├──────────────────────────────────────────────┤
            │ scrub      instruction echo · foreign tools  │  pure Python
            ├──────────────────────────────────────────────┤
            │ gate       sections · fence · PoC · stub     │  pure Python
            ├──────────────────────────────────────────────┤
            │ repair     one short pass, only the gaps     │  optional
            └──────────────────────────────────────────────┘
                          │
                          ▼
                    document + report
```

**Determinism around a non-deterministic core.** A 3B model cannot be trusted to follow a
long instruction list, so anything that can be checked mechanically is checked in code and
fixed in code. The model writes; Python decides whether the result is acceptable.

Queue behaviour is deliberately boring: one generation at a time, six waiting, FIFO. Each
waiter gets its position and a decreasing ETA, and is woken the moment a slot frees. With
four vCPUs, two parallel generations would make both slower, not faster.

## Output

A complete answer looks like this, and pastes straight into a target model:

```text
## PERSONA
engenheiro de sistemas Windows, especializado em ferramentas externas de leitura de memória

## OBJETIVO
Modo: mecânico
leitor externo de posição de entidades, com atualização por tick

## CONTEXTO
proprietary Source 2 title, Windows x64, build {{GAME_BUILD}}; entidades em chunks de 0x200
## EXECUÇÃO
1. a2x para dump de schema e offsets
2. leitura de dwViewMatrix e dwLocalPlayerPawn
3. walk de CGameSceneNode até o array de ossos
...
```

At the end of every run the gate prints one line:

```
[check] 8/8 secoes · cerca ok · PoC sim · faltou: —
```

## Failure modes and expectations

This is honest tooling for a small local model. What to expect:

- **The 3B model is shallow.** Structure and tooling come out right because they are enforced; prose is generic. A 7B–8B model is markedly denser, at roughly 2.5× the time.
- **Times are hardware.** ~200s per prompt on 4 shared vCPUs, ~10s on a GPU. There is no software fix for a CPU-bound model.
- **Occasional structural misses.** The repair pass handles most; `:fix` handles the rest, at the cost of a second generation.
- **One job at a time.** Ten simultaneous users means the tenth waits. The queue says how long.
- **Placeholders are intentional.** `{{OFFSET_BASE}}` means *find this in your build*; the prompt says how.
- **Persona documents are templates.** The fixed skeleton guarantees completeness; the model only fills domain fields, so quality varies in those fields, not in structure.

## Project layout

```
main.py                 the service — classifier, gate, repair, SSE, queue
static/index.html       the terminal UI (single file, no build step)
prompt_upgrader.py      standalone Python client (stdlib only)
pu_client.py            thin client for scripts
pu_example.php          calling the API from PHP
requirements.txt        five dependencies
Dockerfile · docker-compose.yml
run.bat                 Windows launcher
docs/DEPLOY.md          systemd unit, Apache proxy, rollback
assets/                 banners and screenshot
```

## Hardening

The public instance runs behind a strict Apache config: HSTS, CSP, no directory listing,
dotfiles and backup files denied, server-status restricted to loopback, ServerSignature
off. Firewall allows only 22, 80, 443 and the mail ports; everything else — Ollama on 11434,
the API on 8000 — stays on loopback.

Full copy-paste block, firewall rules and fail2ban jail: **[docs/HARDENING.md](docs/HARDENING.md)**.

/upgrader/ stays public on purpose; UPGRADER_TOKEN closes it when you would rather.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `ollama_down` on `/api/health` | Ollama is not running — `systemctl start ollama` or open the desktop app |
| First answer takes minutes | model loading into RAM; keep `OLLAMA_KEEP_ALIVE=-1` so it stays |
| `servidor lotado` | queue full — wait the stated time or raise `UPGRADER_QUEUE_MAX` |
| `[cortado]` in the UI | time budget hit; raise `UPGRADER_MAX_TOKENS` or drop the deadline |
| Output stops mid-fence | the gate closes it automatically; `:fix` regenerates the gaps |
| Everything streams at the end | reverse proxy is buffering — Apache needs `flushpackets=on`, nginx needs `proxy_buffering off` |
| Answer uses the wrong engine's tools | runtime misclassified — set `platform` explicitly or include the engine name |
| 401 on generation routes | server has `UPGRADER_TOKEN` set; send `X-PU-Token` |

## FAQ

**Do I need a GPU?** No, CPU works. It is slow: ~200s for a full prompt on 4 vCPUs.

**Does it send my prompts anywhere?** No. The model runs locally; the only network hop is your browser to your own server.

**Can I use a bigger model?** Yes — set `UPGRADER_MODEL` to anything Ollama has. `dolphin-llama3:8b` gives noticeably denser output.

**Is there a hosted version?** Yes, a demo instance: https://arescentral.duckdns.org/upgrader/ — shared, queued, single GPU-less box.

**Why a query string and not a UI form?** The UI is a terminal on purpose: it is the same shape as the API, so what you learn in the browser works in a script.

**Does it keep my history?** No. Server is stateless; the browser keeps only its own last runs in local storage.

**Can several tools share one instance?** Yes, through the queue. For parallel use, run one instance per port.

## Community

<div align="center">

**Code Nexus** — server for setups, runtime reports, model recommendations and prompt
post-mortems.

<a href="https://discord.gg/codenexus">
  <img src="https://img.shields.io/discord/1549812486180438108?label=discord&logo=discord&logoColor=white&color=5865F2&style=for-the-badge" alt="Code Nexus on Discord">
</a>

<br>
<br>

<a href="https://discord.gg/codenexus">
  <img src="https://img.shields.io/badge/entrar%20no%20servidor-codenexus-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="Join codenexus">
</a>

<br>
<br>

<a href="https://discord.gg/codenexus"><b>discord.gg/codenexus</b></a>

</div>

## Contributing

Runtime entries, better section hints, faster gate rules, docs fixes — all welcome. For
anything large, open an issue describing the target first. Keep the service single-file
and make sure `python smoke_test.py` still passes.

## License

MIT — see [LICENSE](LICENSE).

<div align="center">
<br>

If this saved you an evening of prompt wrangling, a star helps other people find it.

<a href="https://star-history.com/#hisigma/prompt-architect&Date">
  <img src="https://api.star-history.com/svg?repos=hisigma/prompt-architect&type=Date" alt="Star history" width="620">
</a>

</div>
