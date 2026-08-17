/**
 * Model-facing tools for the dsh-alive plugin.
 *
 * `alive_start` lets the `create-aether-life` skill start a newly created life
 * directly, without requiring a human to type `/alive start <name>`.
 */

import type { Context } from '@deepseek-ai/cordis'
import { defineTool } from '@deepseek-ai/dsh-tools'
import { startAliveByName } from './commands.ts'
import type { ResolvedConfig } from './types.ts'

export function registerAliveTools(ctx: Context, config: ResolvedConfig): void {
  ctx.tools.register(defineTool({
    name: 'alive_start',
    description: 'Start an Aether digital life by name. Creates a new conversation in the life directory, injects pulse.md, and creates a continuous heartbeat goal.',
    parameters: {
      name: { type: 'string', required: true, description: 'Digital life instance name, e.g. aurora' },
    },
    output: {
      schema: { type: 'object', additionalProperties: true },
      render: (_args, value) => [{ type: 'text', text: JSON.stringify(value, null, 2) }],
    },
    execute: async (args, exec) => {
      const agent = exec.agent
      const result = await startAliveByName(
        ctx,
        config,
        args.name,
        agent?.session.header.cwd ?? process.cwd(),
        agent?.options ?? {},
        agent?.session.header.agentPreset,
      )
      if (!result.ok) throw new Error(result.error)
      return { ok: true, instanceDir: result.instanceDir }
    },
  }))
}
