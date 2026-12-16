#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
bin="${EZ_BIN:-$PWD/Output/Bin/LinuxNinjaGccDebug64}"
export QT_QPA_PLATFORM=xcb
if [[ -n "${VULKAN_SDK:-}" ]]; then
  export VK_ADD_LAYER_PATH="$VULKAN_SDK/share/vulkan/explicit_layer.d${VK_ADD_LAYER_PATH:+:$VK_ADD_LAYER_PATH}"
fi
exec "$bin/ezEditor" -project "$PWD/Data/Samples/LegacyRendering" -unattended \
  -renderer Vulkan -debugdevice -editor-mcpport "${EZ_MCP_PORT:-7399}" "$@"
