/**
 * Message source for content injected by the `dsh-alive` plugin.
 *
 * The harness message-source map is merge-extensible: every producer declares
 * its own `kind` in its own module and there is deliberately no catch-all
 * `plugin` kind. Declaring `dsh-alive` here keeps injected pulse and skill text
 * attributable in the transcript instead of posing as a user or tool message.
 */

import type {} from '@deepseek-ai/dsh-llm'

declare module '@deepseek-ai/dsh-llm' {
  interface MessageSourceMap {
    'dsh-alive': DshAliveSource
  }
}

/** Where text injected by this plugin came from. */
export interface DshAliveSource {
  readonly kind: 'dsh-alive'
  /** Injected text is instruction-shaped context for the model to follow. */
  readonly form?: 'instructions'
}

/** Reusable instructions-form source for pulse and skill injections. */
export const aliveSource: DshAliveSource = { kind: 'dsh-alive', form: 'instructions' }
