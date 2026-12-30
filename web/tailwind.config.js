import { uiTokens } from "./src/components/common/tailwindTokens.js";

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    // Jetons des composants communs (EB-013), lus dans src/components/common/tokens.css.
    extend: uiTokens,
  },
  plugins: [],
};
