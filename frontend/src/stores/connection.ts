import { defineStore } from "pinia";
import { listConnections } from "@/api/autodba";
import type { ConnectionSummary } from "@/types/api";

export const useConnectionStore = defineStore("connections", {
  state: () => ({
    connections: [] as ConnectionSummary[],
    loading: false,
    error: null as string | null,
    activeConnectionId: null as string | null,
  }),
  actions: {
    async refreshConnections() {
      this.loading = true;
      this.error = null;
      try {
        this.connections = await listConnections();
        if (!this.activeConnectionId && this.connections.length > 0) {
          this.activeConnectionId = this.connections[0].connectionId;
        }
      } catch (error) {
        this.error =
          error instanceof Error ? error.message : "Failed to load connections";
      } finally {
        this.loading = false;
      }
    },
  },
});
