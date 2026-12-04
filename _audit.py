import pathlib
import re
import subprocess

GIT = r"D:\Git\cmd\git.exe"
raiz = pathlib.Path(r"D:\gh\prompt-architect")

arquivos = subprocess.run([GIT, "ls-files"], cwd=raiz, capture_output=True, text=True,
                          encoding="utf-8").stdout.split()

padroes = {
    "IP publico da VPS": r"\b13\.140\.\d+\.\d+\b",
    "qualquer IPv4": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    "nome pessoal": r"Malvad",
    "senha usada": r"aries",
    "usuario do Windows": r"Users[\\/][A-Za-z]",
    "caminho C:": r"[A-Z]:\\\\?Users|C:/Users",
    "caminho de deploy": r"/opt/prompt-upgrader|/var/www",
    "chave ssh": r"ssh-(rsa|ed25519|dss)",
    "token/segredo": r"(?i)(api[_-]?key|secret|token)\s*[=:]\s*['\"][A-Za-z0-9_\-]{12,}",
    "email pessoal": r"[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "duckdns": r"arescentral\.duckdns\.org",
    "discord": r"discord\.gg/\w+",
}

print(f"arquivos verificados: {len(arquivos)}\n")
for rotulo, pat in padroes.items():
    achados = []
    for rel in arquivos:
        f = raiz / rel
        dados = f.read_bytes()
        if f.suffix.lower() in {".png", ".jpg"}:
            texto = "".join(chr(b) if 32 <= b < 127 else " " for b in dados)
        else:
            texto = dados.decode("utf-8", "ignore")
        for m in re.finditer(pat, texto):
            achados.append(f"{rel}: {m.group(0)[:46]}")
    print(f"{rotulo:24} {len(achados):3d}")
    for a in achados[:6]:
        print("   ", a)
