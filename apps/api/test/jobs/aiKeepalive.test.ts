import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { aiKeepaliveTask } from "../../src/jobs/aiKeepalive.js";
import type { Logger } from "../../src/lib/logger.js";

const log = { error: vi.fn(), info: vi.fn(), warn: vi.fn() } as unknown as Logger;
const cfg = (keepaliveMs: number) => ({ aiService: { keepaliveMs } });

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("aiKeepaliveTask", () => {
  it("returns null when keepaliveMs is 0", () => {
    expect(aiKeepaliveTask({ aiService: { health: vi.fn() } }, cfg(0), log)).toBeNull();
  });

  it("calls aiService.health on each tick", async () => {
    const health = vi.fn().mockResolvedValue({});
    const task = aiKeepaliveTask({ aiService: { health } }, cfg(600_000), log)!;
    expect(health).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(30_000);
    expect(health).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(600_000);
    expect(health).toHaveBeenCalledTimes(2);
    task.stop();
  });

  it("a failing health() never throws out of the task", async () => {
    const health = vi.fn().mockRejectedValue(new Error("down"));
    const task = aiKeepaliveTask({ aiService: { health } }, cfg(600_000), log)!;
    await expect(vi.advanceTimersByTimeAsync(30_000)).resolves.not.toThrow();
    await task.idle();
    expect(health).toHaveBeenCalledTimes(1);
    task.stop();
  });
});
