<template>
  <v-container>
    <v-row>
      <v-col v-cloak cols="12">
        <v-checkbox v-model="hidden" label="Hide profile" hide-details @change="savePreferences()"></v-checkbox>
        Profile link: <router-link :to="profileLink">{{ absoluteProfileLink }}</router-link
        ><br /><br />
        <router-link to="/change-password">Change password</router-link>
      </v-col>
      <v-col cols="12">
        <v-divider class="mb-4" />
        <h2 class="text-h6 mb-1">Export for LLMs</h2>
        <p class="text-body-2 mb-3">
          The CSV includes game names, release dates and your ratings (1–5) from every list except Want to Play.
          Missing dates and ratings are left blank.
        </p>
        <v-btn
          color="primary"
          prepend-icon="mdi-download"
          :loading="isExporting"
          :disabled="isExporting"
          @click="exportGames"
        >
          Download CSV
        </v-btn>
      </v-col>
    </v-row>
  </v-container>
</template>

<script lang="ts" setup>
import axios from "axios";
import { computed, onMounted, ref } from "vue";

import type { GetUserPreferencesData } from "./types";
import type { AxiosError } from "axios";

import { getUrl } from "../helpers";
import { useAuthStore } from "../stores/auth";
import { $toast } from "../toast";

const url = getUrl("user/preferences/");

const hidden = ref(false);
const isExporting = ref(false);
const profileLink = computed(() => {
  const { user } = useAuthStore();
  // `username` is always not null when user is logged in
  // eslint-disable-next-line @typescript-eslint/no-non-null-assertion
  return `/users/${user.username!}`;
});
const absoluteProfileLink = computed(() => {
  return `${location.origin}${profileLink.value}`;
});

function loadPreferences(): void {
  axios
    .get(url)
    .then((response) => {
      const data = response.data as GetUserPreferencesData;
      hidden.value = data.hidden;
    })
    .catch((error: AxiosError) => {
      console.log(error);
      $toast.error("Error loading preferences");
    });
}
function savePreferences(): void {
  axios.put(url, { hidden: hidden.value }).catch((error: AxiosError) => {
    console.log(error);
    $toast.error("Error saving preferences");
  });
}

async function exportGames(): Promise<void> {
  isExporting.value = true;
  try {
    const { data } = await axios.get<Blob>(getUrl("records/export/"), { responseType: "blob" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(data);
    link.download = "games.csv";
    link.click();
    URL.revokeObjectURL(link.href);
  } catch {
    $toast.error("Error exporting games");
  } finally {
    isExporting.value = false;
  }
}

onMounted(() => {
  loadPreferences();
});
</script>
