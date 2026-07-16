import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import StatCard from "@/components/StatCard.vue";

describe("StatCard", () => {
  it("renders explainable score content", () => {
    const wrapper = mount(StatCard, {
      props: {
        label: "Database health",
        value: "91/100",
        hint: "Weighted score",
        tone: "success",
      },
    });
    expect(wrapper.text()).toContain("Database health");
    expect(wrapper.text()).toContain("91/100");
    expect(wrapper.text()).toContain("Weighted score");
  });
});
