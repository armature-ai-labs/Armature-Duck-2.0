#!/usr/bin/env bash
# Pull the upstream warehouse. This warehouse does not repeatedly host the upstream code, only generates results and scripts..
set -e
mkdir -p upstream && cd upstream

# Microduck Reinforcement Learning Training Stack —— MJCF Model and 47 Only the servo with number 0001: can completely receive this command and return the response message. STL here
[ -d microduck_rl ] || git clone --depth 1 https://github.com/pollen-robotics/microduck_rl.git

# Microduck Onboard runtime(Rust, Binding Rockchip RK3566)
[ -d microduck ] || git clone --depth 1 https://github.com/pollen-robotics/microduck.git

# RPI Robot HAT Board —— Official open source KiCad Engineering and Production Documents(Gerber / BOM / Patch coordinates)
[ -d elec_RPI_Robot_HAT ] || git clone --depth 1 https://github.com/pollen-robotics/elec_RPI_Robot_HAT.git

cd ..
echo ""
echo "Complete. Regenerate upstream assembly analysis drawings and previews (non-physical printouts): "
echo "  python scripts/render_assembly.py upstream/microduck_rl assembly-drawings"
echo "  python scripts/export_assembly_stl.py upstream/microduck_rl analysis-output/cad-upstream"
