import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  {
    ignores: ["dist/**", "node_modules/**", "coverage/**", "build/**"],
  },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["src/**/*.{ts,tsx}", "vite.config.ts", "serviceWorkerPlugin.ts"],
    languageOptions: {
      globals: {
        ...globals.browser,
        ...globals.node,
      },
    },
    plugins: {
      "react-hooks": reactHooks,
      "react-refresh": reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": ["warn", { allowConstantExport: true }],
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/no-unused-vars": [
        "error",
        {
          argsIgnorePattern: "^_",
          varsIgnorePattern: "^_",
          caughtErrorsIgnorePattern: "^_",
        },
      ],
      "no-console": ["warn", { allow: ["info", "warn", "error"] }],
    },
  },
  {
    files: ["src/pwa/sw.mjs"],
    languageOptions: { globals: { ...globals.serviceworker, VERSION: "readonly", PRECACHE: "readonly" } },
  },
  {
    // Composants communs (EB-013), copiés tels quels de l'EM : rien de l'app. Même règle dans l'EM.
    files: ["src/components/common/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["../*", "@/*", "axios", "@tanstack/*", "react-router-dom", "react-router", "sonner"],
              message: "Les composants communs ne dépendent que de React (EM-010) : rien de l'app ni de l'API.",
            },
          ],
        },
      ],
    },
  },
  {
    files: ["tests/**/*.{ts,mjs}"],
    languageOptions: {
      sourceType: "module",
      globals: globals.node,
    },
    rules: {
      "no-console": "off",
    },
  },
);
