import { useEffect, useRef, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { MobileHeader } from "@/components/layout/MobileHeader";
import { PlayerBar } from "@/components/player/PlayerBar";
import { RightRail } from "@/components/layout/RightRail";
import { Sidebar } from "@/components/layout/Sidebar";

function Aurora() {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
      <div className="aurora-1 absolute -top-40 left-1/4 h-80 w-[44rem] rounded-full bg-accent/10 blur-[130px]" />
      <div className="aurora-2 absolute -right-20 bottom-10 h-80 w-[28rem] rounded-full bg-accent-soft/10 blur-[130px]" />
      <div
        className="absolute inset-0 opacity-[0.035]"
        style={{
          backgroundImage:
            "linear-gradient(to right, white 1px, transparent 1px), linear-gradient(to bottom, white 1px, transparent 1px)",
          backgroundSize: "48px 48px",
        }}
      />
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-ink/60" />
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const mainRef = useRef<HTMLDivElement>(null);
  const location = useLocation();

  useEffect(() => {
    mainRef.current?.scrollTo({ top: 0 });
  }, [location.pathname, location.search]);

  return (
    <div className="relative flex h-dvh flex-col overflow-hidden bg-ink text-fg">
      <Aurora />

      <div className="relative z-10 flex min-h-0 flex-1">
        <Sidebar />

        <div className="flex min-w-0 flex-1 flex-col">
          <MobileHeader />
          <div ref={mainRef} className="scroll-thin min-h-0 flex-1 overflow-y-auto">
            <main className="mx-auto w-full max-w-5xl px-4 pb-12 pt-6 sm:px-6 lg:px-8">
              <div key={location.pathname} className="route-in">
                {children}
              </div>
            </main>
          </div>
        </div>

        <RightRail />
      </div>

      <PlayerBar />
    </div>
  );
}
