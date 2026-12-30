#!/bin/zsh
set -eu
cd "${0:A:h}"
url='http://127.0.0.1:8517'
if curl -fsS --max-time 2 "$url/_stcore/health" >/dev/null 2>&1; then
    open "$url"
    exit
fi
if [[ ! -x .venv/bin/python ]]; then
    echo "请先按照 README_ZH.md 安装项目依赖。"
    exit 1
fi
echo "正在启动 MacroLens。按 Control+C 停止本机服务。"
(
    for attempt in {1..40}; do
        if curl -fsS --max-time 1 "$url/_stcore/health" >/dev/null 2>&1; then
            open "$url"
            exit
        fi
        sleep 0.5
    done
) &
exec .venv/bin/python -m streamlit run app.py --server.address=127.0.0.1 --server.port=8517
