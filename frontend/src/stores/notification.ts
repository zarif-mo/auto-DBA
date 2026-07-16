import { defineStore } from "pinia";

type NotificationKind = "success" | "warning" | "error" | "info";

type NotificationItem = {
  id: number;
  kind: NotificationKind;
  message: string;
};

let nextId = 1;

export const useNotificationStore = defineStore("notification", {
  state: () => ({
    items: [] as NotificationItem[],
  }),
  actions: {
    push(kind: NotificationKind, message: string) {
      this.items.unshift({ id: nextId++, kind, message });
      this.items = this.items.slice(0, 5);
    },
  },
});
