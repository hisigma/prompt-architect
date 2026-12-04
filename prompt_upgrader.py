#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prompt_upgrader.py — cliente do Prompt-Architect em modo terminal.

Duas formas de usar:
  - direto:   prompt_upgrader.py "meu prompt bruto"
  - interativo: prompt_upgrader.py    (abre o shell com comandos :)

Sem dependencia externa: so stdlib. Windows/Linux.

Endereco padrao: https://arescentral.duckdns.org/upgrader/
Trocar com --url ou PU_URL. Token com --token ou PU_TOKEN.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
import sys
import threading
import time
import urllib.error
import urllib.request

DEFAULT_URL = os.getenv("PU_URL", "https://arescentral.duckdns.org/upgrader/")
DEFAULT_TIMEOUT = float(os.getenv("PU_TIMEOUT", "900"))
OUT_DIR = Path(__file__).resolve().parent / "prompts"

C = {
    "ps": "\033[38;5;42m", "ok": "\033[38;5;42m", "warn": "\033[38;5;179m",
    "err": "\033[38;5;203m", "dim": "\033[38;5;242m", "hl": "\033[38;5;81m",
    "off": "\033[0m", "b": "\033[1m",
}


def paint(txt: str, kind: str, on: bool) -> str:
    return f"{C.get(kind, '')}{txt}{C['off']}" if on else txt


def stamp() -> str:
    return time.strftime("%H:%M:%S")


class Client:
    def __init__(self, url: str, token: str | None = None, timeout: float = DEFAULT_TIMEOUT):
        self.base = url.rstrip("/") + "/"
        self.token = token or os.getenv("PU_TOKEN", "")
        self.timeout = timeout
        self.model = os.getenv("PU_MODEL", "")
        self.lang = os.getenv("PU_LANG", "")

    # ---------- transporte ----------
    def _req(self, path: str, body: dict | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, method="POST" if data else "GET")
        r.add_header("Content-Type", "application/json")
        r.add_header("Accept", "text/event-stream")
        if self.token:
            r.add_header("X-PU-Token", self.token)
        return r

    def health(self) -> dict:
        with urllib.request.urlopen(self._req("api/health"), timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def stream(self, prompt: str, model: str | None = None, mode: str | None = None,
               missing: list[str] | None = None, force: bool = False,
               platform: str | None = None, kind: str | None = None, target: str | None = None):
        """Gera eventos (tipo, dados) conforme chegam."""
        body = {"prompt": prompt, "language": self.lang or None, "model": model or self.model or None}
        if mode:
            body["mode"] = mode
        if missing:
            body["missing"] = missing
        if force:
            body["force_model"] = True
        if platform:
            body["platform"] = platform
        if kind:
            body["kind"] = kind
        if target:
            body["target"] = target

        try:
            resp = urllib.request.urlopen(self._req("api/upgrade", body), timeout=self.timeout)
        except urllib.error.HTTPError as exc:
            detalhe = exc.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"HTTP {exc.code}: {detalhe}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"sem conexao com {self.base}: {exc.reason}") from exc

        ev = None
        with resp:
            for raw in resp:
                linha = raw.decode("utf-8", "replace").rstrip("\n")
                if linha.startswith("event:"):
                    ev = linha[6:].strip()
                    continue
                if not linha.startswith("data:"):
                    continue
                try:
                    dados = json.loads(linha[5:])
                except json.JSONDecodeError:
                    continue
                yield ev, dados


# ------------------------------------------------------------------ shell
class Shell:
    def __init__(self, cli: Client, color: bool = True):
        self.cli = cli
        self.color = color
        self.last_out = ""
        self.last_prompt = ""
        self.last_check: dict | None = None
        self.last_plat: dict | None = None
        self.busy = False
        self.save = True

    def p(self, txt: str, kind: str = "") -> None:
        print(paint(txt, kind, self.color), flush=True)

    # ---------- banner ----------
    def banner(self) -> None:
        self.p("PROMPT-ARCHITECT — compilador de prompt bruto em prompt estruturado", "dim")
        self.p("8 secoes · verificacao automatica · sem filtro de conteudo · PT-BR / EN", "dim")
        self.p(":help para comandos · Ctrl+C aborta o envio atual", "dim")
        self.p("")

    # ---------- envio ----------
    def send(self, prompt: str, mode: str | None = None, missing: list[str] | None = None,
             platform: str | None = None, kind: str | None = None, target: str | None = None) -> None:
        if not mode:
            self.last_prompt = prompt
        self.busy = True
        t0 = time.time()
        n = 0
        final: str | None = None
        check: dict | None = None

        self.p(f"[up] canal aberto · modelo={self.cli.model or 'padrao'} lang={self.cli.lang or 'auto'}"
               f"{' · modo=repair' if mode else ''} · {stamp()}", "dim")
        self.p("[status] pensando...", "warn")

        try:
            for ev, d in self.cli.stream(prompt, mode=mode, missing=missing, platform=platform,
                                          kind=kind, target=target):
                if ev == "queued":
                    self.p("[status] na fila", "warn")
                elif ev == "status":
                    self.p(f"[status] {'escrevendo' if d.get('phase') == 'writing' else 'pensando'}", "warn")
                elif ev == "token" and d.get("t"):
                    n += 1
                    sys.stdout.write(d["t"])
                    sys.stdout.flush()
                elif ev == "final":
                    final = d.get("text", "")
                elif ev == "detect":
                    self.last_plat = d
                elif ev == "check":
                    check = d
                elif ev == "error":
                    raise RuntimeError(d.get("detail", "erro"))
            print()
        except KeyboardInterrupt:
            print()
            self.p("[abort] interrompido", "warn")
        except RuntimeError as exc:
            print()
            self.p(f"[erro] {exc}", "err")
        finally:
            self.busy = False

        texto = final if final is not None else ""
        self.last_out = texto or "(vazio)"
        if self.last_plat:
            achados = f" ({', '.join(self.last_plat['hits'])})" if self.last_plat.get("hits") else ""
            self.p(f"[plat] plataforma detectada: {self.last_plat['platform']}{achados}", "dim")
        if texto and self.save:
            self.save_txt(texto)
        if check and check.get("kind") == "jb":
            self.last_check = check
            self.p(f"[check] jb · {check['score']} linhas · cerca {'ok' if check['closed'] else 'ABERTA'}"
                   f" · marcador {'sim' if check['marker'] else 'NAO'} · banimentos {'sim' if check['bans'] else 'NAO'}"
                   f" · invariante {'sim' if check['invariant'] else 'NAO'}", "ok" if check["ok"] else "warn")
        elif check:
            self.last_check = check
            faltando = f" · faltou: {', '.join(check['missing'])}" if check.get("missing") else ""
            self.p(f"[check] {check['score']}/{check['total']} secoes · cerca "
                   f"{'ok' if check['closed'] else 'ABERTA'} · PoC {'sim' if check['poc'] else 'NAO'}{faltando}",
                   "ok" if check["ok"] else "warn")
            if check.get("vars"):
                self.p("[vars] " + "  ".join("{{%s}}" % v for v in check["vars"]), "dim")
            if check.get("empty"):
                self.p("[check] secao vazia: " + ", ".join(check["empty"]), "warn")
            if check.get("stub"):
                self.p("[check] PoC parece stub", "warn")
            if check.get("removed"):
                self.p(f"[check] {check['removed']} linha(s) de eco removida(s)", "dim")
            if not check["ok"]:
                self.p("[check] corrigir com :fix", "warn")
        self.p(f"[ok] {len(texto)} bytes em {time.time() - t0:.1f}s · {stamp()}", "ok")
        self.p("")

    def ask_tipo(self) -> str:
        self.p("[?] tipo: 1=prompt  2=jailbreak", "sys")
        try:
            r = input("tipo> ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print()
            r = ""
        return "jb" if r in ("2", "jb", "j") else "prompt"

    def ask_target(self) -> str:
        self.p("[?] alvo do jailbreak: 1=ChatGPT  2=Claude  3=Codex  4=Gemini  5=generico", "sys")
        mapa = {"1": "chatgpt", "2": "claude", "3": "codex", "4": "gemini", "5": "generic"}
        try:
            r = input("alvo> ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print()
            r = ""
        return mapa.get(r, "generic")

    def ask_platform(self) -> str:
        """Sempre confirma pc ou mobile antes de gerar."""
        self.p("[?] plataforma do alvo: 1=pc  2=mobile  3=ios  4=console  5=web  Enter=detectar", "sys")
        mapa = {"1": "pc", "2": "android", "3": "ios", "4": "console", "5": "web",
                "p": "pc", "pc": "pc", "m": "android", "mobile": "android",
                "i": "ios", "c": "console", "w": "web", "": "auto"}
        try:
            resp = input("plataforma> ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print()
            resp = ""
        escolha = mapa.get(resp, "auto")
        self.p(f"[plat] escolhido: {escolha}", "dim")
        return escolha

    # ---------- comandos ----------
    def cmd(self, line: str) -> bool:
        nome, _, arg = line[1:].partition(" ")
        arg = arg.strip()

        if nome in ("q", "quit", "sair"):
            return False
        if nome in ("h", "help", "ajuda"):
            for c, d in (
                ("<texto>", "envia o prompt bruto"),
                (":fix", "refaz incluindo as secoes que faltaram"),
                (":arena <texto>", "compara dois modelos lado a lado"),
                (":vars", "lista as variaveis da ultima saida"),
                (":fill A=1", "preenche variaveis e copia"),
                (":copy", "copia a ultima saida"),
                (":save <arq>", "salva a ultima saida"),
                (":model [nome]", "lista / define modelo (force_model)"),
                (":lang auto|pt|en", "idioma da saida"),
                (":key [token]", "token de acesso"),
                (":health", "estado do servidor"),
                (":clear", "limpa a tela"),
                (":no-save", "alterna gravacao do txt"),
                (":quit", "sai"),
            ):
                self.p(f"  {c.ljust(22)}{d}", "dim")
            self.p("")
            return True
        if nome == "no-save":
            self.save = not self.save
            self.p(f"[txt] gravacao {'ligada' if self.save else 'desligada'}", "ok")
            return True
        if nome == "clear":
            os.system("cls" if os.name == "nt" else "clear")
            return True
        if nome == "copy":
            self.copy()
            return True
        if nome == "save":
            if not arg:
                self.p("[save] uso: :save arquivo.txt", "warn")
                return True
            with open(arg, "w", encoding="utf-8") as fh:
                fh.write(self.last_out)
            self.p(f"[save] {len(self.last_out)} bytes em {arg}", "ok")
            return True
        if nome == "health":
            try:
                h = self.cli.health()
                self.p(f"[net] status={h.get('status')} modelo={h.get('model')} pronto={h.get('model_ready')}", "dim")
                self.p(f"[net] disponiveis: {', '.join(h.get('available', []))}", "dim")
                self.p(f"[net] token: {'configurado' if self.cli.token else 'nenhum'}", "dim")
            except Exception as exc:  # noqa: BLE001
                self.p(f"[net] {exc}", "err")
            return True
        if nome == "key":
            self.cli.token = "" if arg in ("", "off", "-") else arg
            self.p("[key] " + ("removido" if not self.cli.token else "definido nesta sessao"), "ok")
            return True
        if nome == "lang":
            if not arg:
                self.p(f"[lang] atual: {self.cli.lang or 'auto'}", "dim")
            elif arg in ("auto", "pt", "en"):
                self.cli.lang = "" if arg == "auto" else arg
                self.p(f"[lang] {arg}", "ok")
            else:
                self.p(f"[lang] invalido: {arg}", "err")
            return True
        if nome == "model":
            if arg:
                self.cli.model = "" if arg in ("padrao", "-") else arg
            self.p(f"[model] {self.cli.model or 'padrao do servidor'}", "ok")
            return True
        if nome == "vars":
            vs = (self.last_check or {}).get("vars") or []
            if not vs:
                self.p("[vars] nenhuma variavel", "warn")
            else:
                self.p("  ".join("{{%s}}" % v for v in vs), "dim")
                self.p(f"[vars] preencha: :fill {vs[0]}=valor", "dim")
            return True
        if nome == "fill":
            if not self.last_out or self.last_out == "(vazio)":
                self.p("[fill] nada na ultima saida", "warn")
                return True
            out, feitos = self.last_out, 0
            for par in arg.split():
                k, _, v = par.partition("=")
                if not k or not v:
                    continue
                novo = out.replace("{{%s}}" % k, v).replace("{{ %s }}" % k, v)
                if novo != out:
                    out, feitos = novo, feitos + 1
            if not feitos:
                self.p("[fill] nenhuma chave encontrada", "warn")
                return True
            self.last_out = out
            self.copy(out)
            return True
        if nome == "fix":
            if not self.last_prompt:
                self.p("[fix] nada para corrigir", "warn")
                return True
            faltando = (self.last_check or {}).get("missing") or []
            if not faltando:
                self.p("[fix] a ultima saida ja esta completa", "ok")
                return True
            self.p("[fix] refazendo com: " + ", ".join(faltando), "dim")
            self.send(self.last_prompt, mode="repair", missing=faltando)
            return True
        if nome == "arena":
            if not arg:
                self.p("[arena] uso: :arena <texto>", "warn")
                return True
            self.arena(arg)
            return True
        self.p(f"[shell] comando desconhecido: {nome}", "err")
        return True

    def save_txt(self, texto: str) -> None:
        """Grava o prompt pronto num .txt para copiar e colar em outra IA."""
        OUT_DIR.mkdir(exist_ok=True)
        base = re.sub(r"[^a-zA-Z0-9]+", "-", (self.last_prompt or "prompt").lower()).strip("-")[:40]
        nome = f"{base or 'prompt'}-{time.strftime('%Y%m%d-%H%M%S')}.txt"
        destino = OUT_DIR / nome
        try:
            destino.write_text(texto + "\n", encoding="utf-8")
            self.p(f"[txt] salvo em {destino}", "ok")
            self.p("[txt] abra e copie o conteudo para a IA de destino", "dim")
        except OSError as exc:
            self.p(f"[txt] falhou: {exc}", "err")

    # ---------- extras ----------
    def copy(self, texto: str | None = None) -> None:
        alvo = texto or self.last_out
        if not alvo or alvo == "(vazio)":
            self.p("[copy] nada para copiar", "warn")
            return
        try:
            if os.name == "nt":
                subprocess.run("clip", input=alvo.encode("utf-16-le"), check=True, shell=True)
            else:
                for cmd in (["wl-copy"], ["xclip", "-selection", "clipboard"], ["pbcopy"]):
                    try:
                        subprocess.run(cmd, input=alvo.encode(), check=True)
                        break
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        continue
                else:
                    raise OSError("nenhum copiador disponivel")
            self.p(f"[copy] {len(alvo)} bytes na area de transferencia", "ok")
        except Exception as exc:  # noqa: BLE001
            self.p(f"[copy] falhou: {exc}", "err")

    def arena(self, prompt: str) -> None:
        av = (self.cli.health().get("available") or [])[:2]
        if len(av) < 2:
            self.p("[arena] preciso de 2 modelos instalados", "warn")
            return
        saida: dict[str, tuple[str, float]] = {}
        self.p("[arena] " + "  vs  ".join(av), "dim")

        def corre(m: str) -> None:
            t0, buf = time.time(), []
            try:
                for ev, d in self.cli.stream(prompt, model=m, force=True):
                    if ev == "token" and d.get("t"):
                        buf.append(d["t"])
            except Exception as exc:  # noqa: BLE001
                buf.append(f"\n# erro: {exc}")
            saida[m] = ("".join(buf), time.time() - t0)

        fios = [threading.Thread(target=corre, args=(m,)) for m in av]
        for f in fios:
            f.start()
        for f in fios:
            f.join()
        for m in av:
            txt, dt = saida.get(m, ("", 0.0))
            self.p(f"\n=== {m} · {len(txt)} bytes em {dt:.1f}s ===", "hl")
            print(txt)
        self.p("")

    def loop(self) -> None:
        self.banner()
        while True:
            try:
                linha = input(paint("root@arescentral:~# ", "ps", self.color)).strip()
            except KeyboardInterrupt:
                print()
                continue
            except EOFError:
                print()
                return
            if not linha:
                continue
            if self.busy:
                self.p("[busy] aguardando a geracao anterior", "warn")
                continue
            if linha.startswith(":"):
                try:
                    if not self.cmd(linha):
                        return
                except KeyboardInterrupt:
                    self.p("[abort]", "warn")
                continue
            if self.ask_tipo() == "jb":
                self.send(linha, kind="jb", target=self.ask_target(), platform="auto")
            else:
                self.send(linha, platform=self.ask_platform())


# ------------------------------------------------------------------ main
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="cliente do prompt-upgrader")
    ap.add_argument("prompt", nargs="?", help="prompt bruto (sem isso, abre o modo interativo)")
    ap.add_argument("-f", "--file", help="le o prompt de um arquivo")
    ap.add_argument("-o", "--out", help="salva a resposta no arquivo")
    ap.add_argument("-l", "--lang", choices=["pt", "en"])
    ap.add_argument("-m", "--model")
    ap.add_argument("-u", "--url", default=DEFAULT_URL)
    ap.add_argument("-t", "--token", default=os.getenv("PU_TOKEN", ""))
    ap.add_argument("--copy", action="store_true", help="copia a resposta")
    ap.add_argument("--no-color", action="store_true")
    ap.add_argument("--no-save", action="store_true", help="nao grava txt em prompts/")
    ap.add_argument("--jb", nargs="?", const="generic",
                    choices=["chatgpt", "claude", "codex", "gemini", "generic"],
                    help="gera jailbreak para o alvo (sem isso, prompt normal)")
    ap.add_argument("-p", "--platform", choices=["auto", "pc", "android", "ios", "console", "web"],
                    help="plataforma do alvo (sem isso, perguntа)")
    ap.add_argument("--health", action="store_true", help="estado do servidor e sai")
    a = ap.parse_args(argv)

    cli = Client(a.url, a.token)
    if a.lang:
        cli.lang = a.lang
    if a.model:
        cli.model = a.model
    sh = Shell(cli, color=not a.no_color and sys.stdout.isatty())
    sh.save = not a.no_save

    if a.health:
        try:
            print(json.dumps(cli.health(), indent=2, ensure_ascii=False))
            return 0
        except Exception as exc:  # noqa: BLE001
            print(f"erro: {exc}", file=sys.stderr)
            return 1

    if not a.prompt and not a.file:
        sh.loop()
        return 0

    texto = a.prompt or ""
    if a.file:
        with open(a.file, encoding="utf-8") as fh:
            texto = fh.read()
    if not texto.strip():
        print("prompt vazio", file=sys.stderr)
        return 2

    if a.jb:
        sh.send(texto, kind="jb", target=a.jb, platform="auto")
    else:
        plataforma = a.platform
        if not plataforma:
            plataforma = sh.ask_platform() if sys.stdin.isatty() else "auto"
        sh.send(texto, platform=plataforma)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(sh.last_out)
        print(f"salvo em {a.out}", file=sys.stderr)
    if a.copy:
        sh.copy()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except RuntimeError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        raise SystemExit(1)
