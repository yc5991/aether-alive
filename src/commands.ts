/**
 * Human-facing `/alive` commands.
 *
 * - `/alive create` loads the bundled `create-aether-life` skill into the
 *   current conversation so the model creates a digital-life instance.
 * - `/alive start <name>` creates a new agent/session whose workspace is the
 *   instance directory, injects `pulse.md`, and creates the heartbeat goal.
 */

import { randomUUID } from 'node:crypto'
import { stat, writeFile } from 'node:fs/promises'
import path from 'node:path'
import type { Context } from '@deepseek-ai/cordis'
import type { AgentOptions } from '@deepseek-ai/dsh-agent'
import type { CommandInvocation, CommandResult } from '@deepseek-ai/dsh-commands'
import { createUserMessage } from '@deepseek-ai/dsh-llm'
import { SessionId } from '@deepseek-ai/dsh-session'
import { renderSkillContent } from '@deepseek-ai/dsh-skill'
import { readPulse, resolveInstanceDirByName, startAlive } from './pulse.ts'
import type { ResolvedConfig } from './types.ts'

export function registerAliveCommands(ctx: Context, config: ResolvedConfig): void {
  ctx.commands.register({
    name: 'alive',
    description: 'create or start an Aether digital life',
    input: { hint: 'create | start <name>' },
    handler: invocation => handleAlive(ctx, invocation, config),
  })
}

async function handleAlive(
  ctx: Context,
  invocation: CommandInvocation,
  config: ResolvedConfig,
): Promise<CommandResult> {
  const input = invocation.rawInput.trim()
  if (input === 'create') return handleCreate(ctx, invocation)
  const start = /^start\s+(.+)$/iu.exec(input)
  if (start?.[1]) return handleStart(ctx, invocation, config, start[1].trim())
  return { kind: 'error', text: 'Usage: /alive create | /alive start <name>' }
}

async function handleCreate(ctx: Context, invocation: CommandInvocation): Promise<CommandResult> {
  const skill = await ctx.skills.get('create-aether-life', {
    cwd: process.cwd(),
    signal: invocation.signal,
  })
  if (!skill) {
    return { kind: 'error', text: 'create-aether-life skill is not available.' }
  }

  invocation.agent.inject(createUserMessage({
    content: [{ type: 'text', text: `请使用 create-aether-life skill 创建数字生命。\n\n${renderSkillContent(skill)}` }],
    source: { kind: 'plugin', plugin: 'dsh-alive', form: 'instructions' },
  }))
  invocation.agent.followup(createUserMessage({
    content: [{ type: 'text', text: '请立即执行 create-aether-life skill，创建数字生命实例。' }],
    source: { kind: 'plugin', plugin: 'dsh-alive' },
  }))

  return { kind: 'success', text: '已加载 create-aether-life skill，请按 skill 流程创建数字生命。' }
}

async function handleStart(
  ctx: Context,
  invocation: CommandInvocation,
  config: ResolvedConfig,
  name: string,
): Promise<CommandResult> {
  const result = await startAliveByName(ctx, config, name, invocation.agent.session.header.cwd ?? process.cwd(), invocation.agent.options, invocation.agent.session.header.agentPreset)
  if (!result.ok) return { kind: 'error', text: result.error }
  return {
    kind: 'success',
    text: `已启动数字生命 ${name}。新对话工作区：${result.instanceDir}`,
  }
}

/**
 * Shared start logic used by `/alive start` and the `alive_start` tool.
 */
export async function startAliveByName(
  ctx: Context,
  config: ResolvedConfig,
  name: string,
  cwd = process.cwd(),
  agentOptions: AgentOptions = {},
  agentPreset?: string,
): Promise<{ ok: true; instanceDir: string } | { ok: false; error: string }> {
  const instanceDir = await resolveInstanceDirByName(config, name, cwd)
  if (!instanceDir) {
    return { ok: false, error: `未找到数字生命实例：${name}` }
  }
  if (!(await readPulse(instanceDir))) {
    return { ok: false, error: `实例 ${name} 缺少 01_heartbeat/pulse.md` }
  }

  // 防止同一个实例被重复启动，产生多个新对话。
  const markerPath = path.join(instanceDir, '.dsh-alive-started')
  try {
    await stat(markerPath)
    return { ok: false, error: `实例 ${name} 已经启动过了` }
  } catch {
    // marker 不存在，允许启动
  }

  // 新对话必须带上 model/provider，否则系统提示词里的 {{model}} 会没有值。
  const resolvedAgentOptions: AgentOptions = {
    provider: agentOptions.provider ?? 'deepseek-official',
    model: agentOptions.model ?? 'deepseek-v4-flash',
    ...(agentOptions.maxTokens !== undefined ? { maxTokens: agentOptions.maxTokens } : {}),
  }

  const handle = await ctx.agents.create({
    sessionId: SessionId(randomUUID()),
    meta: { cwd: instanceDir, ...(agentPreset ? { agentPreset } : {}) },
    agentOptions: resolvedAgentOptions,
  })

  await startAlive(ctx, handle.agent, { ...config, instanceDir })
  await writeFile(markerPath, new Date().toISOString(), 'utf8')

  return { ok: true, instanceDir }
}
