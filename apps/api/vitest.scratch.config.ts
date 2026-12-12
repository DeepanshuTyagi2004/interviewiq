import { defineConfig } from "vitest/config";
// Scratch (untracked): the suite without the in-memory Mongo globalSetup, for tests that never touch Mongo.
export default defineConfig({ test: { environment: "node", include: ["test/**/*.test.ts"], testTimeout: 30000, hookTimeout: 60000 } });
