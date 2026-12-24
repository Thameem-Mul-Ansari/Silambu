import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { ApiError } from "./api";
import { App } from "./App";
import "./styles.css";
import { Toasts } from "./ui";

const client: QueryClient = new QueryClient({
  // A session that ends anywhere sends the person back to the sign-in page.
  queryCache: new QueryCache({ onError: (e, q) => { if (e instanceof ApiError && e.status === 401 && q.queryKey[0] !== "auth") client.setQueryData(["auth", "me", "auth/me"], null); } }),
  defaultOptions: { queries: { staleTime: 15_000, refetchOnWindowFocus: false, retry: (n, e) => !(e instanceof ApiError && e.status >= 400 && e.status < 500) && n < 2 } },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <MotionConfig reducedMotion="user">
        <BrowserRouter><App /><Toasts /></BrowserRouter>
      </MotionConfig>
    </QueryClientProvider>
  </StrictMode>,
);
