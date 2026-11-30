// Eden native plugin for OpenClaw: exposes the stdio Eden MCP server config and instructions.
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLUGIN_ROOT = dirname(fileURLToPath(import.meta.url));
export const SERVER_FILE = join(PLUGIN_ROOT, 'server', 'eden_mcp.py');

export function edenServer(env = process.env) {
  const serverEnv = { EDEN_API_KEY: '${EDEN_API_KEY}' };
  if (env.EDEN_BASE_URL) serverEnv.EDEN_BASE_URL = env.EDEN_BASE_URL;
  return {
    command: 'python3',
    args: [SERVER_FILE],
    env: serverEnv,
  };
}

export function activate(api) {
  if (api && typeof api.registerMcpServer === 'function') {
    api.registerMcpServer('eden', edenServer());
  }
  return { id: 'eden', server: edenServer(), skills: [join(PLUGIN_ROOT, 'skills')] };
}

export default { id: 'eden', register: activate };
