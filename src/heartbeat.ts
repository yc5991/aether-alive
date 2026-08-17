import type { ResolvedAliveConfig, TimeRate } from './types.ts'

export type HeartbeatState =
  | 'idle'
  | 'conversation'
  | 'goal-executing'
  | 'heartbeat-sync'
  | 'sleep'
  | 'stopping'

export type HeartbeatAction = 'due' | 'skip' | 'stop'

/**
 * Minimal port of the Rust `HeartbeatDriver` state machine.
 *
 * The plugin keeps this as a plain class so it can be unit-tested without a
 * Cordis context and later be wired into `ctx.schedule` / `ctx.jobs`.
 */
export class HeartbeatDriver {
  private state: HeartbeatState = 'idle'
  private lastHeartbeatAt: number | undefined
  private missedBeats = 0
  private consecutiveFailures = 0
  private readonly timeRate: TimeRate
  private readonly intervalMinutes: number
  private readonly stopAfterFailures: number

  constructor(config: ResolvedAliveConfig) {
    this.timeRate = config.timeRate
    this.intervalMinutes = config.heartbeatIntervalMinutes
    this.stopAfterFailures = config.stopAfterFailures
  }

  stateName(): HeartbeatState {
    return this.state
  }

  missed(): number {
    return this.missedBeats
  }

  startConversation(): void {
    this.state = 'conversation'
  }

  endConversation(): void {
    this.state = 'heartbeat-sync'
  }

  setGoal(): void {
    this.state = 'goal-executing'
  }

  clearGoal(): void {
    if (this.state === 'goal-executing') {
      this.state = 'heartbeat-sync'
    }
  }

  tick(now: number): HeartbeatAction {
    switch (this.state) {
      case 'stopping':
        return 'stop'
      case 'conversation':
      case 'sleep':
        return 'skip'
      case 'goal-executing':
        return 'due'
      case 'idle':
      case 'heartbeat-sync': {
        if (this.lastHeartbeatAt === undefined || now >= this.lastHeartbeatAt + this.intervalSeconds()) {
          return 'due'
        }
        return 'skip'
      }
    }
  }

  completeHeartbeat(now: number): void {
    this.lastHeartbeatAt = now
    this.missedBeats = 0
    this.consecutiveFailures = 0
    if (this.state === 'heartbeat-sync') {
      this.state = 'idle'
    }
  }

  failHeartbeat(): boolean {
    this.missedBeats += 1
    this.consecutiveFailures += 1
    if (this.consecutiveFailures >= this.stopAfterFailures) {
      this.state = 'stopping'
      return false
    }
    return true
  }

  enterSleep(): void {
    this.state = 'sleep'
  }

  wake(): void {
    this.state = 'heartbeat-sync'
  }

  stop(): void {
    this.state = 'stopping'
  }

  waitSeconds(): number {
    const interval = Math.max(1, this.intervalMinutes) * 60
    if (this.timeRate === 'real') return interval
    if (this.timeRate === 'accelerated') return Math.ceil(interval / 24)
    if (this.timeRate === 'extreme') return 1
    if (typeof this.timeRate === 'number' && this.timeRate > 0) {
      return Math.max(1, Math.ceil(interval / this.timeRate))
    }
    return 1
  }

  private intervalSeconds(): number {
    return this.waitSeconds()
  }
}
