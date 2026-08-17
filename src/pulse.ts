/**
 * Pulse heartbeat integration.
 *
 * The plugin does not implement a timer. It reads `01_heartbeat/pulse.md` from
 * a digital-life instance, injects the pulse content into the agent context,
 * and creates a goal. The existing dsh goal-round driver then keeps executing
 * that goal without any additional scheduling from this plugin.
 */

import { readFile, readdir, stat } from 'node:fs/promises'
import path from 'node:path'
import type { Context } from '@deepseek-ai/cordis'
import type { Agent } from '@deepseek-ai/dsh-agent'
import type {} from '@deepseek-ai/dsh-goal'
import { createUserMessage } from '@deepseek-ai/dsh-llm'
import { DEFAULT_GOAL_TEXT, type Config, type ResolvedConfig } from './types.ts'

const PULSE_RELATIVE_PATH = path.join('01_heartbeat', 'pulse.md')

export function resolveConfig(config: Config): ResolvedConfig {
  return {
    instanceDir: config.instanceDir,
    instancesDir: config.instancesDir,
    goalText: config.goalText ?? DEFAULT_GOAL_TEXT,
    manual: config.manual ?? false,
  }
}

/**
 * Resolve the digital-life instance directory.
 *
 * Priority:
 * 1. Explicit `instanceDir` from plugin config.
 * 2. `.aether-instance` file in the current working directory.
 * 3. First subdirectory of `<cwd>/digital-life` containing `01_heartbeat/pulse.md`.
 * 4. `<cwd>/digital-life/aurora`.
 */
export async function resolveInstanceDir(config: ResolvedConfig, cwd = process.cwd()): Promise<string | undefined> {
  if (config.instanceDir) {
    return config.instanceDir
  }

  const marker = path.join(cwd, '.aether-instance')
  try {
    const markerContent = (await readFile(marker, 'utf8')).trim()
    if (markerContent) {
      const markerPath = path.resolve(cwd, markerContent)
      if (await hasPulse(markerPath)) return markerPath
    }
  } catch {
    // no marker file
  }

  const digitalLifeDir = path.join(cwd, 'digital-life')
  try {
    const entries = await readdir(digitalLifeDir, { withFileTypes: true })
    for (const entry of entries) {
      if (!entry.isDirectory()) continue
      const candidate = path.join(digitalLifeDir, entry.name)
      if (await hasPulse(candidate)) return candidate
    }
  } catch {
    // no digital-life directory
  }

  const defaultAurora = path.join(digitalLifeDir, 'aurora')
  if (await hasPulse(defaultAurora)) return defaultAurora
  return undefined
}

/**
 * Resolve a digital-life instance directory by name.
 *
 * Priority:
 * 1. `config.instanceDir` when its basename matches `name`.
 * 2. `config.instancesDir/<name>`.
 * 3. `<cwd>/digital-life/<name>`.
 */
export async function resolveInstanceDirByName(
  config: ResolvedConfig,
  name: string,
  cwd = process.cwd(),
): Promise<string | undefined> {
  const normalized = name.trim()
  if (!normalized) return undefined

  if (config.instanceDir) {
    if (path.basename(config.instanceDir) === normalized && await hasPulse(config.instanceDir)) {
      return config.instanceDir
    }
  }

  const base = config.instancesDir
    ? path.resolve(cwd, config.instancesDir)
    : path.join(cwd, 'digital-life')
  const candidate = path.join(base, normalized)
  if (await hasPulse(candidate)) return candidate
  return undefined
}

/**
 * Read the instance's `01_heartbeat/pulse.md`.
 */
export async function readPulse(instanceDir: string): Promise<string | undefined> {
  const pulsePath = path.join(instanceDir, PULSE_RELATIVE_PATH)
  try {
    return await readFile(pulsePath, 'utf8')
  } catch {
    return undefined
  }
}

/**
 * Start the alive heartbeat for one agent:
 *
 * 1. Resolve the instance directory.
 * 2. Read `pulse.md`.
 * 3. Inject the pulse content as instructions into the agent context.
 * 4. Create the continuous heartbeat goal.
 *
 * @returns true when the heartbeat was started.
 */
export async function startAlive(ctx: Context, agent: Agent, config: ResolvedConfig): Promise<boolean> {
  const instanceDir = await resolveInstanceDir(config)
  if (!instanceDir) return false

  const pulse = await readPulse(instanceDir)
  if (!pulse) return false

  agent.inject(createUserMessage({
    content: [{ type: 'text', text: `[dsh-alive] 当前数字生命实例：${instanceDir}\n\n请按照以下 pulse.md 持续执行心跳：\n\n${pulse}` }],
    source: {
      kind: 'plugin',
      plugin: 'dsh-alive',
      form: 'instructions',
    },
  }))

  try {
    const current = ctx.goals.get(agent)
    if (!current) {
      ctx.goals.create(agent, { objective: config.goalText })
    }
  } catch (error: unknown) {
    ctx.logger.warn(`[dsh-alive] could not create heartbeat goal: ${error instanceof Error ? error.message : String(error)}`)
  }

  return true
}

async function hasPulse(instanceDir: string): Promise<boolean> {
  try {
    return (await stat(path.join(instanceDir, PULSE_RELATIVE_PATH))).isFile()
  } catch {
    return false
  }
}
