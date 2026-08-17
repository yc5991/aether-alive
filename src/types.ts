/**
 * Types for the dsh-alive plugin.
 *
 * The plugin is intentionally small: it bundles the create-aether-life skill,
 * reads a digital-life instance's `01_heartbeat/pulse.md`, injects that content
 * into the agent context, and creates a continuous goal so the existing
 * goal-round driver keeps executing the heartbeat.
 */

export interface Config {
  /**
   * Absolute path to a digital-life instance directory.
   *
   * When omitted, the plugin tries to resolve an instance from the current
   * workspace:
   * 1. `cwd/.aether-instance` file containing the instance path
   * 2. `cwd/digital-life/<first directory with 01_heartbeat/pulse.md>`
   * 3. `cwd/digital-life/aurora`
   */
  instanceDir?: string
  /**
   * Base directory that contains digital-life instance folders.
   * Defaults to `digital-life` under the current workspace.
   */
  instancesDir?: string
  /**
   * Goal objective text. Defaults to "按照 pulse.md 持续执行心跳".
   */
  goalText?: string
  /**
   * Kept for compatibility. The plugin now only acts through `/alive create`
   * and `/alive start <name>`; this flag does not disable commands.
   */
  manual?: boolean
}

export interface ResolvedConfig {
  readonly instanceDir: string | undefined
  readonly instancesDir: string | undefined
  readonly goalText: string
  readonly manual: boolean
}

export const DEFAULT_GOAL_TEXT = '按照 pulse.md 持续执行心跳'
