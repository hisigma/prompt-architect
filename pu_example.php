<?php
/**
 * Chamada da API de upgrade de dentro do site (PHP).
 *
 *   $r = pu_upgrade("melhore meu prompt sobre injecao de dll", "pt");
 *   if ($r["ok"]) { echo nl2br(htmlspecialchars($r["prompt"])); }
 *
 * Usa o endpoint de stream (SSE) e monta o texto aqui: respostas longas por
 * tras do proxy penduram no /json, o stream atravessa sempre.
 */

const PU_URL     = "https://arescentral.duckdns.org/upgrader/api/upgrade";
const PU_HEALTH  = "https://arescentral.duckdns.org/upgrader/api/health";

function pu_health(): array
{
    $ch = curl_init(PU_HEALTH);
    curl_setopt_array($ch, [CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 10]);
    $raw = curl_exec($ch);
    curl_close($ch);
    return json_decode((string) $raw, true) ?: ["status" => "offline"];
}

function pu_upgrade(string $prompt, ?string $lang = null, ?string $model = null): array
{
    $body = array_filter([
        "prompt"   => $prompt,
        "language" => $lang,
        "model"    => $model,
    ], fn($v) => $v !== null && $v !== "");

    $texto = "";
    $erro  = "";
    $meta  = [];

    $ch = curl_init(PU_URL);
    curl_setopt_array($ch, [
        CURLOPT_POST           => true,
        CURLOPT_POSTFIELDS     => json_encode($body, JSON_UNESCAPED_UNICODE),
        CURLOPT_HTTPHEADER     => ["Content-Type: application/json", "Accept: text/event-stream"],
        CURLOPT_CONNECTTIMEOUT => 15,
        CURLOPT_TIMEOUT        => 900,
        CURLOPT_WRITEFUNCTION  => function ($c, $chunk) use (&$texto, &$erro, &$meta) {
            static $buf = "";
            $buf .= $chunk;
            while (($p = strpos($buf, "\n\n")) !== false) {
                $bloco = substr($buf, 0, $p);
                $buf   = substr($buf, $p + 2);
                if (!preg_match('/^data:\s*(\{.*\})$/m', $bloco, $m)) {
                    continue;
                }
                $ev = json_decode($m[1], true);
                if (!is_array($ev)) {
                    continue;
                }
                if (isset($ev["t"])) {
                    $texto .= $ev["t"];
                } elseif (isset($ev["chars"])) {
                    $meta = $ev;
                } elseif (isset($ev["detail"])) {
                    $erro = (string) $ev["detail"];
                }
            }
            return strlen($chunk);
        },
    ]);
    $ok  = curl_exec($ch);
    $err = curl_error($ch);
    curl_close($ch);

    if ($ok === false || $texto === "") {
        return ["ok" => false, "error" => $erro ?: ($err ?: "resposta vazia")];
    }
    return [
        "ok"         => true,
        "prompt"     => $texto,
        "id"         => $meta["id"] ?? null,
        "model"      => $meta["model"] ?? null,
        "elapsed_ms" => $meta["elapsed_ms"] ?? null,
    ];
}
