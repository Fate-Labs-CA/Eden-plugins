// Eden plugin entry for DeepSeek Harness (dsh).
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const PLUGIN_ROOT = dirname(fileURLToPath(import.meta.url));
export const name = 'dsh-plugin-eden';
export function apply() {
  return { skillsDir: join(PLUGIN_ROOT, 'skills'), serverFile: join(PLUGIN_ROOT, 'server', 'eden_mcp.py') };
}
export default { name, apply };
