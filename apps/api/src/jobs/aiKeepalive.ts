import type { Logger } from "../lib/logger.js";
import { fixedDelay, type ScheduledTask } from "./scheduler.js";

/** Pings the AI service's /health so a scale-to-zero host keeps it warm. Null when disabled (keepaliveMs <= 0). */
export function aiKeepaliveTask(
  c: { aiService: { health(): Promise<unknown> } },
  config: { aiService: { keepaliveMs: number } },
  log: Logger,
): ScheduledTask | null {
  const delayMs = config.aiService.keepaliveMs;
  if (!(delayMs > 0)) return null;
  return fixedDelay("ai-keepalive", () => c.aiService.health().then(() => undefined), { initialDelayMs: 30_000, delayMs }, log);
}
