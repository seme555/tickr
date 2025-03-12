#!/bin/bash

export PATH="/home/evizent/.local/bin:$PATH"
export SCRIPT="/home/evizent/evizent-core/evizent/scripts/$1.py"

cd /home/evizent/evizent-core
echo "$SCRIPT" > /home/evizent/run.txt
touch "$SCRIPT"
uv run evi run "$SCRIPT"

