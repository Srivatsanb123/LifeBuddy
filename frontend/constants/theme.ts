/**
 * Below are the colors that are used in the app. The colors are defined in the light and dark mode.
 * There are many other ways to style your app. For example, [Nativewind](https://www.nativewind.dev/), [Tamagui](https://tamagui.dev/), [unistyles](https://reactnativeunistyles.vercel.app), etc.
 */

import { Platform } from "react-native";

// Modern gradient-inspired color palette
const primaryLight = "#6366F1"; // Indigo
const primaryDark = "#818CF8";
const accentLight = "#10B981"; // Emerald
const accentDark = "#34D399";

export const Colors = {
  light: {
    text: "#1F2937",
    textSecondary: "#6B7280",
    background: "#F9FAFB",
    surface: "#FFFFFF",
    tint: primaryLight,
    accent: accentLight,
    icon: "#9CA3AF",
    tabIconDefault: "#9CA3AF",
    tabIconSelected: primaryLight,
    border: "#E5E7EB",
    inputBg: "#F3F4F6",
    success: "#10B981",
    error: "#EF4444",
    warning: "#F59E0B",
  },
  dark: {
    text: "#F9FAFB",
    textSecondary: "#9CA3AF",
    background: "#111827",
    surface: "#1F2937",
    tint: primaryDark,
    accent: accentDark,
    icon: "#6B7280",
    tabIconDefault: "#6B7280",
    tabIconSelected: primaryDark,
    border: "#374151",
    inputBg: "#374151",
    success: "#34D399",
    error: "#F87171",
    warning: "#FBBF24",
  },
  // Gradient colors for special elements
  gradient: {
    primary: ["#6366F1", "#8B5CF6", "#A855F7"],
    accent: ["#10B981", "#14B8A6", "#06B6D4"],
    sunset: ["#F59E0B", "#EF4444", "#EC4899"],
    ocean: ["#3B82F6", "#6366F1", "#8B5CF6"],
  },
  // Shadows
  shadow: {
    light: {
      shadowColor: "#000",
      shadowOffset: { width: 0, height: 2 },
      shadowOpacity: 0.08,
      shadowRadius: 8,
      elevation: 3,
    },
    medium: {
      shadowColor: "#000",
      shadowOffset: { width: 0, height: 4 },
      shadowOpacity: 0.12,
      shadowRadius: 12,
      elevation: 5,
    },
    heavy: {
      shadowColor: "#000",
      shadowOffset: { width: 0, height: 8 },
      shadowOpacity: 0.15,
      shadowRadius: 20,
      elevation: 8,
    },
  },
};

export const Fonts = Platform.select({
  ios: {
    /** iOS `UIFontDescriptorSystemDesignDefault` */
    sans: "system-ui",
    /** iOS `UIFontDescriptorSystemDesignSerif` */
    serif: "ui-serif",
    /** iOS `UIFontDescriptorSystemDesignRounded` */
    rounded: "ui-rounded",
    /** iOS `UIFontDescriptorSystemDesignMonospaced` */
    mono: "ui-monospace",
  },
  default: {
    sans: "normal",
    serif: "serif",
    rounded: "normal",
    mono: "monospace",
  },
  web: {
    sans: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif",
    serif: "Georgia, 'Times New Roman', serif",
    rounded:
      "'SF Pro Rounded', 'Hiragino Maru Gothic ProN', Meiryo, 'MS PGothic', sans-serif",
    mono: "SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace",
  },
});
