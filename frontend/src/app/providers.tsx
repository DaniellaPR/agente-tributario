"use client";

import { Auth0Provider } from "@auth0/auth0-react";
import type { ReactNode } from "react";

export function Providers({ children }: { children: ReactNode }) {
  const domain = process.env.NEXT_PUBLIC_AUTH0_DOMAIN || "";
  const clientId = process.env.NEXT_PUBLIC_AUTH0_CLIENT_ID || "";
  const audience = process.env.NEXT_PUBLIC_AUTH0_AUDIENCE || "";
  const callbackUrl = process.env.NEXT_PUBLIC_AUTH0_CALLBACK_URL || (typeof window !== "undefined" ? window.location.origin : "");

  if (!domain || !clientId) {
    return <>{children}</>;
  }

  return (
    <Auth0Provider
      domain={domain}
      clientId={clientId}
      authorizationParams={{
        redirect_uri: callbackUrl,
        audience: audience || undefined,
        scope: "openid profile email",
      }}
      cacheLocation="localstorage"
      useRefreshTokens={false}
    >
      {children}
    </Auth0Provider>
  );
}
