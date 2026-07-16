import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import router from "./router";
import "./styles/main.css";
import "@unocss/reset/tailwind.css";
import "uno.css";

createApp(App).use(createPinia()).use(router).mount("#app");
