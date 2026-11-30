// Eden for OpenCode: registers the local Eden MCP server, instructions, and skill.
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLUGIN_ROOT = dirname(fileURLToPath(import.meta.url));
export const SERVER_NAME = 'eden';
export const SERVER_FILE = join(PLUGIN_ROOT, 'server', 'eden_mcp.py');

export function edenConfig(config = {}, { root = PLUGIN_ROOT, env = process.env } = {}) {
  const environment = { EDEN_API_KEY: '{env:EDEN_API_KEY}' };
  if (env.EDEN_BASE_URL) environment.EDEN_BASE_URL = env.EDEN_BASE_URL;
  const server = {
    type: 'local',
    command: ['python3', join(root, 'server', 'eden_mcp.py')],
    enabled: true,
    environment,
  };
  const instructions = [...(config.instructions ?? [])];
  const own = join(root, 'instructions.md');
  if (!instructions.includes(own)) instructions.push(own);
  const paths = [...(config.skills?.paths ?? [])];
  const skillDir = join(root, 'skills');
  if (!paths.includes(skillDir)) paths.push(skillDir);
  return {
    ...config,
    mcp: { [SERVER_NAME]: server, ...(config.mcp ?? {}) },
    instructions,
    skills: { ...(config.skills ?? {}), paths },
  };
}

export default {
  id: 'eden',
  async server() {
    return {
      async config(cfg) {
        return edenConfig(cfg);
      },
    };
  },
};
