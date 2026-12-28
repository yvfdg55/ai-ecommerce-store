import js from "@eslint/js";
import prettier from "eslint-config-prettier";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "coverage", "node_modules"] },
  // ملفات إعداد JS/TS خارج مشروع التطبيق: تُفحص بقواعد أساسية بلا project service
  {
    files: ["*.js", "vite.config.ts"],
    extends: [js.configs.recommended],
    languageOptions: {
      globals: { URL: "readonly" },
      parserOptions: { projectService: false },
    },
  },
  {
    files: ["src/**/*.{ts,tsx}"],
    extends: [...tseslint.configs.recommendedTypeChecked, js.configs.recommended],
    languageOptions: {
      globals: {
        window: "readonly", document: "readonly", navigator: "readonly",
        sessionStorage: "readonly", localStorage: "readonly",
        fetch: "readonly", RequestInit: "readonly", Response: "readonly", RequestInfo: "readonly",
        URL: "readonly", DOMException: "readonly", AbortController: "readonly", AbortSignal: "readonly",
        setTimeout: "readonly", clearTimeout: "readonly", setInterval: "readonly", clearInterval: "readonly",
        crypto: "readonly", console: "readonly",
      },
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    plugins: { "react-hooks": reactHooks, "react-refresh": reactRefresh },
    rules: {
      ...reactHooks.configs.recommended.rules,
      // ملفات مساعدة (ui.tsx/i18n) تصدّر دوال بجانب مكونات — يُفحص الـHooks صارمًا بدل fast-refresh
      "react-refresh/only-export-components": "off",
      "@typescript-eslint/no-explicit-any": "error",
      "no-unused-vars": "off",
      "@typescript-eslint/no-unused-vars": "error",
      "@typescript-eslint/no-floating-promises": "error",
      "@typescript-eslint/await-thenable": "error",
    },
  },
  prettier,
);
