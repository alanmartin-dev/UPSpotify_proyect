import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Providers } from "@/app/providers";
import { AppRouter } from "@/app/router";
import { SplashScreen } from "@/components/onboarding/SplashScreen";
import "@/index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Providers>
      <AppRouter />
      <SplashScreen />
    </Providers>
  </StrictMode>,
);
