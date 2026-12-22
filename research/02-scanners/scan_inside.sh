#!/usr/bin/env bash
# Deney 2: tarayıcı konteyneri içinde çalışır. Bir tarayıcı modunu tüm örneklere uygular.
# Kullanım: scan_inside.sh <mod>   (çıktılar /raw/<mod>/<ID>.{out,exit,json})
set -u
MODE="$1"
OUT="/raw/$MODE"; mkdir -p "$OUT"
for dir in /samples/*/; do
  id=$(basename "$dir")
  t0=$(date +%s.%N)
  case "$MODE" in
    picklescan)        /opt/picklescan/bin/picklescan -p "$dir" >"$OUT/$id.out" 2>&1; rc=$? ;;
    picklescan_strict) /opt/picklescan/bin/picklescan --strict -p "$dir" >"$OUT/$id.out" 2>&1; rc=$? ;;
    modelscan)         /opt/modelscan/bin/modelscan scan -p "$dir" -r json -o "$OUT/$id.json" --show-skipped >"$OUT/$id.out" 2>&1; rc=$? ;;
    modelaudit)        /opt/modelaudit/bin/modelaudit scan "$dir" --format json --no-cache --no-triage -o "$OUT/$id.json" >"$OUT/$id.out" 2>&1; rc=$? ;;
    modelaudit_strict) /opt/modelaudit/bin/modelaudit scan "$dir" --strict --format json --no-triage -o "$OUT/$id.json" >"$OUT/$id.out" 2>&1; rc=$? ;;
    modelscan_np1)     /opt/modelscan_np1/bin/modelscan scan -p "$dir" -r json -o "$OUT/$id.json" --show-skipped >"$OUT/$id.out" 2>&1; rc=$? ;;
    fickling|fickling_torch)
      # fickling tek dosya alır: dizindeki her dosya ayrı taranır; en kötü sonuç tutulur.
      rc=0; : >"$OUT/$id.out"
      while IFS= read -r -d '' f; do
        n=$(basename "$f")
        /opt/$MODE/bin/fickling --check-safety --json-output "$OUT/$id.$n.json" "$f" >>"$OUT/$id.out" 2>&1; r=$?
        echo "## $n exit=$r" >>"$OUT/$id.out"
        if [ $r -gt $rc ]; then rc=$r; fi
      done < <(find "$dir" -type f -print0 | sort -z)
      ;;
  esac
  t1=$(date +%s.%N)
  echo "$rc $(echo "$t1 - $t0" | bc 2>/dev/null || python3 -c "print($t1-$t0)")" >"$OUT/$id.exit"
done
