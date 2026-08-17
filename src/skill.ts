/**
 * Bundled `create-aether-life` skill provider.
 *
 * This makes the plugin self-contained: the skill, its references, scripts, and
 * assets ship inside the npm package and are exposed through `ctx.skills`.
 */

import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import type { Context } from '@deepseek-ai/cordis'
import {
  BUNDLED_SKILL_RANK,
  type SkillCandidate,
  type SkillDefinition,
  type SkillProvider,
} from '@deepseek-ai/dsh-skill'

const PROVIDER_NAME = 'dsh-alive'
const SKILL_NAME = 'create-aether-life'
const SKILL_DIR_URL = new URL('../skills/create-aether-life/', import.meta.url)
const SKILL_BODY_URL = new URL('../skills/create-aether-life/SKILL.md', import.meta.url)
const RESOURCE_BASE = {
  kind: 'directory',
  path: fileURLToPath(SKILL_DIR_URL),
} as const

const DESCRIPTION = 'Create a new Aether digital-life instance under the six-layer architecture, scaffold digital-life/NAME, write 01_heartbeat/pulse.md, and prepare a new conversation where the dsh-alive plugin will continuously execute the heartbeat as a goal. Use when the user asks to create a digital life, create Aurora, or start a new Aether life.'

const CANDIDATE: SkillCandidate = {
  name: SKILL_NAME,
  description: DESCRIPTION,
  invocation: { modelInvocable: true, userInvocable: true },
  provider: PROVIDER_NAME,
  source: 'bundled',
  resourceBase: RESOURCE_BASE,
  rank: BUNDLED_SKILL_RANK,
  locator: SKILL_BODY_URL,
}

const provider: SkillProvider = {
  name: PROVIDER_NAME,
  list: () => Promise.resolve([CANDIDATE]),
  async get(_candidate): Promise<SkillDefinition> {
    return {
      name: CANDIDATE.name,
      description: CANDIDATE.description,
      invocation: CANDIDATE.invocation,
      provider: CANDIDATE.provider,
      source: CANDIDATE.source,
      resourceBase: RESOURCE_BASE,
      content: await readFile(SKILL_BODY_URL, 'utf8'),
    }
  },
}

/** Register the bundled skill provider on `ctx.skills`. */
export function registerCreateAetherLifeSkill(ctx: Context): void {
  ctx.skills.registerProvider(() => provider)
}
