import { flushPromises, mount } from "@vue/test-utils";
import axios from "axios";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { $toast } from "../../toast";
import UserPreferencesView from "../UserPreferencesView.vue";

vi.mock("axios");
vi.mock("../../helpers", () => ({ getUrl: (path: string): string => `/${path}` }));
vi.mock("../../stores/auth", () => ({ useAuthStore: vi.fn(() => ({ user: { username: "owner" } })) }));
vi.mock("../../toast", () => ({ $toast: { error: vi.fn() } }));

const layout = { template: "<div><slot /></div>" };
const global = {
  stubs: { VContainer: layout, VRow: layout, VCol: layout, VCheckbox: true, VDivider: true, RouterLink: true },
};

describe("Settings CSV export", () => {
  beforeEach(() => {
    vi.mocked(axios.get).mockResolvedValueOnce({ data: { hidden: false } });
    vi.stubGlobal("URL", { createObjectURL: vi.fn(() => "blob:games"), revokeObjectURL: vi.fn() });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("downloads the exported CSV when requested", async () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const csv = new Blob(["game_name,release_date,user_rating"], { type: "text/csv" });
    const wrapper = mount(UserPreferencesView, { global });
    vi.mocked(axios.get).mockResolvedValueOnce({ data: csv });

    expect(wrapper.text()).toContain("Export for LLMs");
    await wrapper.get("button").trigger("click");
    await flushPromises();

    expect(axios.get).toHaveBeenCalledWith("/records/export/", { responseType: "blob" });
    expect(URL.createObjectURL).toHaveBeenCalledWith(csv);
    expect(click.mock.contexts[0]).toMatchObject({ href: "blob:games", download: "games.csv" });
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:games");
  });

  it("reports a failed export and allows another attempt", async () => {
    const wrapper = mount(UserPreferencesView, { global });
    vi.mocked(axios.get).mockRejectedValueOnce(new Error("Export failed"));

    await wrapper.get("button").trigger("click");
    await flushPromises();

    expect($toast.error).toHaveBeenCalledWith("Error exporting games");
    expect(URL.createObjectURL).not.toHaveBeenCalled();
    expect(wrapper.get("button").element.disabled).toBe(false);
  });
});
