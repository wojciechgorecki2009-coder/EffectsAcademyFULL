import { createContext, useContext, useEffect, useMemo, useState } from "react";

const ThemeContext = createContext(null);
const THEMES = new Set(["dark", "blue", "gray", "mono"]);

/*
 * Black & White is the default appearance. Every visitor is switched to it once
 * (MONO_DEFAULT_KEY); after that, whatever they pick in Appearance sticks.
 * The same rules run in the boot script in public/index.html, which paints the
 * page before React loads; keep the two in step.
 */
const DEFAULT_THEME = "mono";
const MONO_DEFAULT_KEY = "ea_theme_mono_default_v1";

const read = (key) => {
  try {
    return localStorage.getItem(key);
  } catch (err) {
    return null;
  }
};
const write = (key, value) => {
  try {
    localStorage.setItem(key, value);
  } catch (err) {}
};
// "system" = San Francisco on Apple devices, Inter elsewhere. Stored under a new
// key because the old key saved "outfit" for every visitor whether they chose it or not.
const FONTS = new Set(["system", "outfit", "space", "mono"]);
const FONT_KEY = "ea_font_v3";
// The Apple style is now the only website style.
const SITE_STYLE = "apple";

// Mobile browsers tint their toolbar with this.
const THEME_COLORS = { dark: "#000000", blue: "#f5f5f7", gray: "#1c1c1e", mono: "#000000" };

export function ThemeProvider({ children }) {
  const [theme, setThemeState] = useState(() => {
    // Once per visitor, everyone starts on Black & White (this also moves anyone
    // who was on the old Vice City appearance).
    if (!read(MONO_DEFAULT_KEY)) {
      write(MONO_DEFAULT_KEY, "1");
      return DEFAULT_THEME;
    }
    const saved = read("ea_theme");
    return THEMES.has(saved) ? saved : DEFAULT_THEME;
  });
  const [font, setFontState] = useState(() => {
    const saved = read(FONT_KEY);
    return FONTS.has(saved) ? saved : "system";
  });

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    write("ea_theme", theme);
    // Mobile browsers tint their toolbars with this; keep it matching the page.
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = THEME_COLORS[theme] || THEME_COLORS.mono;
  }, [theme]);

  // "blue" is the light appearance; dark, gray and mono (Black & White) are dark.
  const scheme = theme === "blue" ? "light" : "dark";

  useEffect(() => {
    document.documentElement.dataset.scheme = scheme;
    document.documentElement.style.colorScheme = scheme;
  }, [scheme]);

  useEffect(() => {
    document.documentElement.dataset.font = font;
    write(FONT_KEY, font);
  }, [font]);

  useEffect(() => {
    document.documentElement.dataset.siteStyle = SITE_STYLE;
  }, []);

  const value = useMemo(() => ({
    theme,
    scheme,
    setTheme: (nextTheme) => {
      if (THEMES.has(nextTheme)) setThemeState(nextTheme);
    },
    font,
    setFont: (nextFont) => {
      if (FONTS.has(nextFont)) setFontState(nextFont);
    },
    siteStyle: SITE_STYLE,
  }), [theme, scheme, font]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export const useTheme = () => useContext(ThemeContext);
