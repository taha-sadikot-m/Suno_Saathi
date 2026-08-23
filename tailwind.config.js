/** @type {import('tailwindcss').Config} */
module.exports = {
  // Python is scanned so caption size classes chosen server-side survive purging.
  content: [
    "./app/templates/**/*.html",
    "./app/static/js/**/*.js",
    "./app/**/*.py",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#181d26",
        "ink-active": "#0d1218",
        body: "#333840",
        muted: "#41454d",
        hairline: "#dddddd",
        "border-strong": "#9297a0",
        surface: {
          soft: "#f8fafc",
          strong: "#e0e2e6",
          dark: "#181d26",
          "dark-elevated": "#1d1f25",
        },
        signature: {
          coral: "#aa2d00",
          forest: "#0a2e0e",
          cream: "#f5e9d4",
          peach: "#fcab79",
          mint: "#a8d8c4",
          yellow: "#f4d35e",
          mustard: "#d9a441",
        },
        link: "#1b61c9",
        "link-active": "#1a3866",
        "info-border": "#458fff",
        "success-border": "#39bf45",
      },
      fontFamily: {
        sans: [
          "Inter",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "sans-serif",
        ],
      },
      fontSize: {
        // Line heights trimmed ~5% from the Haas spec per the Inter substitution
        // note in Docs/DESIGN-airtable.md.
        "display-xl": ["48px", { lineHeight: "1.05", fontWeight: "500" }],
        "display-lg": ["40px", { lineHeight: "1.14", fontWeight: "400" }],
        "display-md": ["32px", { lineHeight: "1.14", fontWeight: "400" }],
        "title-lg": ["24px", { lineHeight: "1.3", fontWeight: "400", letterSpacing: "0.12px" }],
        "title-md": ["20px", { lineHeight: "1.45", fontWeight: "400" }],
        "title-sm": ["18px", { lineHeight: "1.35", fontWeight: "500" }],
        "label-md": ["16px", { lineHeight: "1.4", fontWeight: "500" }],
        "body-md": ["14px", { lineHeight: "1.45", fontWeight: "400" }],
        caption: ["14px", { lineHeight: "1.35", fontWeight: "500", letterSpacing: "0.16px" }],
        legal: ["13.12px", { lineHeight: "1.2", fontWeight: "600" }],
        // Caption stage sizes, driven by the user's caption_font_size preference.
        "cap-small": ["18px", { lineHeight: "1.5", fontWeight: "400" }],
        "cap-medium": ["24px", { lineHeight: "1.45", fontWeight: "400" }],
        "cap-large": ["32px", { lineHeight: "1.35", fontWeight: "400" }],
        "cap-xl": ["44px", { lineHeight: "1.25", fontWeight: "400" }],
      },
      maxWidth: {
        content: "1280px",
        app: "1024px",
      },
      borderRadius: {
        xs: "2px",
        sm: "6px",
        md: "10px",
        lg: "12px",
      },
      spacing: {
        section: "96px",
        sidebar: "240px",
      },
      minHeight: {
        input: "44px",
      },
      keyframes: {
        caret: {
          "0%, 49%": { opacity: "1" },
          "50%, 100%": { opacity: "0" },
        },
        wave: {
          "0%, 100%": { transform: "scaleY(0.3)" },
          "50%": { transform: "scaleY(1)" },
        },
        pulse_dot: {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.35" },
        },
      },
      animation: {
        caret: "caret 1.1s steps(1) infinite",
        wave: "wave 900ms ease-in-out infinite",
        "pulse-dot": "pulse_dot 1.6s ease-in-out infinite",
      },
    },
  },
  plugins: [require("daisyui")],
  daisyui: {
    themes: [
      {
        suno: {
          primary: "#181d26",
          "primary-content": "#ffffff",
          secondary: "#f8fafc",
          "secondary-content": "#181d26",
          accent: "#1b61c9",
          "accent-content": "#ffffff",
          neutral: "#181d26",
          "neutral-content": "#ffffff",
          "base-100": "#ffffff",
          "base-200": "#f8fafc",
          "base-300": "#e0e2e6",
          "base-content": "#333840",
          info: "#254fad",
          "info-content": "#ffffff",
          success: "#006400",
          "success-content": "#ffffff",
          warning: "#d9a441",
          "warning-content": "#181d26",
          // Kept distinct from signature coral so a validation failure never
          // renders in a brand surface color.
          error: "#b42318",
          "error-content": "#ffffff",
          // Shape and motion: without these, DaisyUI ships 8px button radius,
          // 1.9rem pill badges and a button-pop scale animation.
          "--rounded-box": "12px",
          "--rounded-btn": "12px",
          "--rounded-badge": "10px",
          "--tab-radius": "10px",
          "--border-btn": "1px",
          "--animation-btn": "0s",
          "--animation-input": "0s",
          "--btn-focus-scale": "1",
        },
      },
    ],
    logs: false,
  },
};
