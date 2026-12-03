"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiLogin, apiWake, ApiError } from "@/lib/api";
import { RooflineIcon } from "@/components/RooflineIcon";
import { BlueprintHero } from "@/components/BlueprintHero";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  // The API sleeps on its free plan: "waking" shows only if /health takes over 1.5 s to answer.
  const [server, setServer] = useState<"checking" | "waking" | "ready" | "down">("checking");
  const [seconds, setSeconds] = useState(0);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timedOut = false;
    const started = Date.now();
    const slow = setTimeout(() => setServer((s) => (s === "checking" ? "waking" : s)), 1500);
    const tick = setInterval(() => setSeconds(Math.round((Date.now() - started) / 1000)), 1000);
    const giveUp = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, 120_000);
    apiWake(controller.signal).then(
      () => setServer("ready"),
      () => timedOut && setServer("down"), // aborted by unmount: nothing to show
    );
    return () => {
      controller.abort();
      clearTimeout(slow);
      clearInterval(tick);
      clearTimeout(giveUp);
    };
  }, [attempt]);

  const waiting = server === "waking" || server === "down";

  function retry() {
    setServer("waking");
    setSeconds(0);
    setAttempt((n) => n + 1);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await apiLogin(email, password);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error al iniciar sesión");
    } finally {
      setLoading(false);
    }
  }

  async function handleDemoLogin() {
    setError(null);
    setLoading(true);
    try {
      await apiLogin("demo@rentalledger.com", "demopass123");
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error al iniciar la demo");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <BlueprintHero />
      <div className="flex flex-col items-center justify-center gap-8 p-6">
        <div className="flex items-center gap-2 text-ink lg:hidden">
          <RooflineIcon className="size-6 text-brass" />
          <span className="font-heading text-sm font-medium tracking-[0.14em] uppercase">
            Rental Ledger
          </span>
        </div>
        <Card className="reg-marks w-full max-w-sm">
          <CardHeader>
            <p className="text-xs font-medium tracking-[0.14em] text-muted-foreground uppercase">
              Acceso
            </p>
            <CardTitle className="text-xl">Iniciar sesión</CardTitle>
          </CardHeader>
          <CardContent>
            {waiting && (
              <div role="status" className="mb-4 space-y-2 rounded-md border border-border bg-muted/40 p-3 text-sm">
                {server === "waking" ? (
                  <>
                    <p className="font-medium">Despertando el servidor… {seconds} s</p>
                    <div className="h-1 overflow-hidden rounded-full bg-border">
                      <div
                        className="h-full bg-brass transition-[width] duration-1000 ease-linear"
                        style={{ width: `${Math.min(95, (seconds / 60) * 100)}%` }}
                      />
                    </div>
                    <p className="text-xs text-muted-foreground">
                      La API corre en un plan gratuito que se duerme cuando nadie la usa. La primera
                      carga tarda hasta un minuto; después responde al instante.
                    </p>
                  </>
                ) : (
                  <>
                    <p className="font-medium">El servidor no respondió.</p>
                    <Button type="button" variant="outline" size="sm" onClick={retry}>
                      Reintentar
                    </Button>
                  </>
                )}
              </div>
            )}
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="password">Contraseña</Label>
                <Input
                  id="password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              {error && <p className="text-sm text-destructive">{error}</p>}
              <Button type="submit" className="w-full" disabled={loading || waiting}>
                {loading ? "Entrando..." : waiting ? "Esperando al servidor..." : "Entrar"}
              </Button>
            </form>
            <div className="my-4 flex items-center gap-3">
              <div className="h-px flex-1 bg-border" />
              <span className="text-xs text-muted-foreground">o</span>
              <div className="h-px flex-1 bg-border" />
            </div>
            <Button
              type="button"
              variant="outline"
              className="w-full"
              disabled={loading || waiting}
              onClick={handleDemoLogin}
            >
              Ver demo en vivo
            </Button>
            <p className="mt-4 text-center text-sm text-muted-foreground">
              ¿No tienes cuenta?{" "}
              <Link href="/register" className="underline">
                Regístrate
              </Link>
            </p>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
