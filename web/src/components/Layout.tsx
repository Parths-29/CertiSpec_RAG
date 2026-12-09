import type { ReactNode } from "react";
import { Footer } from "./Footer";
import { TopNav } from "./TopNav";

interface LayoutProps {
  children: ReactNode;
}

export function Layout({ children }: LayoutProps) {
  return (
    <div className="site-shell">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      <TopNav />
      <main id="main-content" className="main-content">
        <div className="container">{children}</div>
      </main>
      <Footer />
    </div>
  );
}
