import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Providers } from "@/app/providers";
import { applyInitialTheme, ThemeProvider } from "@/app/ThemeProvider";
import { AppRouter } from "@/app/router";
import { SplashScreen } from "@/components/onboarding/SplashScreen";
import "@/index.css";

applyInitialTheme();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeProvider>
      <Providers>
        <AppRouter />
        <SplashScreen />
      </Providers>
    </ThemeProvider>
  </StrictMode>,
);
