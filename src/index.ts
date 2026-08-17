/**
 * @deepseek-ai/dsh-alive
 *
 * Aether digital-life plugin for DeepSeek Harness.
 *
 * The plugin only loads by default. It exposes:
 * - `/alive create` — loads the bundled `create-aether-life` skill
 * - `/alive start <name>` — creates a new conversation in the life directory
 *   and starts the heartbeat goal
 * - `alive_start` tool — lets the skill start a life directly after creation
 *
 * It intentionally does not implement a timer, memory, behavior, social, or
 * dream logic. Those concerns live inside `pulse.md`.
 */

import type { Context } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-agent'
import type {} from '@deepseek-ai/dsh-commands'
import Schema from '@deepseek-ai/schemastery'
import { registerAliveCommands } from './commands.ts'
import { resolveConfig } from './pulse.ts'
import { registerCreateAetherLifeSkill } from './skill.ts'
import { registerAliveTools } from './tools.ts'
import type { Config as AliveConfig } from './types.ts'
import { DEFAULT_GOAL_TEXT } from './types.ts'

export const name = 'dsh-alive'
export const inject = ['skills', 'agents', 'goals', 'commands', 'tools']

export const Config: Schema<AliveConfig> = Schema.object({
  instanceDir: Schema.string(),
  instancesDir: Schema.string(),
  goalText: Schema.string().default(DEFAULT_GOAL_TEXT),
  manual: Schema.boolean().default(false),
})

export function apply(ctx: Context, config: AliveConfig): void {
  registerCreateAetherLifeSkill(ctx)
  registerAliveCommands(ctx, resolveConfig(config))
  registerAliveTools(ctx, resolveConfig(config))
}
