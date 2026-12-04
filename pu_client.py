#!/usr/bin/env python3
"""
pu_client — cliente do PROMPT-ARCHITECT.

Usa por CLI:

    python pu_client.py "meu prompt bruto"
    python pu_client.py -f entrada.txt --lang pt -o saida.txt
    cat bruto.txt | python pu_client.py -

Usa por import (no site, em outro script, em cron):

    from pu_client import PromptUpgrader
    pu = PromptUpgrader("https://arescentral.duckdns.org/upgrader/")
    for pedaco in pu.stream("keylogger userland em c++"):
        print(pedaco, end="", flush=True)

    texto = pu.upgrade("dump de offsets do cs2")     # sem streaming
    print(texto.prompt)

URL padrao: env PU_URL. Modelo padrao: env PU_MODEL (vazio = padrao do servidor).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from typing import Iterator

import httpx

DEFAULT_URL = os.getenv("PU_URL", "https://arescentral.duckdns.org/upgrader/")
DEFAULT_TIMEOUT = float(os.getenv("PU_TIMEOUT", "900"))


class UpgraderError(RuntimeError):
    pass


@dataclass
class Result:
    id: str
    model: str
    prompt: str
    elapsed_ms: int


class PromptUpgrader:
    def __init__(
        self,
        url: str | None = None,
        *,
        model: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = 2,
    ) -> None:
        self.base = (url or DEFAULT_URL).rstrip("/") + "/"
        self.model = model or os.getenv("PU_MODEL") or None
        self.timeout = timeout
        self.retries = retries

    # ---- interno ----
    def _body(self, prompt: str, language: str | None) -> dict:
        body: dict = {"prompt": prompt}
        if language:
            body["language"] = language
        if self.model:
            body["model"] = self.model
        return body

    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=httpx.Timeout(self.timeout, connect=15.0))

    # ---- publico ----
    def health(self) -> dict:
        with self._client() as c:
            r = c.get(self.base + "api/health")
            r.raise_for_status()
            return r.json()

    def stream(self, prompt: str, language: str | None = None) -> Iterator[str]:
        """Gera os pedacos conforme chegam (SSE)."""
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                with self._client() as c:
                    with c.stream("POST", self.base + "api/upgrade", json=self._body(prompt, language)) as r:
                        if r.status_code != 200:
                            raise UpgraderError(f"HTTP {r.status_code}: {r.read().decode('utf-8', 'replace')[:300]}")
                        for line in r.iter_lines():
                            if not line.startswith("data:"):
                                continue
                            try:
                                ev = json.loads(line[5:].strip())
                            except json.JSONDecodeError:
                                continue
                            if "t" in ev:
                                yield ev["t"]
                            elif "detail" in ev and "vaga" not in ev["detail"]:
                                raise UpgraderError(ev["detail"])
                return
            except (httpx.ConnectError, httpx.ReadTimeout, UpgraderError) as exc:
                last = exc
                if attempt == self.retries:
                    break
                time.sleep(2 * (attempt + 1))
        raise UpgraderError(str(last))

    def upgrade(self, prompt: str, language: str | None = None) -> Result:
        """Sem streaming na saida, mas por dentro usa o SSE.

        O endpoint /json existe, so que respostas longas por tras de proxy
        (apache) penduram; o stream atravessa sempre. Entao coletamos aqui.
        """
        partes: list[str] = []
        rid = ""
        model = self.model or ""
        t0 = time.time()
        with self._client() as c:
            with c.stream("POST", self.base + "api/upgrade", json=self._body(prompt, language)) as r:
                if r.status_code != 200:
                    raise UpgraderError(f"HTTP {r.status_code}: {r.read().decode('utf-8', 'replace')[:300]}")
                for line in r.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    try:
                        ev = json.loads(line[5:].strip())
                    except json.JSONDecodeError:
                        continue
                    if "t" in ev:
                        partes.append(ev["t"])
                        rid = ev.get("id") or rid
                        model = ev.get("model") or model
                    elif "chars" in ev:
                        rid = ev.get("id") or rid
                        model = ev.get("model") or model
                    elif "detail" in ev and "vaga" not in ev["detail"]:
                        raise UpgraderError(ev["detail"])
        return Result(rid, model, "".join(partes), int((time.time() - t0) * 1000))


# ------------------------------------------------------------------ CLI
def _read_source(arg: str) -> str:
    if arg == "-":
        return sys.stdin.read()
    if os.path.isfile(arg):
        with open(arg, encoding="utf-8") as fh:
            return fh.read()
    return arg


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="pu_client", description="transforma um prompt bruto em prompt estruturado")
    p.add_argument("prompt", nargs="?", help="texto, caminho de arquivo, ou - para stdin")
    p.add_argument("-f", "--file", help="le o prompt de um arquivo")
    p.add_argument("-l", "--lang", choices=["pt", "en"], help="idioma da saida")
    p.add_argument("-m", "--model", help="modelo (ver: pu_client.py --models)")
    p.add_argument("-u", "--url", default=DEFAULT_URL, help=f"base da api (default: {DEFAULT_URL})")
    p.add_argument("-o", "--out", help="escreve em arquivo em vez da tela")
    p.add_argument("-q", "--quiet", action="store_true", help="sem streaming, so o resultado")
    p.add_argument("-j", "--json", action="store_true", help="saida JSON")
    p.add_argument("--models", action="store_true", help="lista modelos e sai")
    p.add_argument("--health", action="store_true", help="estado do servidor e sai")
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    a = p.parse_args(argv)

    pu = PromptUpgrader(a.url, model=a.model, timeout=a.timeout)

    if a.health:
        print(json.dumps(pu.health(), indent=2, ensure_ascii=False))
        return 0
    if a.models:
        for m in pu.health().get("available", []):
            print(m)
        return 0

    src = a.file or a.prompt
    if not src:
        p.error("informe o prompt")
    prompt = _read_source(src).strip()
    if not prompt:
        p.error("prompt vazio")

    try:
        if a.quiet or a.json:
            res = pu.upgrade(prompt, a.lang)
            if a.json:
                saida = json.dumps(res.__dict__, ensure_ascii=False, indent=2)
                print(saida if not a.out else "") 
            else:
                saida = res.prompt
        else:
            partes: list[str] = []
            for pedaco in pu.stream(prompt, a.lang):
                partes.append(pedaco)
                sys.stdout.write(pedaco)
                sys.stdout.flush()
            saida = "".join(partes)
            sys.stdout.write("\n")
    except (UpgraderError, httpx.HTTPError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1

    if a.out and saida:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(saida)
        print(f"salvo em {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
