import { readdir, readFile, stat } from 'node:fs/promises'
import path from 'node:path'
import { Context, Service } from '@aether-ai/cordis'
import Schema from '@aether-ai/schemastery'
import { defineTool } from '@aether-ai/aether-tools'
import type {
  AliveConfig,
  AliveInstance,
  Issue,
  LayerResult,
  ResolvedAliveConfig,
} from './types.ts'
import { LAYER_DIRS, REQUIRED_FILES } from './types.ts'
import { HeartbeatDriver } from './heartbeat.ts'

export interface Config {
  instancesDir?: string
  timeRate?: 'real' | 'accelerated' | 'extreme' | number
  heartbeatIntervalMinutes?: number
  stopAfterFailures?: number
}

export const Config: Schema<Config> = Schema.object({
  instancesDir: Schema.string().default('digital-life'),
  timeRate: Schema.union(['real', 'accelerated', 'extreme']).default('real'),
  heartbeatIntervalMinutes: Schema.number().default(15),
  stopAfterFailures: Schema.number().default(3),
})

declare module '@aether-ai/cordis' {
  interface Context {
    alive: AliveService
  }
}

/**
 * Aether alive service: file-based six-layer instance access, heartbeat
 * snapshots, and validation. The first distributable version stays read-mostly
 * and intentionally does not depend on a specific session storage backend.
 */
export default class AliveService extends Service {
  static inject = ['tools']

  static Config = Config

  private readonly resolved: ResolvedAliveConfig

  constructor(ctx: Context, config: Config = {}) {
    super(ctx, 'alive')
    this.resolved = {
      instancesDir: config.instancesDir ?? 'digital-life',
      timeRate: config.timeRate ?? 'real',
      heartbeatIntervalMinutes: config.heartbeatIntervalMinutes ?? 15,
      stopAfterFailures: config.stopAfterFailures ?? 3,
    }
    this.registerTools(ctx)
  }

  async listInstances(): Promise<string[]> {
    const entries = await readdir(this.resolved.instancesDir, { withFileTypes: true })
    const names: string[] = []
    for (const entry of entries) {
      if (!entry.isDirectory()) continue
      if (await this.isInstance(path.join(this.resolved.instancesDir, entry.name))) {
        names.push(entry.name)
      }
    }
    return names.sort()
  }

  async loadInstance(name: string): Promise<AliveInstance> {
    const root = path.join(this.resolved.instancesDir, name)
    if (!(await this.isDirectory(root))) {
      throw new Error(`Aether alive instance "${name}" not found under ${this.resolved.instancesDir}`)
    }
    return { name, root }
  }

  async heartbeat(name: string): Promise<LayerResult> {
    const instance = await this.loadInstance(name)
    const data: Record<string, unknown> = {}
    for (const layer of Object.keys(LAYER_DIRS) as Array<keyof typeof LAYER_DIRS>) {
      data[layer] = await this.readLayerSnapshot(instance, layer)
    }
    const driver = new HeartbeatDriver(this.resolved)
    data['heartbeat'] = {
      state: driver.stateName(),
      action: driver.tick(Date.now() / 1000),
      waitSeconds: driver.waitSeconds(),
    }
    return {
      layer: 'driver',
      operation: 'heartbeat',
      ok: true,
      data,
      warnings: [],
    }
  }

  async validate(name: string): Promise<Issue[]> {
    const instance = await this.loadInstance(name)
    const issues: Issue[] = []
    for (const layer of Object.keys(REQUIRED_FILES) as Array<keyof typeof REQUIRED_FILES>) {
      const dir = path.join(instance.root, LAYER_DIRS[layer])
      for (const file of REQUIRED_FILES[layer]) {
        const full = path.join(dir, file)
        if (!(await this.isFile(full))) {
          issues.push({
            layer,
            severity: 'error',
            message: `missing required file: ${full}`,
          })
        }
      }
    }
    return issues
  }

  private async readLayerSnapshot(
    instance: AliveInstance,
    layer: keyof typeof LAYER_DIRS,
  ): Promise<unknown> {
    const dir = path.join(instance.root, LAYER_DIRS[layer])
    const result: Record<string, unknown> = {}
    for (const file of REQUIRED_FILES[layer]) {
      const full = path.join(dir, file)
      if (await this.isFile(full)) {
        const content = await readFile(full, 'utf8')
        if (file.endsWith('.json')) {
          try {
            result[path.parse(file).name] = JSON.parse(content) as unknown
          } catch {
            result[path.parse(file).name] = content
          }
        } else {
          result[path.parse(file).name] = content
        }
      }
    }
    return result
  }

  private async isInstance(dir: string): Promise<boolean> {
    return this.isFile(path.join(dir, 'agent.md'))
      || this.isDirectory(path.join(dir, '01_heartbeat'))
  }

  private async isDirectory(target: string): Promise<boolean> {
    try {
      return (await stat(target)).isDirectory()
    } catch {
      return false
    }
  }

  private async isFile(target: string): Promise<boolean> {
    try {
      return (await stat(target)).isFile()
    } catch {
      return false
    }
  }

  private registerTools(ctx: Context): void {
    ctx.tools.register(defineTool({
      name: 'alive_status',
      description: 'List Aether digital-life instances and show their six-layer heartbeat snapshot.',
      parameters: {
        instance: { type: 'string', description: 'Digital-life instance name, e.g. aurora' },
      },
      output: {
        schema: { type: 'object' },
        render: (_args, value) => [{ type: 'text', text: JSON.stringify(value, null, 2) }],
      },
      execute: async (args) => {
        if (args.instance) {
          return this.heartbeat(args.instance)
        }
        const names = await this.listInstances()
        return { instances: names }
      },
    }))

    ctx.tools.register(defineTool({
      name: 'alive_validate',
      description: 'Validate an Aether digital-life instance six-layer file structure.',
      parameters: {
        instance: { type: 'string', required: true, description: 'Digital-life instance name' },
      },
      output: {
        schema: { type: 'array' },
        render: (_args, value) => [{ type: 'text', text: JSON.stringify(value, null, 2) }],
      },
      execute: async (args) => this.validate(args.instance),
    }))
  }
}
